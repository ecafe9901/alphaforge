"""Tests for factor base and registry."""

from __future__ import annotations

import pandas as pd

from alphaforge.factors.base import FactorBase, FactorRegistry, register_factor


def test_registry_list():
    factors = FactorRegistry.list_factors()
    assert isinstance(factors, list)
    assert len(factors) > 0


def test_registry_get():
    fcls = FactorRegistry.get("SMA_20")
    assert fcls is not None
    assert fcls.name == "SMA_20"
    assert "close" in fcls.requires


def test_registry_get_unknown():
    assert FactorRegistry.get("NONEXISTENT") is None


def test_register_factor_decorator():
    @register_factor(name="TEST_FACTOR", category="technical", requires=["close"], params={"x": 1})
    class TestFactor(FactorBase):
        def compute(self, df):
            return df["close"]

    fcls = FactorRegistry.get("TEST_FACTOR")
    assert fcls is not None
    assert fcls.category == "technical"
    assert fcls.params == {"x": 1}


def test_factor_config():
    from alphaforge.factors.base import FactorConfig
    fc = FactorConfig(name="RSI_14", params={"window": 14}, weight=2.0)
    assert fc.name == "RSI_14"
    assert fc.params == {"window": 14}
    assert fc.weight == 2.0


def test_compute_all_smoke(sample_daily):
    results = FactorRegistry.compute_all(sample_daily)
    assert isinstance(results, pd.DataFrame)
    assert results.shape[1] > 0
    assert "SMA_20" in results.columns


def test_compute_all_nonexistent_factor(sample_daily):
    """compute_all should not crash on missing factors."""
    results = FactorRegistry.compute_all(sample_daily, factor_names=["NONEXISTENT"])
    assert isinstance(results, pd.DataFrame)
    assert results.empty


def test_compute_all_missing_columns(sample_daily):
    """Factors with missing required columns should be silently skipped."""
    df_no_close = sample_daily.drop(columns=["close"])
    results = FactorRegistry.compute_all(df_no_close)
    # Should still compute factors that don't need close
    assert "SIZE" in results.columns
