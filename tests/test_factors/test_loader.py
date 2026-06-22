"""Tests for factor caching loader."""

from __future__ import annotations

import tempfile

import numpy as np
import pandas as pd
import pytest

from alphaforge.factors.base import FactorRegistry
from alphaforge.factors.loader import FactorLoader


@pytest.fixture
def loader() -> FactorLoader:
    tmp = tempfile.mkdtemp()
    return FactorLoader(tmp)


@pytest.fixture
def sample_data() -> pd.DataFrame:
    dates = pd.date_range("2025-01-01", periods=60, freq="B")
    symbols = ["600519.SH", "000858.SZ"]
    records = []
    for sym in symbols:
        for d in dates:
            records.append({
                "symbol": sym, "date": d, "close": np.random.uniform(10, 100),
                "volume": 1_000_000, "amount": 10_000_000,
                "turnover_rate": 0.5, "pe_ttm": 25, "pb": 5,
                "market_cap": 5e11, "limit_status": 0, "st_status": False,
            })
    return pd.DataFrame(records).set_index(["date", "symbol"])


def test_loader_cache_miss_computes(loader, sample_data):
    result = loader.load(
        "SMA_20",
        universe=["600519.SH"],
        date_range=("2025-01-01", "2025-12-31"),
        data=sample_data,
    )
    assert isinstance(result, pd.Series)
    assert len(result) > 0


def test_loader_cache_hit(loader, sample_data):
    r1 = loader.load(
        "RSI_14",
        universe=["600519.SH", "000858.SZ"],
        date_range=("2025-01-01", "2025-12-31"),
        data=sample_data,
    )
    r2 = loader.load(
        "RSI_14",
        universe=["600519.SH", "000858.SZ"],
        date_range=("2025-01-01", "2025-12-31"),
    )
    pd.testing.assert_series_equal(r1, r2)


def test_loader_force_recompute(loader, sample_data):
    r1 = loader.load(
        "SMA_20",
        universe=["600519.SH"],
        date_range=("2025-01-01", "2025-12-31"),
        data=sample_data,
    )
    r2 = loader.load(
        "SMA_20",
        universe=["600519.SH"],
        date_range=("2025-01-01", "2025-12-31"),
        data=sample_data,
        force_recompute=True,
    )
    pd.testing.assert_series_equal(r1, r2)


def test_loader_raises_on_cache_miss_no_data(loader):
    with pytest.raises(ValueError, match="data required"):
        loader.load("SMA_20", universe=[], date_range=("2025-01-01", "2025-12-31"))


def test_loader_raises_on_unknown_factor(loader, sample_data):
    with pytest.raises(KeyError, match="not registered"):
        loader.load("NONEXISTENT", universe=[], date_range=("2025-01-01", "2025-12-31"), data=sample_data)


def test_loader_invalidate(loader, sample_data):
    loader.load("SMA_20", universe=["600519.SH"], date_range=("2025-01-01", "2025-12-31"), data=sample_data)
    loader.invalidate("SMA_20")
    # Should recompute after invalidation
    r = loader.load("SMA_20", universe=["600519.SH"], date_range=("2025-01-01", "2025-12-31"), data=sample_data)
    assert isinstance(r, pd.Series)


def test_loader_clear_all(loader, sample_data):
    loader.load("SMA_20", universe=["600519.SH"], date_range=("2025-01-01", "2025-12-31"), data=sample_data)
    loader.load("RSI_14", universe=["600519.SH"], date_range=("2025-01-01", "2025-12-31"), data=sample_data)
    loader.invalidate()  # clear all
    r1 = loader.load("SMA_20", universe=["600519.SH"], date_range=("2025-01-01", "2025-12-31"), data=sample_data)
    assert isinstance(r1, pd.Series)
