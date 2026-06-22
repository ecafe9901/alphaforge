"""IPO age factor — days since listing."""

from __future__ import annotations

import numpy as np
import pandas as pd

from alphaforge.factors.base import FactorBase, register_factor


@register_factor(
    name="IPO_AGE",
    category="alternative",
    requires=["list_date"],
    params={},
)
class IpoAgeFactor(FactorBase):
    """Days since IPO listing.

    ``log(1 + days_since_listing)``.  Newly listed stocks have low values,
    mature stocks have high values.  The log transform normalises the
    heavily right-skewed distribution.
    """

    def compute(self, df: pd.DataFrame) -> pd.Series:
        if "list_date" not in df.columns:
            return pd.Series(index=df.index, dtype=float)

        def _age(group: pd.DataFrame) -> pd.Series:
            list_date = group["list_date"].iloc[0]
            if pd.isna(list_date):
                return pd.Series(np.nan, index=group.index)
            days = (group.index.get_level_values("date") - list_date).days
            days_np = np.asarray(days, dtype=float)
            days_np = np.clip(days_np, 0.0, None)
            return pd.Series(np.log1p(days_np), index=group.index)

        return df.groupby("symbol", group_keys=False).apply(_age)
