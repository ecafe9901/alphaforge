"""Tests for BacktestEngine."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alphaforge.backtest.engine import BacktestEngine, WalkForwardResult
from alphaforge.backtest.results import BacktestResult
from alphaforge.backtest.cost import AShareCostModel
from alphaforge.strategy.base import Strategy


class SignalStrategy(Strategy):
    """Simple strategy using close as signal."""
    max_positions: int = 3

    def generate_signals(self, data: pd.DataFrame, **kwargs) -> pd.Series:
        return data["close"]


@pytest.fixture
def backtest_data() -> pd.DataFrame:
    """5 symbols, 120 trading days for engine tests."""
    np.random.seed(42)
    dates = pd.date_range("2025-01-01", periods=120, freq="B")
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
                "limit_status": 0,
                "st_status": False,
                "volume": 1e6, "amount": 1e8,
                "turnover_rate": 0.5, "pe_ttm": 25, "pb": 3,
                "market_cap": 5e11,
            })
    return pd.DataFrame(records).set_index(["date", "symbol"])


class TestBacktestEngineContract:
    """Contract tests for BacktestEngine."""

    def test_run_vectorized_default(self, backtest_data):
        engine = BacktestEngine()
        result = engine.run(SignalStrategy(), backtest_data)
        assert isinstance(result, BacktestResult)
        assert "sharpe_ratio" in result.metrics

    def test_run_with_custom_cost_model(self, backtest_data):
        cm = AShareCostModel(commission_rate=0.001)
        engine = BacktestEngine(cost_model=cm)
        result = engine.run(SignalStrategy(), backtest_data)
        assert isinstance(result, BacktestResult)

    def test_run_invalid_mode(self, backtest_data):
        engine = BacktestEngine()
        with pytest.raises(ValueError, match="Unknown backtest mode"):
            engine.run(SignalStrategy(), backtest_data, mode="invalid")

    def test_run_empty_data(self):
        engine = BacktestEngine()
        data = pd.DataFrame()
        result = engine.run(SignalStrategy(), data)
        assert isinstance(result, BacktestResult)

    def test_run_with_vectorized_kwargs(self, backtest_data):
        """Custom vectorized kwargs should be forwarded."""
        engine = BacktestEngine()
        result = engine.run(
            SignalStrategy(), backtest_data,
            t_plus_1=False,
            price_limit_check=False,
            weight_scheme="equal",
        )
        assert isinstance(result, BacktestResult)

    def test_run_metrics_populated(self, backtest_data):
        engine = BacktestEngine()
        result = engine.run(SignalStrategy(), backtest_data)
        assert len(result.metrics) > 5

    def test_run_preserves_data(self, backtest_data):
        """Running should not modify the input data."""
        engine = BacktestEngine()
        nrows = len(backtest_data)
        engine.run(SignalStrategy(), backtest_data)
        assert len(backtest_data) == nrows


class TestWalkForward:
    """Tests for walk_forward."""

    def test_returns_walk_forward_result(self, backtest_data):
        engine = BacktestEngine()
        result = engine.walk_forward(
            SignalStrategy,
            backtest_data,
            param_grid={"max_positions": [2, 3]},
        )
        assert isinstance(result, WalkForwardResult)

    def test_result_has_windows(self, backtest_data):
        engine = BacktestEngine()
        result = engine.walk_forward(
            SignalStrategy,
            backtest_data,
            param_grid={"max_positions": [2, 3]},
        )
        assert len(result.windows) > 0

    def test_window_has_metrics(self, backtest_data):
        engine = BacktestEngine()
        result = engine.walk_forward(
            SignalStrategy,
            backtest_data,
            param_grid={"max_positions": [2, 3]},
        )
        for wr in result.windows:
            assert "best_score" in wr.train_metrics

    def test_aggregate_metrics_present(self, backtest_data):
        engine = BacktestEngine()
        result = engine.walk_forward(
            SignalStrategy,
            backtest_data,
            param_grid={"max_positions": [2, 3]},
        )
        assert len(result.aggregate_metrics) > 0

    def test_empty_data(self):
        engine = BacktestEngine()
        result = engine.walk_forward(
            SignalStrategy,
            pd.DataFrame(),
            param_grid={"max_positions": [2]},
        )
        assert len(result.windows) == 0

    def test_custom_windows(self, backtest_data):
        """Custom window definition should be respected."""
        engine = BacktestEngine()
        dates = sorted(backtest_data.index.get_level_values("date").unique())
        mid = len(dates) // 2
        windows = [
            (str(dates[0].date()), str(dates[mid - 1].date()),
             str(dates[mid].date()), str(dates[-1].date())),
        ]
        result = engine.walk_forward(
            SignalStrategy,
            backtest_data,
            param_grid={"max_positions": [2, 3]},
            windows=windows,
        )
        assert len(result.windows) == 1


class TestCrossValidate:
    """Tests for cross_validate."""

    def test_returns_dict(self, backtest_data):
        engine = BacktestEngine()
        result = engine.cross_validate(
            SignalStrategy(), backtest_data, n_splits=3,
        )
        assert isinstance(result, dict)
        assert "fold_metrics" in result

    def test_all_folds_present(self, backtest_data):
        engine = BacktestEngine()
        result = engine.cross_validate(
            SignalStrategy(), backtest_data, n_splits=3,
        )
        assert len(result["fold_metrics"]) <= 3
        assert len(result["fold_metrics"]) > 0

    def test_mean_and_std(self, backtest_data):
        engine = BacktestEngine()
        result = engine.cross_validate(
            SignalStrategy(), backtest_data, n_splits=3,
        )
        assert len(result["mean"]) > 0
        assert isinstance(result["stability"], float)

    def test_gap_respected(self, backtest_data):
        """Different gap values should not crash."""
        engine = BacktestEngine()
        result1 = engine.cross_validate(
            SignalStrategy(), backtest_data, n_splits=3, gap=5,
        )
        result2 = engine.cross_validate(
            SignalStrategy(), backtest_data, n_splits=3, gap=30,
        )
        assert isinstance(result1, dict)
        assert isinstance(result2, dict)

    def test_too_few_dates(self):
        """Very small dataset should not crash."""
        dates = pd.date_range("2025-01-01", periods=10, freq="B")
        symbols = ["600519.SH"]
        records = [{"symbol": "600519.SH", "date": d, "close": 100.0} for d in dates]
        data = pd.DataFrame(records).set_index(["date", "symbol"])
        engine = BacktestEngine()
        result = engine.cross_validate(SignalStrategy(), data, n_splits=5)
        assert result["fold_metrics"] == []
