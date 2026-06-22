"""Quality factors: ROE(TTM), net margin(TTM)."""

from __future__ import annotations

import pandas as pd

from alphaforge.factors.base import FactorBase, register_factor


@register_factor(
    name="ROE_TTM", category="fundamental", requires=["net_profit", "equity"], params={}
)
class RoeTtmFactor(FactorBase):
    """Trailing 12-month Return on Equity.

    If ``roe`` column is available, returns it directly.
    Otherwise computes ``net_profit_TTM / average_equity``.
    """

    def compute(self, df: pd.DataFrame) -> pd.Series:
        if "roe" in df.columns:
            return df["roe"]

        def _ttm_roe(group: pd.DataFrame) -> pd.Series:
            np_sum = group["net_profit"].rolling(4, min_periods=4).sum()
            equity_avg = group["equity"].rolling(4, min_periods=4).mean()
            return np_sum / equity_avg.replace(0, float("nan"))

        return df.groupby("symbol", group_keys=False).apply(_ttm_roe)


@register_factor(
    name="NET_MARGIN_TTM",
    category="fundamental",
    requires=["net_profit", "revenue"],
    params={},
)
class NetMarginTtmFactor(FactorBase):
    """Trailing 12-month net margin.

    If ``net_margin`` column is available, returns it directly.
    Otherwise computes ``net_profit_TTM / revenue_TTM``.
    """

    def compute(self, df: pd.DataFrame) -> pd.Series:
        if "net_margin" in df.columns:
            return df["net_margin"]

        def _ttm_margin(group: pd.DataFrame) -> pd.Series:
            np_ttm = group["net_profit"].rolling(4, min_periods=4).sum()
            rev_ttm = group["revenue"].rolling(4, min_periods=4).sum()
            return np_ttm / rev_ttm.replace(0, float("nan"))

        return df.groupby("symbol", group_keys=False).apply(_ttm_margin)
