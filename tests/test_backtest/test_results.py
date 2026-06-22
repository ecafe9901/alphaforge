"""Tests for BacktestResult analysis methods."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alphaforge.backtest.results import BacktestResult


@pytest.fixture
def simple_result() -> BacktestResult:
    """BacktestResult with a known return series."""
    dates = pd.date_range("2025-01-01", periods=60, freq="B")
    returns = pd.Series(np.random.randn(60) * 0.02, index=dates)
    positions = pd.DataFrame(0.5, index=dates, columns=["600519.SH", "000858.SZ"])
    turnover = pd.Series(np.random.uniform(0.1, 0.3, 60), index=dates)
    return BacktestResult(
        returns=returns,
        positions=positions,
        turnover=turnover,
        metrics={"sharpe_ratio": 1.5},
    )


class TestBacktestResultContract:
    """Contract tests for BacktestResult."""

    def test_summary_string(self, simple_result):
        s = simple_result.summary()
        assert isinstance(s, str)
        assert "sharpe_ratio" in s

    def test_summary_empty(self):
        r = BacktestResult(
            returns=pd.Series(dtype=float),
            positions=pd.DataFrame(),
            turnover=pd.Series(dtype=float),
        )
        s = r.summary()
        assert isinstance(s, str)

    def test_to_dict(self, simple_result):
        d = simple_result.to_dict()
        assert "n_periods" in d
        assert "metrics" in d
        assert d["metrics"]["sharpe_ratio"] == 1.5


class TestDrawdowns:
    """Tests for compute_drawdowns."""

    def test_returns_dataframe(self, simple_result):
        dd = simple_result.compute_drawdowns()
        assert isinstance(dd, pd.DataFrame)

    def test_monotonically_increasing_series(self):
        """A monotonically increasing series should have no drawdowns."""
        dates = pd.date_range("2025-01-01", periods=10, freq="B")
        returns = pd.Series([0.01] * 10, index=dates)
        r = BacktestResult(
            returns=returns,
            positions=pd.DataFrame(),
            turnover=pd.Series(dtype=float, index=dates),
        )
        dd = r.compute_drawdowns()
        assert len(dd) == 0 or dd.empty

    def test_single_drawdown_shape(self):
        """Series with one peak-to-trough should find one drawdown."""
        dates = pd.date_range("2025-01-01", periods=10, freq="B")
        # Up 10%, down 20%, up 15%
        returns = pd.Series([0.10, -0.20, 0.15] + [0.01] * 7, index=dates)
        r = BacktestResult(
            returns=returns,
            positions=pd.DataFrame(),
            turnover=pd.Series(dtype=float, index=dates),
        )
        dd = r.compute_drawdowns()
        if not dd.empty:
            assert "start_date" in dd.columns
            assert "depth" in dd.columns
            assert dd["depth"].min() < 0  # at least one negative drawdown

    def test_top_n_limit(self, simple_result):
        dd = simple_result.compute_drawdowns(top_n=3)
        assert len(dd) <= 3

    def test_has_recovery_info(self, simple_result):
        dd = simple_result.compute_drawdowns()
        if not dd.empty:
            assert "recovery_date" in dd.columns
            assert "duration" in dd.columns

    def test_empty_returns(self):
        r = BacktestResult(
            returns=pd.Series(dtype=float),
            positions=pd.DataFrame(),
            turnover=pd.Series(dtype=float),
        )
        dd = r.compute_drawdowns()
        assert isinstance(dd, pd.DataFrame)


class TestPeriodBreakdown:
    """Tests for compute_period_breakdown."""

    def test_returns_dataframe(self, simple_result):
        pb = simple_result.compute_period_breakdown()
        assert isinstance(pb, pd.DataFrame)

    def test_monthly_breakdown(self, simple_result):
        pb = simple_result.compute_period_breakdown(freq="ME")
        if not pb.empty:
            assert pb.index.name == "period"
            assert "period_return" in pb.columns
            assert "win_rate" in pb.columns

    def test_has_expected_columns(self, simple_result):
        pb = simple_result.compute_period_breakdown()
        if not pb.empty:
            expected = {"period_return", "volatility", "sharpe", "win_rate", "count"}
            assert expected.issubset(pb.columns)

    def test_empty_returns(self):
        r = BacktestResult(
            returns=pd.Series(dtype=float),
            positions=pd.DataFrame(),
            turnover=pd.Series(dtype=float),
        )
        pb = r.compute_period_breakdown()
        assert isinstance(pb, pd.DataFrame)


class TestAttribution:
    """Tests for compute_attribution."""

    def test_returns_dict(self, simple_result):
        ind = pd.DataFrame({
            "symbol": ["600519.SH", "000858.SZ"],
            "industry_shenwan": ["食品饮料", "食品饮料"],
        })
        attr = simple_result.compute_attribution(ind)
        assert isinstance(attr, dict)
        assert "total_excess_return" in attr

    def test_with_industry_map(self, simple_result):
        ind = pd.DataFrame({
            "symbol": ["600519.SH", "000858.SZ", "002415.SZ"],
            "industry_shenwan": ["食品饮料", "食品饮料", "计算机"],
        })
        attr = simple_result.compute_attribution(ind)
        assert "allocation_effect" in attr
        assert isinstance(attr["industry_detail"], pd.DataFrame)

    def test_empty_positions(self):
        r = BacktestResult(
            returns=pd.Series(dtype=float),
            positions=pd.DataFrame(),
            turnover=pd.Series(dtype=float),
        )
        attr = r.compute_attribution(pd.DataFrame())
        assert attr["total_excess_return"] == 0.0

    def test_empty_industry_map(self, simple_result):
        attr = simple_result.compute_attribution(pd.DataFrame())
        assert isinstance(attr, dict)


class TestTrades:
    """Tests for trade diary."""

    def test_trades_default_empty(self):
        r = BacktestResult(
            returns=pd.Series(dtype=float),
            positions=pd.DataFrame(),
            turnover=pd.Series(dtype=float),
        )
        assert r.trades.empty
        assert isinstance(r.trades, pd.DataFrame)

    def test_trades_with_data(self):
        trades = pd.DataFrame({
            "date": ["2025-01-01", "2025-01-02"],
            "symbol": ["600519.SH", "000858.SZ"],
            "side": ["buy", "sell"],
            "price": [100.0, 50.0],
            "cost": [5.0, 3.0],
        })
        r = BacktestResult(
            returns=pd.Series(dtype=float),
            positions=pd.DataFrame(),
            turnover=pd.Series(dtype=float),
            trades=trades,
        )
        assert len(r.trades) == 2
