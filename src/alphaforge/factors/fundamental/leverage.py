"""Leverage factors: debt-to-equity."""

from __future__ import annotations

import pandas as pd

from alphaforge.factors.base import FactorBase, register_factor


@register_factor(
    name="DEBT_TO_EQUITY",
    category="fundamental",
    requires=["total_liabilities", "equity"],
    params={},
)
class DebtToEquityFactor(FactorBase):
    """Debt-to-Equity ratio.

    ``total_liabilities / equity``.  Higher = more leveraged.
    """

    def compute(self, df: pd.DataFrame) -> pd.Series:
        return df["total_liabilities"] / df["equity"].replace(0, float("nan"))
