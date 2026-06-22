"""Tests for factor evaluation metrics."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alphaforge.factors.evaluator import (
    compute_forward_returns,
    decile_analysis,
    fama_macbeth,
    ic,
    icir,
    factor_correlation_matrix,
    factor_turnover,
)


@pytest.fixture
def sample_data() -> tuple[pd.Series, pd.Series]:
    """Synthetic factor and forward return with known relationship."""
    dates = pd.date_range("2025-01-01", periods=20, freq="B")
    symbols = [f"{600000+i}.SH" for i in range(30)]
    np.random.seed(42)
    idx = pd.MultiIndex.from_product([dates, symbols], names=["date", "symbol"])
    n = len(idx)

    factor = pd.Series(np.random.randn(n), index=idx)
    # forward_return = factor * 0.5 + noise
    forward = pd.Series(factor.values * 0.5 + np.random.randn(n) * 0.1, index=idx)
    return factor, forward


def test_ic_returns_series(sample_data):
    factor, forward = sample_data
    ic_series = ic(factor, forward)
    assert isinstance(ic_series, pd.Series)
    assert len(ic_series) > 0


def test_ic_self_correlation():
    """IC of a factor with itself should be 1.0."""
    dates = pd.date_range("2025-01-01", periods=5, freq="B")
    symbols = [f"{600000+i}.SH" for i in range(20)]
    idx = pd.MultiIndex.from_product([dates, symbols], names=["date", "symbol"])
    factor = pd.Series(np.random.randn(len(idx)), index=idx)
    ic_series = ic(factor, factor)
    assert ic_series.dropna().abs().mean() > 0.99


def test_icir_float(sample_data):
    factor, forward = sample_data
    ic_series = ic(factor, forward)
    result = icir(ic_series)
    assert isinstance(result, float)


def test_icir_empty():
    assert icir(pd.Series(dtype=float)) == 0.0


def test_compute_forward_returns(sample_data):
    factor, _ = sample_data
    # Build close from factor values
    close = pd.Series(100 + np.cumsum(np.random.randn(len(factor)) * 0.1), index=factor.index)
    fwd = compute_forward_returns(close, periods=[1, 5])
    assert isinstance(fwd, pd.DataFrame)
    assert "ret_1d" in fwd.columns
    assert "ret_5d" in fwd.columns


def test_decile_analysis(sample_data):
    factor, forward = sample_data
    da = decile_analysis(factor, forward, n_bins=5)
    assert "decile_returns" in da
    assert "long_short" in da
    assert isinstance(da["spread_mean"], float)
    assert isinstance(da["spread_t_stat"], float)


def test_decile_monotonicity():
    """With a perfect predictor, decile returns should be monotonic."""
    dates = pd.date_range("2025-01-01", periods=10, freq="B")
    symbols = [f"{600000+i}.SH" for i in range(50)]
    np.random.seed(42)
    idx = pd.MultiIndex.from_product([dates, symbols], names=["date", "symbol"])
    n = len(idx)
    factor = pd.Series(np.random.randn(n), index=idx)
    forward = pd.Series(factor.values * 0.5, index=idx)  # perfect linear

    da = decile_analysis(factor, forward, n_bins=10)
    dr = da["decile_returns"]
    if not dr.empty:
        means = dr.mean()
        # Higher decile should have higher return
        correlations = [means[i] < means[i + 1] for i in range(1, 10)]
        assert sum(correlations) > 5, "Weak monotonicity"


def test_fama_macbeth(sample_data):
    factor, forward = sample_data
    fm = fama_macbeth(factor, forward)
    assert "mean_gamma" in fm
    assert "t_stat" in fm
    assert "n_periods" in fm
    assert fm["n_periods"] > 0


def test_fama_macbeth_too_few():
    """Fama-MacBeth should return zeros with too little data."""
    factor = pd.Series([1.0, 2.0], index=pd.MultiIndex.from_tuples(
        [("2025-01-01", "A"), ("2025-01-01", "B")],
        names=["date", "symbol"],
    ))
    forward = pd.Series([0.1, 0.2], index=factor.index)
    fm = fama_macbeth(factor, forward)
    assert fm["n_periods"] == 0


def test_factor_correlation_matrix(sample_data):
    factor, _ = sample_data
    df = pd.DataFrame({"f1": factor, "f2": factor * -1})
    corr = factor_correlation_matrix(df)
    assert isinstance(corr, pd.DataFrame)
    assert corr.shape == (2, 2)
    assert abs(corr.iloc[0, 1] - (-1.0)) < 1e-6


def test_factor_turnover(sample_data):
    factor, _ = sample_data
    to = factor_turnover(factor, quantiles=5)
    assert isinstance(to, float)
    assert 0 <= to <= 1


def test_factor_turnover_single_date():
    s = pd.Series([1.0], index=pd.MultiIndex.from_tuples(
        [("2025-01-01", "A")], names=["date", "symbol"],
    ))
    assert factor_turnover(s) == 0.0
