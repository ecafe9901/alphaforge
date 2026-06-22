"""Price pattern factors: RSRS (阻力支撑相对强度).

RSRS is a popular factor in A-share quantitative research. It measures
the strength of support/resistance by regressing high prices on low prices
over a rolling window.  A high RSRS means the stock's high responds
strongly to its low — indicating strong support.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from alphaforge.factors.base import FactorBase, register_factor


@register_factor(
    name="RSRS_18",
    category="technical",
    requires=["high", "low"],
    params={"window": 18},
)
class RsrsFactor(FactorBase):
    """Resistance Support Relative Strength.

    For each day t, run OLS over [t-window+1, t]:
        high[i] = alpha + beta * low[i]

    Returns ``beta / std_err(beta)`` — the t-statistic of the slope.
    A rolling OLS is computed per stock using vectorised numpy.
    """

    def compute(self, df: pd.DataFrame) -> pd.Series:
        window = self.params.get("window", 18)

        def _rsrs(high: np.ndarray, low: np.ndarray) -> np.ndarray:
            n = len(high)
            result = np.full(n, np.nan)
            for i in range(window - 1, n):
                x = low[i - window + 1 : i + 1]
                y = high[i - window + 1 : i + 1]
                # OLS: y = alpha + beta * x
                x_mean = x.mean()
                y_mean = y.mean()
                cov = ((x - x_mean) * (y - y_mean)).sum()
                var = ((x - x_mean) ** 2).sum()
                if var == 0:
                    continue
                beta = cov / var
                # Standard error of beta
                residuals = y - (y_mean + beta * (x - x_mean))
                se = np.sqrt(residuals.var(ddof=2) / var) if len(residuals) > 2 else 0.0
                result[i] = beta / se if se > 0 else np.nan
            return result

        return df.groupby("symbol", group_keys=False).apply(
            lambda g: pd.Series(
                _rsrs(g["high"].values, g["low"].values), index=g.index
            )
        )
