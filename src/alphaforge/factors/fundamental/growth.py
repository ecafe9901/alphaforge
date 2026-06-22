"""Growth factors: YoY revenue/net profit/EPS growth."""

from __future__ import annotations

import numpy as np
import pandas as pd

from alphaforge.factors.base import FactorBase, register_factor


def _yoy_growth(df: pd.DataFrame, col: str) -> pd.Series:
    """Compute YoY growth for a financial column.

    Financial data is quarterly.  YoY = (value[t] - value[t-4Q]) / |value[t-4Q]|.
    Uses absolute denominator so that growth direction is preserved when the
    base period is negative.  Returns NaN when base is zero or NaN.

    Data is aligned by ``ann_date`` (publish date) to prevent look-ahead.
    """
    if col not in df.columns:
        return pd.Series(index=df.index, dtype=float)

    def _by_symbol(group: pd.DataFrame) -> pd.Series:
        sorted_g = group.sort_values("ann_date")
        base = sorted_g[col].shift(4)
        val = sorted_g[col]
        # YoY = (val - base) / |base|, NaN when base is 0 or NaN
        result = (val - base) / base.abs().replace(0, float("nan"))
        return result.replace([np.inf, -np.inf], float("nan"))

    return df.groupby("symbol", group_keys=False).apply(_by_symbol)


@register_factor(
    name="REVENUE_GROWTH_YOY",
    category="fundamental",
    requires=["revenue", "ann_date"],
    params={},
)
class RevenueGrowthFactor(FactorBase):
    """YoY revenue growth rate."""

    def compute(self, df: pd.DataFrame) -> pd.Series:
        return _yoy_growth(df, "revenue")


@register_factor(
    name="NP_GROWTH_YOY",
    category="fundamental",
    requires=["net_profit", "ann_date"],
    params={},
)
class NetProfitGrowthFactor(FactorBase):
    """YoY net profit growth rate."""

    def compute(self, df: pd.DataFrame) -> pd.Series:
        return _yoy_growth(df, "net_profit")


@register_factor(
    name="EPS_GROWTH_YOY",
    category="fundamental",
    requires=["eps", "ann_date"],
    params={},
)
class EpsGrowthFactor(FactorBase):
    """YoY EPS growth rate."""

    def compute(self, df: pd.DataFrame) -> pd.Series:
        return _yoy_growth(df, "eps")
