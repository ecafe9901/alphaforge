"""Backtest orchestrator — dispatches to vectorized or event-driven mode.

Supports single backtest runs, walk-forward optimization, and
time-series cross-validation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from alphaforge.backtest.cost import AShareCostModel
from alphaforge.backtest.metrics import compute_performance_metrics
from alphaforge.backtest.results import BacktestResult
from alphaforge.backtest.vectorized import VectorizedBacktest
from alphaforge.strategy.base import Strategy
from alphaforge.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class WindowResult:
    """Result of a single walk-forward window."""

    train_start: str
    train_end: str
    test_start: str
    test_end: str
    best_params: dict[str, Any]
    train_metrics: dict[str, float] = field(default_factory=dict)
    test_metrics: dict[str, float] = field(default_factory=dict)


@dataclass
class WalkForwardResult:
    """Aggregated results from a walk-forward optimization."""

    windows: list[WindowResult] = field(default_factory=list)
    aggregate_metrics: dict[str, float] = field(default_factory=dict)
    parameter_stability: dict[str, float] = field(default_factory=dict)


class BacktestEngine:
    """Orchestrates backtest execution.

    Selects vectorized or event-driven mode based on configuration.
    """

    def __init__(
        self,
        cost_model: AShareCostModel | None = None,
        benchmark: str = "000300.SH",
    ) -> None:
        self._cost_model = cost_model or AShareCostModel()
        self._benchmark = benchmark

    def run(
        self,
        strategy: Strategy,
        data: pd.DataFrame,
        mode: str = "vectorized",
        **kwargs: Any,
    ) -> BacktestResult:
        """Run a backtest for the given strategy.

        Args:
            strategy: Strategy instance.
            data: Multi-index (date, symbol) DataFrame with price/factor data.
            mode: ``"vectorized"`` or ``"event_driven"``.
            kwargs: Additional parameters passed to the backtest runner.

        Returns:
            BacktestResult with performance metrics.
        """
        if mode == "vectorized":
            _known_keys = {
                "weight_scheme", "max_position_weight", "min_position_weight",
                "t_plus_1", "price_limit_check", "signal_decay", "slippage_model",
            }
            ve_kwargs = {k: kwargs.pop(k) for k in _known_keys if k in kwargs}
            for k in kwargs:
                logger.warning("unrecognized backtest kwarg", key=k)
            runner = VectorizedBacktest(cost_model=self._cost_model, **ve_kwargs)
            result = runner.run(strategy, data)
        elif mode == "event_driven":
            msg = "Event-driven mode not yet implemented"
            raise NotImplementedError(msg)
        else:
            msg = f"Unknown backtest mode: {mode}"
            raise ValueError(msg)

        # Compute performance metrics — include benchmark and turnover when available
        metrics = compute_performance_metrics(
            result.returns,
            benchmark_returns=result.benchmark_returns,
            turnover=result.turnover if not result.turnover.empty else None,
        )
        result.metrics.update(metrics)

        return result

    def walk_forward(
        self,
        strategy_class: type[Strategy],
        data: pd.DataFrame,
        param_grid: dict[str, list[Any]],
        windows: list[tuple[str, str, str, str]] | None = None,
        metric: str = "sharpe_ratio",
        **kwargs: Any,
    ) -> WalkForwardResult:
        """Walk-forward optimization — grid search on train, evaluate on test.

        Args:
            strategy_class: Strategy class (not instance — instantiated per window).
            data: Multi-index (date, symbol) DataFrame.
            param_grid: Dict mapping param names to lists of values to try.
            windows: List of (train_start, train_end, test_start, test_end) date
                strings.  If None, auto-generates 3 rolling windows.
            metric: Metric name to optimize (must be in ``compute_performance_metrics``).
            kwargs: Additional kwargs forwarded to :meth:`run`.

        Returns:
            WalkForwardResult with per-window and aggregate results.
        """
        if data.empty:
            return WalkForwardResult()

        dates = sorted(data.index.get_level_values("date").unique())
        if len(dates) < 100:
            logger.warning("too few dates for walk-forward", n_dates=len(dates))
            return WalkForwardResult()

        # Auto-generate windows if not provided
        if windows is None:
            windows = self._default_windows(dates)

        window_results: list[WindowResult] = []

        for train_start, train_end, test_start, test_end in windows:
            train_data = data.loc[train_start:train_end]
            test_data = data.loc[test_start:test_end]

            if train_data.empty or test_data.empty:
                continue

            # Grid search on training period
            best_score = -float("inf")
            best_params: dict[str, Any] = {}
            best_test_metrics: dict[str, float] = {}

            from itertools import product

            keys = list(param_grid.keys())
            values = list(param_grid.values())

            for combo in product(*values):
                params = dict(zip(keys, combo, strict=False))
                try:
                    strategy = strategy_class(**params)
                except TypeError:
                    strategy = strategy_class()

                # Train
                train_result = self.run(strategy, train_data, **kwargs)
                score = train_result.metrics.get(metric, 0.0)

                if score > best_score:
                    best_score = score
                    best_params = params
                    # Evaluate on test set
                    try:
                        test_strategy = strategy_class(**params)
                    except TypeError:
                        test_strategy = strategy_class()
                    test_result = self.run(test_strategy, test_data, **kwargs)
                    best_test_metrics = dict(test_result.metrics)

            window_results.append(WindowResult(
                train_start=train_start,
                train_end=train_end,
                test_start=test_start,
                test_end=test_end,
                best_params=best_params,
                train_metrics={"best_score": best_score},
                test_metrics=best_test_metrics,
            ))

        if not window_results:
            return WalkForwardResult()

        # Aggregate metrics
        test_sharpes = [
            wr.test_metrics.get(metric, float("nan"))
            for wr in window_results
        ]
        test_sharpes_arr = np.array([s for s in test_sharpes if np.isfinite(s)])

        aggregate = {}
        if len(test_sharpes_arr) > 0:
            aggregate[f"{metric}_mean"] = float(np.mean(test_sharpes_arr))
            aggregate[f"{metric}_std"] = float(np.std(test_sharpes_arr, ddof=1))
            aggregate[f"{metric}_min"] = float(np.min(test_sharpes_arr))
            aggregate[f"{metric}_max"] = float(np.max(test_sharpes_arr))

        # Parameter stability — how often each param value was selected
        param_stability: dict[str, float] = {}
        if window_results:
            for key in keys:
                selected = [wr.best_params.get(key) for wr in window_results]
                most_common = max(set(selected), key=selected.count)  # type: ignore[type-var]
                stability = selected.count(most_common) / len(selected)
                param_stability[f"{key}_{most_common}_stability"] = float(stability)

        return WalkForwardResult(
            windows=window_results,
            aggregate_metrics=aggregate,
            parameter_stability=param_stability,
        )

    def cross_validate(
        self,
        strategy: Strategy,
        data: pd.DataFrame,
        n_splits: int = 5,
        gap: int = 20,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Time-series cross-validation with a purged gap.

        Trains on all prior data, tests on the next fold.  The gap
        prevents data leakage between train and test periods.

        Args:
            strategy: Strategy instance (same params across all folds).
            data: Multi-index (date, symbol) DataFrame.
            n_splits: Number of folds.
            gap: Trading days to skip between train and test.
            kwargs: Additional kwargs forwarded to :meth:`run`.

        Returns:
            dict with keys ``"fold_metrics"`` (list of dicts), ``"mean"``,
            ``"std"``, and ``"stability"``.
        """
        dates = sorted(data.index.get_level_values("date").unique())
        if len(dates) < n_splits * 20:
            logger.warning("too few dates for cross-validation", n_dates=len(dates))
            return {"fold_metrics": [], "mean": {}, "std": {}, "stability": 0.0}

        fold_size = len(dates) // n_splits
        fold_metrics: list[dict[str, float]] = []

        for i in range(n_splits):
            test_end = len(dates) - (n_splits - 1 - i) * fold_size
            test_start = max(0, test_end - fold_size)
            train_end = test_start - gap

            if train_end <= 0:
                continue

            train_dates = dates[:train_end]
            test_dates = dates[test_start:test_end]

            if len(train_dates) < 20 or len(test_dates) < 5:
                continue

            train_data = data.loc[train_dates[0]:train_dates[-1]]
            test_data = data.loc[test_dates[0]:test_dates[-1]]

            self.run(strategy, train_data, **kwargs)

            result = self.run(strategy, test_data, **kwargs)
            fold_metrics.append(dict(result.metrics))
            logger.info(
                "cross-validation fold complete",
                fold=i,
                n_folds=n_splits,
                train_dates=len(train_dates),
                test_dates=len(test_dates),
            )

        if not fold_metrics:
            return {"fold_metrics": [], "mean": {}, "std": {}, "stability": 0.0}

        # Aggregate
        all_metrics_keys = set(fold_metrics[0].keys())
        means = {}
        stds = {}
        for key in all_metrics_keys:
            vals = [m.get(key, float("nan")) for m in fold_metrics]
            valid = [v for v in vals if np.isfinite(v)]
            if valid:
                means[key] = float(np.mean(valid))
                stds[key] = float(np.std(valid, ddof=1))

        # Stability = 1 - CV(std(metric) / mean(metric)) for sharpe
        sharpe_vals = [m.get("sharpe_ratio", float("nan")) for m in fold_metrics]
        sharpe_valid = [v for v in sharpe_vals if np.isfinite(v)]
        mean_s = float(np.mean(sharpe_valid)) if sharpe_valid else 0.0
        std_s = float(np.std(sharpe_valid, ddof=1)) if len(sharpe_valid) > 1 else 0.0
        stability = 1.0 - std_s / abs(mean_s) if abs(mean_s) > 1e-10 else 0.0

        return {
            "fold_metrics": fold_metrics,
            "mean": means,
            "std": stds,
            "stability": stability,
        }

    # ── helpers ───────────────────────────────────────────────────────

    @staticmethod
    def _default_windows(dates: list[pd.Timestamp]) -> list[tuple[str, str, str, str]]:
        """Generate 3 rolling walk-forward windows from available dates."""
        n = len(dates)
        window_size = n // 3
        test_size = window_size // 2

        windows = []
        for i in range(3):
            train_start = 0
            train_end = (i + 1) * window_size
            test_start = train_end + 1
            test_end = min(test_start + test_size, n)

            if test_end <= train_end:
                continue

            windows.append((
                str(dates[train_start].date()),
                str(dates[train_end - 1].date()),
                str(dates[test_start].date()),
                str(dates[test_end - 1].date()),
            ))

        return windows
