"""Shared fixtures and configuration for AlphaForge tests."""

from __future__ import annotations

import pandas as pd
import pytest


@pytest.fixture
def sample_daily_data() -> pd.DataFrame:
    """Create a small sample of daily OHLCV data for testing."""
    dates = pd.date_range("2024-01-01", "2024-01-10", freq="B")
    symbols = ["000001.SZ", "600519.SH", "000300.SH"]

    records = []
    for date in dates:
        for sym in symbols:
            records.append({
                "symbol": sym,
                "date": date,
                "open": 10.0,
                "high": 10.5,
                "low": 9.8,
                "close": 10.2,
                "volume": 1_000_000,
                "amount": 10_200_000,
            })
    df = pd.DataFrame(records)
    df.set_index(["date", "symbol"], inplace=True)
    return df


@pytest.fixture
def sample_config() -> dict:
    """Sample configuration dictionary."""
    return {
        "project": {"name": "test_project", "base_currency": "CNY"},
        "data": {"default_source": "akshare", "local_path": "/tmp/test_data"},
        "backtest": {
            "default_mode": "vectorized",
            "benchmark": "000300.SH",
        },
    }
