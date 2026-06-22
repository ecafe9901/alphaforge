"""ST flag factor — 1 if ST or *ST, 0 otherwise."""

from __future__ import annotations

import pandas as pd

from alphaforge.factors.base import FactorBase, register_factor


@register_factor(
    name="ST_FLAG",
    category="alternative",
    requires=["st_status"],
    params={},
)
class StFlagFactor(FactorBase):
    """Binary ST flag.

    1 = stock is ST or *ST (special treatment).
    0 = normal trading.
    ST stocks have ±5% price limits (vs ±10% for normal main-board stocks).
    """

    def compute(self, df: pd.DataFrame) -> pd.Series:
        if "st_status" in df.columns:
            return df["st_status"].astype(float)
        return pd.Series(0.0, index=df.index)
