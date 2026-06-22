"""Tests for the data cleaning pipeline."""

from __future__ import annotations

import pandas as pd
import pytest

from alphaforge.data.cleaner import clean_daily, detect_price_limits, mark_suspended


@pytest.fixture
def sample_raw() -> pd.DataFrame:
    return pd.DataFrame({
        "symbol": ["600519.SH", "600519.SH", "600519.SH", "000858.SZ", "000858.SZ"],
        "date": pd.to_datetime(["2025-06-02", "2025-06-03", "2025-06-04",
                                "2025-06-02", "2025-06-03"]),
        "open": [1470.0, 1475.0, 1480.0, 120.0, 121.0],
        "high": [1480.0, 1485.0, 1490.0, 121.5, 122.0],
        "low": [1465.0, 1470.0, 1475.0, 119.5, 120.5],
        "close": [1475.0, 1480.0, 1488.0, 121.0, 121.5],
        "volume": [1_000_000, 1_500_000, 1_200_000, 800_000, 900_000],
        "amount": [1.47e9, 1.48e9, 1.49e9, 9.6e7, 9.7e7],
        "pct_chg": [0.5, 1.2, 0.8, -0.3, 0.5],
    })


def test_clean_daily_removes_nan(sample_raw):
    df_bad = sample_raw.copy()
    df_bad.loc[0, "close"] = None
    result = clean_daily(df_bad)
    assert len(result) == 4  # row 0 removed
    assert result["symbol"].nunique() == 2


def test_clean_daily_removes_non_positive():
    df = pd.DataFrame({
        "symbol": ["600519.SH"],
        "date": pd.to_datetime(["2025-06-02"]),
        "open": [0.0],
        "high": [10.0],
        "low": [9.0],
        "close": [9.5],
    })
    result = clean_daily(df)
    assert result.empty


def test_clean_daily_deduplicates():
    df = pd.DataFrame({
        "symbol": ["600519.SH", "600519.SH"],
        "date": pd.to_datetime(["2025-06-02", "2025-06-02"]),
        "open": [1470.0, 1471.0],
        "high": [1480.0, 1481.0],
        "low": [1465.0, 1465.0],
        "close": [1475.0, 1475.0],
    })
    result = clean_daily(df)
    assert len(result) == 1  # only first kept


def test_clean_daily_sorts():
    df = pd.DataFrame({
        "symbol": ["600519.SH", "000858.SZ"],
        "date": pd.to_datetime(["2025-06-03", "2025-06-02"]),
        "open": [1470.0, 120.0],
        "high": [1480.0, 121.0],
        "low": [1465.0, 119.0],
        "close": [1475.0, 120.5],
    })
    result = clean_daily(df)
    # Sorted by (symbol, date): 000858.SZ < 600519.SH alphabetically
    assert result.iloc[0]["symbol"] == "000858.SZ"
    assert result.iloc[1]["symbol"] == "600519.SH"


def test_detect_price_limits():
    df = pd.DataFrame({
        "symbol": ["600519.SH", "600519.SH", "600519.SH"],
        "close": [10.0, 11.0, 9.0],
        "pct_chg": [0.5, 10.0, -9.8],
    })
    result = detect_price_limits(df)
    assert list(result["limit_status"]) == [0, 1, -1]


def test_mark_suspended_no_calendar():
    df = pd.DataFrame({"volume": [0, 1000, 0]})
    result = mark_suspended(df)
    assert list(result["suspended"]) == [False, False, False]
