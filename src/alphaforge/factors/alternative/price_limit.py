"""Price limit count factor — consecutive limit-up/down days."""

from __future__ import annotations

import numpy as np
import pandas as pd

from alphaforge.factors.base import FactorBase, register_factor


@register_factor(
    name="LIMIT_COUNT",
    category="alternative",
    requires=["limit_status"],
    params={},
)
class PriceLimitCountFactor(FactorBase):
    """Consecutive limit-up or limit-down days.

    Positive = consecutive limit-up (涨停) days.
    Negative = consecutive limit-down (跌停) days.
    Resets to 0 when ``limit_status == 0`` (normal trading).
    """

    def compute(self, df: pd.DataFrame) -> pd.Series:
        def _count(group: pd.Series) -> pd.Series:
            flags = group.values
            counts = np.zeros_like(flags)
            current = 0
            for i in range(len(flags)):
                if flags[i] == 1:
                    current = current + 1 if current >= 0 else 1
                elif flags[i] == -1:
                    current = current - 1 if current <= 0 else -1
                else:
                    current = 0
                counts[i] = current
            return pd.Series(counts, index=group.index)

        return df.groupby("symbol")["limit_status"].transform(_count)
