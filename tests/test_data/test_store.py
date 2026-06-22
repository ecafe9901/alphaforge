"""Tests for the ParquetStore."""

from __future__ import annotations

import tempfile

import pandas as pd
import pytest

from alphaforge.data.store import ParquetStore


@pytest.fixture
def sample_df() -> pd.DataFrame:
    return pd.DataFrame({
        "symbol": ["600519.SH", "600519.SH", "000858.SZ"],
        "date": pd.to_datetime(["2025-01-01", "2025-01-02", "2025-01-01"]),
        "close": [1475.0, 1480.0, 121.0],
        "volume": [1_000_000, 1_500_000, 800_000],
    })


def test_write_and_read(sample_df):
    with tempfile.TemporaryDirectory() as tmp:
        store = ParquetStore(tmp)
        store.write("daily", sample_df)
        assert store.exists("daily")

        read_back = store.read("daily")
        assert len(read_back) == 3
        assert set(read_back.columns) == set(sample_df.columns)


def test_read_with_filter(sample_df):
    with tempfile.TemporaryDirectory() as tmp:
        store = ParquetStore(tmp)
        store.write("daily", sample_df)

        filtered = store.read("daily", symbols=["600519.SH"])
        assert len(filtered) == 2
        assert (filtered["symbol"] == "600519.SH").all()


def test_read_with_columns(sample_df):
    with tempfile.TemporaryDirectory() as tmp:
        store = ParquetStore(tmp)
        store.write("daily", sample_df)

        result = store.read("daily", columns=["symbol", "close"])
        assert list(result.columns) == ["symbol", "close"]


def test_read_missing_table():
    with tempfile.TemporaryDirectory() as tmp:
        store = ParquetStore(tmp)
        result = store.read("financial")
        assert result.empty


def test_read_with_date_filter(sample_df):
    with tempfile.TemporaryDirectory() as tmp:
        store = ParquetStore(tmp)
        store.write("daily", sample_df)

        result = store.read("daily", start="2025-01-02")
        assert len(result) == 1
        assert str(result.iloc[0]["date"].date()) == "2025-01-02"
