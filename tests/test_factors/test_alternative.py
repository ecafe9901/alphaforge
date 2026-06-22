"""Tests for alternative (A-share specific) factors."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alphaforge.factors.base import FactorRegistry


def test_size_factor(sample_daily):
    size = FactorRegistry.compute_all(sample_daily, factor_names=["SIZE"])["SIZE"]
    assert size is not None
    assert (size > 0).all()
    # log(1e9) ≈ 20.7, log(1e12) ≈ 27.6
    assert size.quantile(0.05) > 15
    assert size.quantile(0.95) < 30


def test_turnover_1m(sample_daily):
    to = FactorRegistry.compute_all(sample_daily, factor_names=["TURNOVER_1M"])["TURNOVER_1M"]
    assert to is not None
    to_finite = to.dropna()
    if len(to_finite) > 0:
        assert (to_finite >= 0).all()


def test_turnover_3m(sample_daily):
    to = FactorRegistry.compute_all(sample_daily, factor_names=["TURNOVER_3M"])["TURNOVER_3M"]
    assert to is not None
    assert to.dropna().shape[0] > 0


def test_limit_count():
    """Test consecutive limit-up/down counting."""
    dates = pd.date_range("2025-01-01", periods=10, freq="B")
    records = [
        {"symbol": "600519.SH", "date": d, "limit_status": s}
        for d, s in zip(dates, [0, 1, 1, 1, 0, -1, -1, 0, 1, 0])
    ]
    df = pd.DataFrame(records).set_index(["date", "symbol"])
    lc = FactorRegistry.compute_all(df, factor_names=["LIMIT_COUNT"])["LIMIT_COUNT"]
    vals = lc.values
    assert vals[0] == 0  # no limit
    assert vals[1] == 1  # 1st limit-up
    assert vals[2] == 2  # 2nd consecutive
    assert vals[3] == 3  # 3rd consecutive
    assert vals[4] == 0  # reset
    assert vals[5] == -1  # limit-down
    assert vals[6] == -2  # 2nd consecutive down
    assert vals[7] == 0  # reset
    assert vals[8] == 1  # limit-up again
    assert vals[9] == 0  # reset


def test_ipo_age(sample_daily):
    """IPO age requires list_date in the dataframe."""
    df = sample_daily.copy()
    df["list_date"] = pd.Timestamp("2020-01-01")
    age = FactorRegistry.compute_all(df, factor_names=["IPO_AGE"])["IPO_AGE"]
    assert age is not None
    age_finite = age.dropna()
    if len(age_finite) > 0:
        assert (age_finite >= 0).all()


def test_ipo_age_no_list_date(sample_daily):
    """If list_date is missing, IPO_AGE is silently skipped (required col missing)."""
    results = FactorRegistry.compute_all(sample_daily, factor_names=["IPO_AGE"])
    assert "IPO_AGE" not in results.columns or results["IPO_AGE"].isna().all()


def test_st_flag(sample_daily):
    st = FactorRegistry.compute_all(sample_daily, factor_names=["ST_FLAG"])["ST_FLAG"]
    assert st is not None
    assert st.dtype == float
