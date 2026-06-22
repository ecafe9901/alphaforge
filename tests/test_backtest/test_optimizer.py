"""Tests for strategy parameter optimization."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alphaforge.backtest.engine import BacktestEngine
from alphaforge.strategy.base import Strategy
from alphaforge.strategy.optimizer.grid import GridSearchOptimizer


class ParamStrategy(Strategy):
    """Strategy with configurable max_positions."""
    max_positions: int = 3

    def __init__(self, max_positions: int = 3, threshold: float = 0.0):
        self.max_positions = max_positions
        self._threshold = threshold

    def generate_signals(self, data: pd.DataFrame, **kwargs) -> pd.Series:
        signals = data["close"].copy() if "close" in data.columns else pd.Series(dtype=float)
        signals[signals.abs() < self._threshold] = 0.0
        return signals


@pytest.fixture
def backtest_data() -> pd.DataFrame:
    """5 symbols, 60 days for optimizer tests."""
    np.random.seed(42)
    dates = pd.date_range("2025-01-01", periods=60, freq="B")
    symbols = ["600519.SH", "000858.SZ", "002415.SZ", "601318.SH", "000333.SZ"]
    records = []
    prices = {sym: float(np.random.uniform(20, 80)) for sym in symbols}
    for d in dates:
        for sym in symbols:
            vol = np.random.normal(0, 0.02)
            prices[sym] = prices[sym] * (1 + vol)
            records.append({
                "symbol": sym, "date": d,
                "close": prices[sym],
                "limit_status": 0, "st_status": False,
                "volume": 1e6, "amount": 1e7,
                "turnover_rate": 0.5, "pe_ttm": 25, "pb": 3,
                "market_cap": 5e11,
            })
    return pd.DataFrame(records).set_index(["date", "symbol"])


class TestGridSearchOptimizerContract:
    """Contract tests for GridSearchOptimizer."""

    def test_optimize_returns_dataframe(self, backtest_data):
        engine = BacktestEngine()
        optimizer = GridSearchOptimizer(
            engine,
            param_grid={"max_positions": [2, 3, 5]},
            metric="sharpe_ratio",
        )
        result = optimizer.optimize(ParamStrategy, backtest_data, t_plus_1=False, price_limit_check=False)
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 3  # 3 param combinations

    def test_result_has_expected_columns(self, backtest_data):
        engine = BacktestEngine()
        optimizer = GridSearchOptimizer(engine, param_grid={"max_positions": [2, 3]})
        result = optimizer.optimize(ParamStrategy, backtest_data, t_plus_1=False, price_limit_check=False)
        assert "params" in result.columns
        assert "metric_value" in result.columns
        assert "all_metrics" in result.columns

    def test_result_sorted_by_metric(self, backtest_data):
        engine = BacktestEngine()
        optimizer = GridSearchOptimizer(
            engine, param_grid={"max_positions": [2, 3, 5]},
            maximize=True,
        )
        result = optimizer.optimize(ParamStrategy, backtest_data, t_plus_1=False, price_limit_check=False)
        values = result["metric_value"].values
        for i in range(len(values) - 1):
            assert values[i] >= values[i + 1]

    def test_multiple_params(self, backtest_data):
        engine = BacktestEngine()
        optimizer = GridSearchOptimizer(
            engine,
            param_grid={"max_positions": [2, 3], "threshold": [0.0, 0.5]},
        )
        result = optimizer.optimize(ParamStrategy, backtest_data, t_plus_1=False, price_limit_check=False)
        assert len(result) == 4  # 2x2 = 4 combos

    def test_empty_param_grid(self, backtest_data):
        engine = BacktestEngine()
        optimizer = GridSearchOptimizer(engine, param_grid={})
        result = optimizer.optimize(ParamStrategy, backtest_data, t_plus_1=False, price_limit_check=False)
        # Empty grid runs 1 default combo (product of empty = one tuple)
        assert len(result) == 1

    def test_minimize_mode(self, backtest_data):
        """With maximize=False, lowest metric should be first."""
        engine = BacktestEngine()
        optimizer = GridSearchOptimizer(
            engine, param_grid={"max_positions": [2, 3, 5]},
            metric="max_drawdown",
            maximize=False,
        )
        result = optimizer.optimize(ParamStrategy, backtest_data, t_plus_1=False, price_limit_check=False)
        if len(result) > 1:
            values = result["metric_value"].values
            for i in range(len(values) - 1):
                assert values[i] <= values[i + 1]  # ascending

    def test_empty_data(self):
        engine = BacktestEngine()
        optimizer = GridSearchOptimizer(engine, param_grid={"max_positions": [2, 3]})
        result = optimizer.optimize(ParamStrategy, pd.DataFrame())
        assert isinstance(result, pd.DataFrame)
