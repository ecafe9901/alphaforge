"""Turnover factor — average turnover rate."""

from __future__ import annotations

import pandas as pd

from alphaforge.factors.base import FactorBase, FactorRegistry, register_factor


class _TurnoverBase(FactorBase):
    """Base for turnover factors."""

    requires = {"turnover_rate"}

    def compute(self, df: pd.DataFrame) -> pd.Series:
        window = self.params.get("window", 21)
        return df.groupby("symbol")["turnover_rate"].transform(
            lambda x: x.rolling(window, min_periods=window).mean()
        )


@register_factor(
    name="TURNOVER_1M",
    category="alternative",
    requires=["turnover_rate"],
    params={"window": 21},
)
class Turnover1MFactor(_TurnoverBase):
    """Average turnover rate over 1 month (~21 trading days)."""


# Manually register TURNOVER_3M with different params
# Use FactorRegistry directly (already imported at top of file)


class _Turnover3M(_TurnoverBase):
    name = "TURNOVER_3M"
    category = "alternative"
    params = {"window": 63}


FactorRegistry.register("TURNOVER_3M", _Turnover3M)
