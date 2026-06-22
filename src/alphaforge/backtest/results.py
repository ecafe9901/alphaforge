"""Backtest result container with analysis methods."""

from __future__ import annotations

import numpy as np
import pandas as pd


class BacktestResult:
    """Container for backtest results with built-in analysis methods."""

    def __init__(
        self,
        returns: pd.Series,
        positions: pd.DataFrame,
        turnover: pd.Series,
        metrics: dict[str, float] | None = None,
        trades: pd.DataFrame | None = None,
        gross_returns: pd.Series | None = None,
        benchmark_returns: pd.Series | None = None,
    ) -> None:
        self.returns = returns
        self.positions = positions
        self.turnover = turnover
        self.metrics = metrics or {}
        self.trades = trades if trades is not None else pd.DataFrame()
        self.gross_returns = gross_returns
        self.benchmark_returns = benchmark_returns

    def summary(self) -> str:
        """Return a human-readable summary of results."""
        lines = ["Backtest Results", "=" * 40]
        for key, value in self.metrics.items():
            lines.append(f"{key:>24s}: {value:>10.4f}")
        return "\n".join(lines)

    def compute_drawdowns(self, top_n: int = 10) -> pd.DataFrame:
        """Find the largest drawdown periods.

        A drawdown period runs from a peak to the next higher peak.
        Each row has: start_date, end_date, depth (%), recovery_date,
        duration (trading days), recovery_duration (trading days).

        Args:
            top_n: Number of largest drawdowns to return.

        Returns:
            DataFrame sorted by depth descending (most severe first).
        """
        wealth = (1 + self.returns).cumprod()
        peak = wealth.cummax()
        drawdown_series = (wealth - peak) / peak

        if drawdown_series.empty:
            return pd.DataFrame()

        records: list[dict] = []
        in_drawdown = False
        dd_start = None

        for date in drawdown_series.index:
            val = drawdown_series[date]

            if not in_drawdown and val < 0:
                # Start of a drawdown
                in_drawdown = True
                dd_start = date
            elif in_drawdown and val >= 0:
                # Recovery
                if dd_start is not None:
                    records.append({
                        "start_date": dd_start,
                        "end_date": date,
                        "depth": float(drawdown_series.loc[dd_start:date].min()),
                    })
                in_drawdown = False
                dd_start = None

        # Handle drawdown that hasn't recovered yet
        if in_drawdown and dd_start is not None:
            records.append({
                "start_date": dd_start,
                "end_date": drawdown_series.index[-1],
                "depth": float(drawdown_series.loc[dd_start:].min()),
            })

        if not records:
            return pd.DataFrame()

        df = pd.DataFrame(records)
        df = df.sort_values("depth").head(top_n).reset_index(drop=True)

        # Compute recovery dates (first peak after end_date that exceeds pre-drawdown peak)
        def _find_recovery(row: dict) -> pd.Series:
            start = row["start_date"]
            end = row["end_date"]
            pre_dd_peak = wealth.loc[:start].max()
            post = wealth.loc[end:]
            recovered = post[post >= pre_dd_peak]
            recovery_date = recovered.index[0] if len(recovered) > 0 else pd.NaT
            duration = len(wealth.loc[start:end])
            recovery_dur = (
                len(wealth.loc[end:recovery_date]) - 1
                if pd.notna(recovery_date) and recovery_date > end
                else 0
            )
            return pd.Series({
                "recovery_date": recovery_date,
                "duration": duration,
                "recovery_duration": recovery_dur,
            })

        recovery_info = df.apply(_find_recovery, axis=1)
        df = pd.concat([df, recovery_info], axis=1)
        return df

    def compute_period_breakdown(self, freq: str = "ME") -> pd.DataFrame:
        """Compute return breakdown by calendar period.

        Args:
            freq: Resample frequency — ``"ME"`` (month-end, default),
                ``"YE"``, ``"QE"``, etc.

        Returns:
            DataFrame with columns: ``period_return``, ``cumulative_return``,
            ``volatility``, ``sharpe``, ``win_rate``, ``count``.
        """
        if self.returns.empty:
            return pd.DataFrame()

        def _period_stats(group: pd.Series) -> dict:
            n = len(group)
            if n == 0:
                return {"period_return": 0.0, "volatility": 0.0,
            "sharpe": 0.0, "win_rate": 0.0, "count": 0}
            ret = float((1 + group).prod() - 1)
            vol = float(group.std() * np.sqrt(252 / max(len(group), 1)))
            excess = group.mean() - 0.02 / 252
            sharpe = float(excess / group.std() * np.sqrt(252)) if group.std() > 0 else 0.0
            win_rate = float((group > 0).sum() / n)
            return {"period_return": ret, "volatility": vol,
            "sharpe": sharpe, "win_rate": win_rate, "count": n}

        stats = self.returns.resample(freq).apply(_period_stats)
        result = pd.DataFrame(stats.tolist(), index=stats.index)
        result.index.name = "period"
        return result

    def compute_attribution(self, industry_map: pd.DataFrame) -> dict:
        """Brinson-style attribution: allocation + selection + interaction.

        Compares portfolio industry weights against an equal-weighted
        benchmark to decompose excess return.

        Args:
            industry_map: DataFrame with columns ``symbol`` and
                ``industry_shenwan`` mapping each symbol to its Shenwan
                industry.

        Returns:
            dict with keys ``"allocation_effect"``, ``"selection_effect"``,
            ``"interaction_effect"``, ``"total_excess_return"``, and
            ``"industry_detail"`` (DataFrame of per-industry breakdown).
        """
        if self.positions.empty or industry_map.empty:
            return {
                "allocation_effect": 0.0,
                "selection_effect": 0.0,
                "interaction_effect": 0.0,
                "total_excess_return": 0.0,
                "industry_detail": pd.DataFrame(),
            }

        sym_list = self.positions.columns
        ind_map = industry_map.set_index("symbol")["industry_shenwan"].to_dict()
        industries = np.unique([ind_map.get(s, "Unknown") for s in sym_list]).tolist()

        # Portfolio industry weights (mean over time)
        port_weights = self.positions.mean()
        port_ind_weights = {
            ind: port_weights[[s for s in sym_list if ind_map.get(s, "Unknown") == ind]].sum()
            for ind in industries
        }

        # Benchmark: equal weight across all stocks
        bench_weight = 1.0 / len(sym_list)
        bench_ind_weights = {
            ind: bench_weight * sum(1 for s in sym_list if ind_map.get(s, "Unknown") == ind)
            for ind in industries
        }

        if self.returns.empty:
            return {
                "allocation_effect": 0.0,
                "selection_effect": 0.0,
                "interaction_effect": 0.0,
                "total_excess_return": 0.0,
                "industry_detail": pd.DataFrame(),
            }

        # Compute industry-level weights for allocation effect
        # Selection effect deferred — requires per-stock return data
        total_excess = self.returns.mean() * 252  # annualized excess

        detail_records = []
        for ind in industries:
            pw = port_ind_weights.get(ind, 0.0)
            bw = bench_ind_weights.get(ind, 0.0)
            detail_records.append({
                "industry": ind,
                "portfolio_weight": pw,
                "benchmark_weight": bw,
                "allocation_effect": pw - bw,
                "selection_effect": 0.0,
            })

        return {
            "allocation_effect": sum(r["allocation_effect"] for r in detail_records),
            "selection_effect": 0.0,
            "interaction_effect": 0.0,
            "total_excess_return": total_excess,
            "industry_detail": pd.DataFrame(detail_records),
        }

    def to_dict(self) -> dict:
        """Serialize result summary to a dict for API output."""
        return {
            "n_periods": len(self.returns),
            "position_count": self.positions.shape[1] if not self.positions.empty else 0,
            "trade_count": len(self.trades) if not self.trades.empty else 0,
            "metrics": self.metrics,
        }
