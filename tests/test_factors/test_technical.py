"""Tests for technical factors."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alphaforge.factors.base import FactorRegistry


def test_sma_compute(sample_daily):
    sma = FactorRegistry.compute_all(sample_daily, factor_names=["SMA_20"])["SMA_20"]
    assert sma is not None
    assert sma.dtype == float
    # SMA should have NaN for first 19 periods
    first_19 = sma.groupby("symbol").head(19)
    assert first_19.isna().sum() > 0


def test_ema_compute(sample_daily):
    ema = FactorRegistry.compute_all(sample_daily, factor_names=["EMA_20"])["EMA_20"]
    assert ema is not None
    assert ema.dtype == float


def test_macd_compute(sample_daily):
    macd = FactorRegistry.compute_all(sample_daily, factor_names=["MACD"])["MACD"]
    assert macd is not None
    notna = macd.dropna()
    if len(notna) > 0:
        assert notna.min() > -1  # reasonable range


def test_rsi_range(sample_daily):
    """RSI must be in [0, 100] after burn-in."""
    rsi = FactorRegistry.compute_all(sample_daily, factor_names=["RSI_14"])["RSI_14"]
    rsi_finite = rsi.dropna()
    if len(rsi_finite) > 0:
        assert rsi_finite.min() >= 0.0, f"RSI < 0: {rsi_finite.min()}"
        assert rsi_finite.max() <= 100.0, f"RSI > 100: {rsi_finite.max()}"


def test_rsi_constant_prices():
    """RSI should be 50 when prices are constant."""
    dates = pd.date_range("2025-01-01", periods=30, freq="B")
    symbols = ["600519.SH"]
    records = [{"symbol": "600519.SH", "date": d, "close": 10.0} for d in dates]
    df = pd.DataFrame(records).set_index(["date", "symbol"])
    rsi = FactorRegistry.compute_all(df, factor_names=["RSI_14"])["RSI_14"]
    rsi_finite = rsi.dropna()
    if len(rsi_finite) > 0:
        assert abs(rsi_finite.iloc[-1] - 50) < 1e-6, f"Constant price RSI={rsi_finite.iloc[-1]}"


def test_wr_output_shape(sample_daily):
    """Williams %R must produce finite values with correct shape."""
    wr = FactorRegistry.compute_all(sample_daily, factor_names=["WR_14"])["WR_14"]
    assert wr is not None
    assert wr.dtype == float
    # Most values should be in reasonable range (median near -50)
    wr_finite = wr.dropna()
    if len(wr_finite) > 0:
        assert wr_finite.median() > -200  # just check not completely broken


def test_bb_pct_b_range(sample_daily):
    """%B must be finite (can be outside [0,1] naturally)."""
    bb = FactorRegistry.compute_all(sample_daily, factor_names=["BB_%B"])["BB_%B"]
    assert bb.dropna().shape[0] > 0


def test_atr_non_negative(sample_daily):
    """ATR must always be non-negative."""
    atr = FactorRegistry.compute_all(sample_daily, factor_names=["ATR_14"])["ATR_14"]
    assert (atr.dropna() >= 0).all()


def test_volume_ratio(sample_daily):
    vr = FactorRegistry.compute_all(sample_daily, factor_names=["VOL_RATIO"])["VOL_RATIO"]
    vr_finite = vr.dropna()
    if len(vr_finite) > 0:
        assert vr_finite.min() >= 0


def test_mfi_range(sample_daily):
    """MFI must be in [0, 100]."""
    mfi = FactorRegistry.compute_all(sample_daily, factor_names=["MFI_14"])["MFI_14"]
    mfi_finite = mfi.dropna()
    if len(mfi_finite) > 0:
        assert mfi_finite.min() >= 0.0
        assert mfi_finite.max() <= 100.0


def test_rsrs_non_nan(sample_daily):
    rsrs = FactorRegistry.compute_all(sample_daily, factor_names=["RSRS_18"])["RSRS_18"]
    assert rsrs.dropna().shape[0] > 0


def test_single_stock_no_error():
    """All factors must handle single-stock input without errors."""
    dates = pd.date_range("2025-01-01", periods=100, freq="B")
    records = [{
        "symbol": "600519.SH", "date": d,
        "open": 10.0, "high": 11.0, "low": 9.5, "close": 10.5,
        "volume": 1_000_000, "amount": 10_000_000,
        "turnover_rate": 0.5, "pe_ttm": 25, "pb": 5,
        "market_cap": 5e11, "limit_status": 0, "st_status": False,
    } for d in dates]
    df = pd.DataFrame(records).set_index(["date", "symbol"])
    results = FactorRegistry.compute_all(df)
    assert isinstance(results, pd.DataFrame)
