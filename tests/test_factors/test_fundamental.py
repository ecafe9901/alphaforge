"""Tests for fundamental factors."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alphaforge.factors.base import FactorRegistry


def test_pe_ttm(sample_daily):
    pe = FactorRegistry.compute_all(sample_daily, factor_names=["PE_TTM"])["PE_TTM"]
    assert pe is not None
    assert pe.dtype == float


def test_pb(sample_daily):
    pb = FactorRegistry.compute_all(sample_daily, factor_names=["PB"])["PB"]
    assert pb is not None


def test_revenue_growth(sample_financial):
    """Revenue growth with synthetic quarterly data."""
    result = FactorRegistry.compute_all(sample_financial, factor_names=["REVENUE_GROWTH_YOY"])
    assert "REVENUE_GROWTH_YOY" in result.columns
    rg = result["REVENUE_GROWTH_YOY"].dropna()
    if len(rg) > 0:
        assert np.isfinite(rg).all()


def test_net_profit_growth(sample_financial):
    result = FactorRegistry.compute_all(sample_financial, factor_names=["NP_GROWTH_YOY"])
    assert "NP_GROWTH_YOY" in result.columns
    ng = result["NP_GROWTH_YOY"].dropna()
    if len(ng) > 0:
        assert np.isfinite(ng).all()


def test_eps_growth(sample_financial):
    result = FactorRegistry.compute_all(sample_financial, factor_names=["EPS_GROWTH_YOY"])
    assert "EPS_GROWTH_YOY" in result.columns


def test_roe_ttm(sample_financial):
    result = FactorRegistry.compute_all(sample_financial, factor_names=["ROE_TTM"])
    assert "ROE_TTM" in result.columns
    roe = result["ROE_TTM"].dropna()
    if len(roe) > 0:
        assert (roe > 0).any()


def test_net_margin_ttm(sample_financial):
    result = FactorRegistry.compute_all(sample_financial, factor_names=["NET_MARGIN_TTM"])
    assert "NET_MARGIN_TTM" in result.columns


def test_debt_to_equity(sample_financial):
    result = FactorRegistry.compute_all(sample_financial, factor_names=["DEBT_TO_EQUITY"])
    assert "DEBT_TO_EQUITY" in result.columns
    de = result["DEBT_TO_EQUITY"].dropna()
    if len(de) > 0:
        assert (de >= 0).all()


def test_all_fundamental_together(sample_financial):
    fundamental_names = [
        "REVENUE_GROWTH_YOY", "NP_GROWTH_YOY", "EPS_GROWTH_YOY",
        "ROE_TTM", "NET_MARGIN_TTM", "DEBT_TO_EQUITY",
    ]
    results = FactorRegistry.compute_all(sample_financial, factor_names=fundamental_names)
    for name in fundamental_names:
        assert name in results.columns, f"Missing fundamental factor: {name}"
