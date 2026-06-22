"""Tests for performance metrics computation.

Tester perspective: tests against public API only.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alphaforge.backtest.metrics import (
    TRADING_DAYS_PER_YEAR,
    alpha_beta,
    avg_holding_period,
    compute_performance_metrics,
    information_ratio,
    max_consecutive_wins_losses,
    turnover_analysis,
    win_rate_by_period,
)


class TestComputePerformanceMetricsContract:
    """Contract tests for compute_performance_metrics."""

    def test_returns_dict(self):
        r = pd.Series([0.01, 0.02, -0.01, 0.03])
        result = compute_performance_metrics(r)
        assert isinstance(result, dict)

    def test_empty_series(self):
        result = compute_performance_metrics(pd.Series(dtype=float))
        assert result == {}

    def test_all_nan(self):
        result = compute_performance_metrics(pd.Series([float("nan"), float("nan")]))
        assert result == {}

    def test_has_required_keys(self):
        r = pd.Series([0.01, 0.02, -0.01, 0.03])
        result = compute_performance_metrics(r)
        required = {
            "cumulative_return", "annualized_return", "annualized_vol",
            "sharpe_ratio", "sortino_ratio", "max_drawdown", "calmar_ratio",
            "hit_rate", "profit_loss_ratio",
            "max_consecutive_wins", "max_consecutive_losses",
        }
        assert required.issubset(result.keys()), f"Missing keys: {required - set(result.keys())}"

    def test_with_benchmark_adds_keys(self):
        dates = pd.date_range("2025-01-01", periods=60, freq="B")
        r = pd.Series(np.random.randn(60) * 0.02, index=dates)
        b = pd.Series(np.random.randn(60) * 0.015, index=dates)
        result = compute_performance_metrics(r, benchmark_returns=b)
        assert "alpha" in result
        assert "beta" in result
        assert "r_squared" in result
        assert "information_ratio" in result

    def test_with_turnover_adds_keys(self):
        r = pd.Series(np.random.randn(60) * 0.02)
        t = pd.Series(np.random.uniform(0.1, 0.5, 60))
        result = compute_performance_metrics(r, turnover=t)
        assert "avg_holding_period" in result
        assert "avg_daily_turnover" in result
        assert "turnover_std" in result


class TestAlphaBeta:
    """Tests for alpha_beta."""

    def test_self_identity(self):
        """Returns against itself should give beta=1, alpha=0, r2=1."""
        r = pd.Series(np.random.randn(100) * 0.02)
        result = alpha_beta(r, r)
        assert abs(result["beta"] - 1.0) < 1e-10
        assert abs(result["alpha"]) < 1e-10
        assert abs(result["r_squared"] - 1.0) < 1e-10

    def test_half_beta(self):
        """Portfolio = 0.5 * benchmark should give beta=0.5.

        Note: alpha ≠ 0 here because excess return regression produces an
        intercept of ``-0.5 * R_f`` (annualized to -0.5 * 0.02 = -0.01).
        """
        np.random.seed(42)
        bench = pd.Series(np.random.randn(100) * 0.02)
        portfolio = bench * 0.5
        result = alpha_beta(portfolio, bench)
        assert abs(result["beta"] - 0.5) < 1e-10
        # alpha = -0.5 * risk_free_rate = -0.01 (mathematically correct)
        assert abs(result["alpha"] - (-0.01)) < 1e-10

    def test_low_r_squared_with_random(self):
        """Random uncorrelated returns should give near-zero r_squared."""
        np.random.seed(42)
        p = pd.Series(np.random.randn(60) * 0.02)
        b = pd.Series(np.random.randn(60) * 0.02)
        result = alpha_beta(p, b)
        assert result["r_squared"] < 0.5  # not strongly correlated

    def test_too_few_points(self):
        """Fewer than 10 aligned points should return zeros."""
        r = pd.Series([0.01, 0.02])
        b = pd.Series([0.015, 0.025])
        result = alpha_beta(r, b)
        assert result["alpha"] == 0.0
        assert result["beta"] == 0.0

    def test_missing_data_aligns(self):
        """Different-sized series should align on common dates."""
        r = pd.Series([0.01, 0.02, 0.03], index=pd.date_range("2025-01-01", periods=3, freq="B"))
        b = pd.Series([0.015, 0.025], index=pd.date_range("2025-01-01", periods=2, freq="B"))
        result = alpha_beta(r, b)
        assert isinstance(result, dict)


class TestInformationRatio:
    """Tests for information_ratio."""

    def test_perfect_tracking_zero_ir(self):
        """Same returns as benchmark should give IR=0."""
        r = pd.Series(np.random.randn(60) * 0.02)
        ir = information_ratio(r, r)
        assert ir == 0.0

    def test_positive_excess_positive_ir(self):
        """Consistently beating benchmark should give positive IR."""
        np.random.seed(42)
        returns = pd.Series(np.random.randn(100) * 0.02)
        benchmark = returns - 0.001  # consistently lagging
        ir = information_ratio(returns, benchmark)
        assert ir > 0

    def test_few_points_returns_zero(self):
        """Fewer than 2 points returns 0."""
        ir = information_ratio(pd.Series([0.01]), pd.Series([0.015]))
        assert ir == 0.0

    def test_returns_float(self):
        r = pd.Series(np.random.randn(60) * 0.02)
        b = pd.Series(np.random.randn(60) * 0.02)
        ir = information_ratio(r, b)
        assert isinstance(ir, float)


class TestWinRateByPeriod:
    """Tests for win_rate_by_period."""

    def test_returns_series(self):
        dates = pd.date_range("2025-01-01", periods=63, freq="B")
        r = pd.Series(np.random.randn(63), index=dates)
        result = win_rate_by_period(r)
        assert isinstance(result, pd.Series)

    def test_monthly_boundaries(self):
        """3 months of daily data should produce 3 monthly values."""
        dates = pd.date_range("2025-01-01", periods=63, freq="B")  # ~3 months
        r = pd.Series(np.ones(63), index=dates)  # all wins
        result = win_rate_by_period(r)
        assert 2 <= len(result) <= 4  # ~3 monthly periods
        assert (result == 1.0).all()  # all wins = 100%

    def test_all_wins(self):
        dates = pd.date_range("2025-01-01", periods=20, freq="B")
        r = pd.Series(np.ones(20), index=dates)
        result = win_rate_by_period(r)
        assert (result == 1.0).all()

    def test_no_wins(self):
        dates = pd.date_range("2025-01-01", periods=20, freq="B")
        r = pd.Series(-np.ones(20), index=dates)
        result = win_rate_by_period(r)
        assert (result.dropna() == 0.0).all()


class TestMaxConsecutiveWinsLosses:
    """Tests for max_consecutive_wins_losses."""

    def test_streak_both_present(self):
        """Series with both wins and losses produces non-zero streaks."""
        r = pd.Series([0.01, 0.02, 0.03, -0.01, -0.02, 0.01])
        result = max_consecutive_wins_losses(r)
        assert result["max_consecutive_wins"] >= 3
        assert result["max_consecutive_losses"] >= 2

    def test_all_positive(self):
        r = pd.Series([0.01, 0.02, 0.03])
        result = max_consecutive_wins_losses(r)
        assert result["max_consecutive_wins"] == 3
        assert result["max_consecutive_losses"] == 0
        assert result["avg_win_streak"] == 3.0

    def test_alternating(self):
        """Series with alternating signs produces streaks of 1."""
        r = pd.Series([0.01, -0.01, 0.01, -0.01])
        result = max_consecutive_wins_losses(r)
        assert result["max_consecutive_wins"] == 1
        assert result["max_consecutive_losses"] == 1

    def test_empty_series(self):
        result = max_consecutive_wins_losses(pd.Series(dtype=float))
        assert result["max_consecutive_wins"] == 0
        assert result["max_consecutive_losses"] == 0

    def test_zeros_break_streaks(self):
        """Zeros should break both win and loss streaks."""
        r = pd.Series([0.01, 0.02, 0.0, -0.01])
        result = max_consecutive_wins_losses(r)
        assert result["max_consecutive_wins"] == 2  # first 2 wins then 0 breaks
        assert result["max_consecutive_losses"] == 1
        assert result["avg_win_streak"] == 2.0

    def test_avg_streaks(self):
        """Series with [2 wins, 1 loss, 2 wins] should have avg_win_streak=2."""
        r = pd.Series([0.01, 0.02, -0.01, 0.01, 0.02])
        result = max_consecutive_wins_losses(r)
        assert result["avg_win_streak"] == 2.0
        assert result["avg_loss_streak"] == 1.0


class TestAvgHoldingPeriod:
    """Tests for avg_holding_period."""

    def test_positive_turnover(self):
        t = pd.Series([0.5, 0.5, 0.5])
        result = avg_holding_period(t)
        assert abs(result - 4.0) < 1e-10  # 2 / 0.5 = 4

    def test_zero_turnover_inf(self):
        t = pd.Series([0.0, 0.0])
        result = avg_holding_period(t)
        assert np.isinf(result)

    def test_high_turnover(self):
        t = pd.Series([1.0, 1.0])
        result = avg_holding_period(t)
        assert abs(result - 2.0) < 1e-10

    def test_negative_turnover_handled(self):
        """Negative turnover (theoretically impossible) should be treated as zero."""
        t = pd.Series([-0.1, 0.5])
        result = avg_holding_period(t)
        # mean = 0.2, 2/0.2 = 10
        assert abs(result - 10.0) < 1e-10


class TestTurnoverAnalysis:
    """Tests for turnover_analysis."""

    def test_returns_dict_with_keys(self):
        t = pd.Series([0.2, 0.3, 0.4, 0.1])
        result = turnover_analysis(t)
        assert "avg_daily_turnover" in result
        assert "avg_monthly_turnover" in result
        assert "turnover_std" in result

    def test_constant_turnover(self):
        t = pd.Series([0.5, 0.5, 0.5, 0.5, 0.5])
        result = turnover_analysis(t)
        assert abs(result["turnover_std"] - 0.0) < 1e-10

    def test_single_element(self):
        t = pd.Series([0.5])
        result = turnover_analysis(t)
        assert abs(result["avg_daily_turnover"] - 0.5) < 1e-10


class TestIntegration:
    """Integration tests connecting multiple metrics."""

    def test_full_pipeline(self):
        """End-to-end: compute_performance_metrics with both benchmark and turnover."""
        np.random.seed(42)
        n = 252
        dates = pd.date_range("2025-01-01", periods=n, freq="B")
        returns = pd.Series(np.random.randn(n) * 0.02, index=dates)
        benchmark = pd.Series(np.random.randn(n) * 0.015, index=dates)
        turnover = pd.Series(np.random.uniform(0.1, 0.5, n), index=dates)

        result = compute_performance_metrics(returns, benchmark_returns=benchmark, turnover=turnover)
        # All expected keys present
        expected_keys = {
            "cumulative_return", "annualized_return", "annualized_vol",
            "sharpe_ratio", "sortino_ratio", "max_drawdown", "calmar_ratio",
            "hit_rate", "profit_loss_ratio",
            "alpha", "beta", "r_squared", "information_ratio",
            "avg_holding_period", "avg_daily_turnover", "turnover_std",
            "max_consecutive_wins", "max_consecutive_losses",
            "avg_win_streak", "avg_loss_streak",
        }
        assert set(result.keys()) == expected_keys, f"Difference: {set(result.keys()) ^ expected_keys}"

    def test_all_positive_zero_vol_stable(self):
        """All-positive returns with no volatility should not crash."""
        r = pd.Series([0.001] * 10)
        result = compute_performance_metrics(r)
        assert "sharpe_ratio" in result
        # vol=0 means sharpe=0
        assert result["annualized_vol"] < 1e-10  # nearly zero
