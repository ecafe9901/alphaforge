"""Grid search optimizer for strategy parameters.

Evaluates all combinations in a parameter grid using a backtest engine.
"""

from __future__ import annotations

from itertools import product
from typing import Any

import pandas as pd

from alphaforge.backtest.engine import BacktestEngine
from alphaforge.strategy.base import Strategy
from alphaforge.utils.logger import get_logger

logger = get_logger(__name__)


class GridSearchOptimizer:
    """Grid search over strategy parameters.

    Parameters
    ----------
    engine : BacktestEngine
        Engine used for evaluation.
    param_grid : dict of str to list
        Mapping of parameter names to lists of values to try.
    metric : str
        Metric to optimize (must be in ``compute_performance_metrics`` output).
    maximize : bool
        If True, higher metric values are better.
    """

    def __init__(
        self,
        engine: BacktestEngine,
        param_grid: dict[str, list[Any]],
        metric: str = "sharpe_ratio",
        maximize: bool = True,
    ) -> None:
        self._engine = engine
        self._param_grid = param_grid
        self._metric = metric
        self._maximize = maximize

    def optimize(
        self,
        strategy_class: type[Strategy],
        data: pd.DataFrame,
        **kwargs: Any,
    ) -> pd.DataFrame:
        """Run grid search over all parameter combinations.

        Args:
            strategy_class: Strategy class (instantiated per combo).
            data: Multi-index (date, symbol) DataFrame.
            kwargs: Additional kwargs forwarded to ``engine.run``.

        Returns:
            DataFrame sorted by metric, columns: ``params`` (dict),
            ``metric_value`` (float), ``all_metrics`` (dict).
        """
        keys = list(self._param_grid.keys())
        values = list(self._param_grid.values())
        total = 1
        for v in values:
            total *= len(v)

        logger.info(
            "grid search started",
            n_combinations=total,
            metric=self._metric,
        )

        results: list[dict[str, Any]] = []

        for combo in product(*values):
            params = dict(zip(keys, combo, strict=False))

            try:
                strategy = strategy_class(**params)
            except TypeError:
                logger.warning("could not instantiate strategy", params=params)
                continue

            try:
                result = self._engine.run(strategy, data, **kwargs)
            except Exception:
                logger.warning("backtest failed", params=params, exc_info=True)
                continue

            metric_value = result.metrics.get(self._metric, 0.0)

            results.append({
                "params": params,
                "metric_value": metric_value,
                "all_metrics": dict(result.metrics),
            })

        if not results:
            return pd.DataFrame(columns=["params", "metric_value", "all_metrics"])

        df = pd.DataFrame(results)
        ascending = not self._maximize
        df = df.sort_values("metric_value", ascending=ascending).reset_index(drop=True)

        logger.info(
            "grid search complete",
            n_results=len(df),
            best_metric=df["metric_value"].iloc[0],
            best_params=df["params"].iloc[0],
        )

        return df
