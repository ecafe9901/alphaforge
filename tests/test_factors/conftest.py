"""Shared fixtures for factor tests."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest


@pytest.fixture
def sample_daily() -> pd.DataFrame:
    """10 stocks, 120 trading days of realistic OHLCV data."""
    np.random.seed(42)
    dates = pd.date_range("2025-01-01", periods=120, freq="B")
    symbols = [f"{600000+i}.SH" for i in range(10)]
    records = []
    for sym in symbols:
        price = np.random.uniform(10, 100)
        for d in dates:
            vol = np.random.uniform(-0.02, 0.02)
            records.append({
                "symbol": sym, "date": d,
                "open": price, "high": price * 1.015,
                "low": price * 0.985, "close": price * (1 + vol),
                "volume": np.random.randint(1e5, 1e7),
                "amount": price * np.random.randint(1e5, 1e7),
                "turnover_rate": np.random.uniform(0.1, 5),
                "pe_ttm": np.random.uniform(10, 50),
                "pb": np.random.uniform(1, 10),
                "market_cap": np.random.uniform(1e9, 1e12),
                "limit_status": 0,
                "st_status": False,
            })
            price *= 1 + vol
    return pd.DataFrame(records).set_index(["date", "symbol"])


@pytest.fixture
def sample_financial() -> pd.DataFrame:
    """Quarterly financial data for fundamental factor tests."""
    symbols = ["600519.SH", "000858.SZ"]
    rows = []
    for y in range(2023, 2026):
        for q_end, ann_month in [("03-31", 5), ("06-30", 9), ("09-30", 11), ("12-31", 5)]:
            report_date = pd.Timestamp(f"{y}-{q_end}")
            ann_year = y + 1 if q_end == "12-31" else y
            ann_date = pd.Timestamp(f"{ann_year}-{ann_month:02d}-01")
            for sym in symbols:
                base = 100 if sym == "600519.SH" else 10
                rows.append({
                    "symbol": sym,
                    "ann_date": ann_date,
                    "report_date": report_date,
                    "revenue": base * np.random.uniform(0.9, 1.1),
                    "net_profit": base * 0.3 * np.random.uniform(0.9, 1.1),
                    "eps": np.random.uniform(0.5, 5),
                    "roe": np.random.uniform(0.08, 0.25),
                    "equity": base * 3 * np.random.uniform(0.9, 1.1),
                    "total_assets": base * 5 * np.random.uniform(0.9, 1.1),
                    "total_liabilities": base * 2 * np.random.uniform(0.9, 1.1),
                    "gross_margin": np.random.uniform(0.3, 0.7),
                    "net_margin": np.random.uniform(0.1, 0.3),
                })
    return pd.DataFrame(rows)


@pytest.fixture
def sample_industries() -> pd.DataFrame:
    """Industry mapping."""
    return pd.DataFrame({
        "symbol": ["600519.SH", "600000.SH", "000858.SZ", "000001.SZ"],
        "industry_shenwan": ["食品饮料", "银行", "食品饮料", "银行"],
    })
