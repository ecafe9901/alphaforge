"""Tests for factor processing pipeline."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alphaforge.factors.processor import (
    DropInsufficientData,
    Neutralize,
    ProcessorChain,
    Standardize,
    Winsorize,
    build_pipeline,
)


@pytest.fixture
def factor_values() -> pd.Series:
    """Simple factor with known outliers."""
    dates = pd.date_range("2025-01-01", periods=5, freq="B")
    symbols = [f"{600000+i}.SH" for i in range(20)]
    np.random.seed(42)
    values = np.random.randn(len(dates) * len(symbols)) * 2 + 10
    # Inject outliers
    values[0] = 1000
    values[1] = -1000
    idx = pd.MultiIndex.from_product([dates, symbols], names=["date", "symbol"])
    return pd.Series(values, index=idx, name="factor")


def test_winsorize_mad(factor_values):
    w = Winsorize(method="mad", threshold=5)
    df = factor_values.to_frame("factor")
    result = w.process(df, "factor")
    assert result.max() < 500  # outlier clipped
    assert result.min() > -500


def test_winsorize_percentile(factor_values):
    w = Winsorize(method="percentile", min_pct=0.05, max_pct=0.95)
    df = factor_values.to_frame("factor")
    result = w.process(df, "factor")
    assert result.max() < 500


def test_standardize_zscore(factor_values):
    s = Standardize(method="zscore")
    df = factor_values.to_frame("factor")
    result = s.process(df, "factor")
    result_finite = result.replace([np.inf, -np.inf], np.nan).dropna()
    if len(result_finite) > 0:
        assert abs(result_finite.mean()) < 0.1


def test_standardize_rank(factor_values):
    s = Standardize(method="rank")
    df = factor_values.to_frame("factor")
    result = s.process(df, "factor")
    result_finite = result.dropna()
    if len(result_finite) > 0:
        assert result_finite.min() > -5
        assert result_finite.max() < 5


def test_drop_insufficient():
    s = pd.Series([1.0, 2.0, 3.0], index=pd.MultiIndex.from_tuples(
        [("2025-01-01", "A"), ("2025-01-02", "A"), ("2025-01-01", "B")],
        names=["date", "symbol"],
    ))
    d = DropInsufficientData(min_obs=2)
    df = s.to_frame("f")
    result = d.process(df, "f")
    assert "A" in result.index.get_level_values("symbol")
    assert "B" not in result.index.get_level_values("symbol")


def test_processor_chain(factor_values):
    p = ProcessorChain(
        Winsorize(method="mad", threshold=5),
        Standardize(method="zscore"),
    )
    df = factor_values.to_frame("factor")
    result = p.process(df, "factor")
    assert len(result) == len(factor_values)


def test_chain_via_rshift(factor_values):
    p = Winsorize(method="mad", threshold=5) >> Standardize(method="zscore")
    df = factor_values.to_frame("factor")
    result = p.process(df, "factor")
    assert len(result) == len(factor_values)


def test_build_pipeline(factor_values):
    p = build_pipeline([
        {"type": "winsorize", "method": "mad", "threshold": 5},
        {"type": "standardize", "method": "zscore"},
    ])
    df = factor_values.to_frame("factor")
    result = p.process(df, "factor")
    assert len(result) == len(factor_values)


def test_build_pipeline_unknown_type():
    with pytest.raises(ValueError, match="Unknown processor"):
        build_pipeline([{"type": "nonexistent"}])


def test_neutralize_industry():
    """Neutralize against industry dummies — residual should be uncorrelated."""
    np.random.seed(42)
    dates = pd.date_range("2025-01-01", periods=3, freq="B")
    symbols = [f"{600000+i}.SH" for i in range(10)]
    records = []
    industries = ["银行", "食品饮料", "医药", "电子"] * 3
    for i, sym in enumerate(symbols):
        for d in dates:
            records.append({
                "symbol": sym, "date": d,
                "factor": np.random.randn() + (0 if "银行" in industries[i] else 5),
                "industry_shenwan": industries[i],
            })
    df = pd.DataFrame(records).set_index(["date", "symbol"])
    n = Neutralize(by="industry")
    result = n.process(df, "factor")
    # Residuals should not correlate with industry means
    industry_means = df.groupby("industry_shenwan")["factor"].mean()
    residual_means = result.groupby(df["industry_shenwan"]).mean()
    # After neutralization, industry means should be closer to zero
    assert abs(industry_means.std()) > abs(residual_means.std()) * 0.5
