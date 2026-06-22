"""Valuation factors: PE_TTM, PB, PS_TTM."""

from __future__ import annotations

import pandas as pd

from alphaforge.factors.base import FactorBase, register_factor


@register_factor(
    name="PE_TTM", category="fundamental", requires=["close", "pe_ttm"], params={}
)
class PeTtmFactor(FactorBase):
    """Trailing P/E ratio.

    If ``pe_ttm`` column is available, returns it directly.
    Otherwise computes ``close / eps_ttm`` (not yet implemented).
    """

    def compute(self, df: pd.DataFrame) -> pd.Series:
        if "pe_ttm" in df.columns:
            return df["pe_ttm"]
        return pd.Series(index=df.index, dtype=float)


@register_factor(
    name="PB", category="fundamental", requires=["close", "pb"], params={}
)
class PbFactor(FactorBase):
    """Price-to-Book ratio."""

    def compute(self, df: pd.DataFrame) -> pd.Series:
        if "pb" in df.columns:
            return df["pb"]
        return pd.Series(index=df.index, dtype=float)


@register_factor(
    name="PS_TTM", category="fundamental", requires=["close", "ps_ttm"], params={}
)
class PsTtmFactor(FactorBase):
    """Price-to-Sales ratio (TTM)."""

    def compute(self, df: pd.DataFrame) -> pd.Series:
        if "ps_ttm" in df.columns:
            return df["ps_ttm"]
        return pd.Series(index=df.index, dtype=float)
