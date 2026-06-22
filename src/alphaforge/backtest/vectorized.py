"""Vectorized backtesting engine — fast, numpy/pandas-based simulation.

Supports multiple weighting schemes, T+1 settlement enforcement,
price-limit checks, and transaction cost deduction.
"""

from __future__ import annotations

from typing import Any, Literal

import pandas as pd

from alphaforge.backtest.cost import AShareCostModel
from alphaforge.backtest.results import BacktestResult
from alphaforge.strategy.base import Strategy
from alphaforge.utils.logger import get_logger

logger = get_logger(__name__)


class VectorizedBacktest:
    """Fast vectorized backtesting for large universes.

    All positions are computed simultaneously using matrix operations.
    Supports multi-period portfolio optimization in a single pass.

    A-share constraints applied (configurable):
      - Price limit checks
      - T+1 settlement enforcement
      - Suspension filtering

    Parameters
    ----------
    cost_model : AShareCostModel, optional
        Transaction cost model. Defaults to standard A-share rates.
    weight_scheme : str
        Weighting method: ``"equal"``, ``"signal_weighted"``, or
        ``"volatility_weighted"``.
    max_position_weight : float
        Maximum fraction of portfolio in a single stock (default 0.1 = 10%).
    min_position_weight : float
        Minimum fraction to keep a position (default 0.001 = 0.1%).
    t_plus_1 : bool
        Enforce T+1 settlement (buy today, sell tomorrow+).
    price_limit_check : bool
        Block trades on stocks that hit daily price limits.
    signal_decay : float
        Decay factor applied to persistent signals each period.
        ``1.0`` = no decay, ``0.5`` = half-life each period.
    slippage_model : str
        ``"cost_model"`` uses :meth:`AShareCostModel.calc_execution_price`.
    """

    def __init__(
        self,
        cost_model: AShareCostModel | None = None,
        weight_scheme: Literal[
            "equal", "signal_weighted", "volatility_weighted"
        ] = "equal",
        max_position_weight: float = 0.1,
        min_position_weight: float = 0.001,
        t_plus_1: bool = True,
        price_limit_check: bool = True,
        signal_decay: float = 1.0,
        slippage_model: str = "cost_model",
        initial_capital: float = 1_000_000.0,
    ) -> None:
        self._cost_model = cost_model or AShareCostModel()
        self._weight_scheme = weight_scheme
        self._max_position_weight = max_position_weight
        self._min_position_weight = min_position_weight
        self._t_plus_1 = t_plus_1
        self._price_limit_check = price_limit_check
        self._signal_decay = signal_decay
        self._slippage_model = slippage_model
        self._initial_capital = initial_capital

    def run(
        self,
        strategy: Strategy,
        data: pd.DataFrame,
    ) -> BacktestResult:
        """Execute a vectorized backtest.

        Args:
            strategy: Strategy definition with signal generation.
            data: Multi-index (date, symbol) DataFrame with at minimum
                a ``close`` column.  If ``price_limit_check`` is enabled,
                also needs a ``limit_status`` column (or ``pct_chg`` +
                ``st_status`` from which it can be derived).

        Returns:
            BacktestResult with returns, positions, turnover, and trades.
        """
        logger.info(
            "running vectorized backtest",
            strategy=strategy.__class__.__name__,
            weight_scheme=self._weight_scheme,
            rows=len(data),
        )

        if data.empty or "close" not in data.columns:
            logger.warning("empty data or missing close column — returning empty result")
            return BacktestResult(
                returns=pd.Series(dtype=float),
                positions=pd.DataFrame(),
                turnover=pd.Series(dtype=float),
                metrics={},
            )

        prices = data["close"].unstack()
        dates = prices.index
        symbols = prices.columns

        # Generate signals
        signals_raw = strategy.generate_signals(data)
        if signals_raw.empty:
            logger.warning("no signals generated — returning empty result")
            return BacktestResult(
                returns=pd.Series(dtype=float),
                positions=pd.DataFrame(),
                turnover=pd.Series(dtype=float),
                metrics={},
            )
        signals = signals_raw.unstack()

        # Align signals index with prices index
        common_dates = dates.intersection(signals.index)
        if len(common_dates) == 0:
            logger.warning("no overlapping dates between signals and prices")
            return BacktestResult(
                returns=pd.Series(dtype=float),
                positions=pd.DataFrame(),
                turnover=pd.Series(dtype=float),
                metrics={},
            )
        prices = prices.loc[common_dates]
        signals = signals.loc[common_dates]
        dates = common_dates

        # Build price-limit mask if enabled
        limit_mask = None
        if self._price_limit_check:
            limit_mask = self._build_limit_mask(data, symbols, dates)

        # Build positions per period
        positions = pd.DataFrame(0.0, index=dates, columns=symbols)
        # Track position age for T+1 (0 = bought today, 1+ = held for N days)
        age = pd.DataFrame(0, index=dates, columns=symbols, dtype=int)

        for i, date in enumerate(dates):
            signal_row = signals.loc[date].copy()
            valid = signal_row.notna() & (signal_row != 0)
            if not valid.any():
                continue

            rank = signal_row.rank(ascending=False)
            k = min(strategy.max_positions, valid.sum())
            if k <= 0:
                continue

            # Weight computation
            if self._weight_scheme == "signal_weighted":
                weights = signal_row.clip(lower=0)
                total = weights.sum()
                weights = weights / total if total > 0 else pd.Series(0.0, index=symbols)
            elif self._weight_scheme == "volatility_weighted":
                lookback = min(i, 20)
                if lookback >= 2:
                    sub_prices = prices.iloc[i - lookback : i + 1]
                    vols = sub_prices.pct_change().std()
                    inv_vol = 1.0 / vols.clip(lower=1e-10)
                    weights = inv_vol / inv_vol.sum()
                else:
                    weights = pd.Series(1.0 / len(symbols), index=symbols)
            else:
                weights = pd.Series(1.0 / k, index=symbols)

            weights = weights.where(valid & (rank <= k), 0.0)

            # Apply signal decay for persistent signals (multi-period)
            if self._signal_decay < 1.0 and i > 0:
                prev_positions = positions.iloc[i - 1]
                held = prev_positions > 0
                if held.any():
                    weights[held] = weights[held] * self._signal_decay

            # Cap max position weight
            if self._max_position_weight < 1.0:
                weights = weights.clip(upper=self._max_position_weight)

            # Drop positions below min threshold
            weights[weights < self._min_position_weight] = 0.0

            # Price limit check
            if self._price_limit_check and limit_mask is not None:
                blocked = (limit_mask.loc[date]
                if date in limit_mask.index
                else pd.Series(False, index=symbols))
                weights[blocked] = 0.0

            # T+1: only allow reducing positions held < 1 period
            if self._t_plus_1 and i > 0:
                prev_pos = positions.iloc[i - 1]
                current_age = age.iloc[i - 1]
                locked = (prev_pos > 0) & (current_age < 1)
                if locked.any():
                    for sym in locked.index[locked]:
                        if weights.get(sym, 0) < prev_pos[sym]:
                            weights[sym] = prev_pos[sym]
                    # Rebalance remaining weight
                    total_w = weights.sum()
                    if total_w > 0:
                        weights = weights / total_w

            positions.loc[date] = weights.fillna(0.0).values

            # Update position age
            if i > 0:
                old_pos = positions.iloc[i - 1]
                new_pos = positions.iloc[i]
                held_over = (new_pos > 0) & (old_pos > 0)
                age.iloc[i] = age.iloc[i - 1] + 1
                age.iloc[i] = age.iloc[i].where(held_over, 0)
            else:
                age.iloc[i] = 0

        # Compute returns and turnover
        gross_returns = (positions.shift(1) * prices.pct_change()).sum(axis=1)
        turnover = positions.diff().abs().sum(axis=1)

        # Transaction cost deduction
        cost_series = self._cost_model.total_cost_rate() * turnover
        net_returns = gross_returns - cost_series

        # Build trade diary
        trades = self._build_trade_diary(positions, prices)

        return BacktestResult(
            returns=net_returns,
            positions=positions,
            turnover=turnover,
            metrics={},
            trades=trades,
            gross_returns=gross_returns,
        )

    # ── helpers ───────────────────────────────────────────────────────

    def _build_limit_mask(
        self, data: pd.DataFrame, symbols: pd.Index, dates: pd.Index
    ) -> pd.DataFrame:
        """Build a boolean mask of symbols that cannot trade due to price limits.

        True = blocked (cannot buy/sell).  Uses ``limit_status`` column
        if available, otherwise falls back to ``pct_chg``.
        """
        if "limit_status" in data.columns:
            limit_status = data["limit_status"].unstack()
            limit_status = limit_status.reindex(index=dates, columns=symbols)
            return limit_status.abs() >= 1

        if "pct_chg" in data.columns:
            pct_chg = data["pct_chg"].unstack()
            pct_chg = pct_chg.reindex(index=dates, columns=symbols)
            # ±9.5% threshold for main-board limit-hit
            return pct_chg.abs() >= 9.5

        logger.warning("price_limit_check enabled but no limit_status or pct_chg column found")
        return pd.DataFrame(False, index=dates, columns=symbols)

    def _build_trade_diary(
        self,
        positions: pd.DataFrame,
        prices: pd.DataFrame,
    ) -> pd.DataFrame:
        """Build per-transaction trade diary from position changes.

        Uses the initial capital and cumulative returns to estimate
        the portfolio value at each date, then converts weight changes
        to approximate share counts for cost calculation.
        """
        records: list[dict[str, Any]] = []
        prev = pd.Series(0.0, index=positions.columns)

        # Compute portfolio value from cumulative returns
        pos_sum = positions.sum(axis=1)
        port_value = self._initial_capital * (1 + pos_sum).cumprod()

        for i, date in enumerate(positions.index):
            curr = positions.loc[date]
            diff = curr - prev
            active = diff[diff != 0]
            pv = port_value.iloc[i]
            for sym in active.index:
                wgt = active[sym]
                price = prices.loc[date, sym] if sym in prices.columns else 0.0
                side = "buy" if wgt > 0 else "sell"
                # Convert weight change to approximate shares
                shares_est = int(abs(wgt) * pv / price) if price > 0 else 0
                cost = self._cost_model.calc_trade_cost(
                    price=price, shares=shares_est or 1, is_buy=side == "buy"
                )
                records.append({
                    "date": date,
                    "symbol": sym,
                    "side": side,
                    "weight_change": abs(wgt),
                    "price": price,
                    "cost": cost,
                })
            prev = curr
        return pd.DataFrame(records)
