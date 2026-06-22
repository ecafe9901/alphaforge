"""Size factor — log market capitalization."""

from __future__ import annotations

import numpy as np
import pandas as pd

from alphaforge.factors.base import FactorBase, register_factor


@register_factor(
    name="SIZE", category="alternative", requires=["market_cap"], params={}
)
class SizeFactor(FactorBase):
    """Log market capitalization.

    ``log(market_cap)`` — larger = bigger stocks.
    """

    def compute(self, df: pd.DataFrame) -> pd.Series:
        return np.log(df["market_cap"].clip(lower=1))
