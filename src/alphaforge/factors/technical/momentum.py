"""Momentum factors: RSR (return), RSI, Williams %R."""

from __future__ import annotations

import numpy as np
import pandas as pd

from alphaforge.factors.base import FactorBase, register_factor


@register_factor(
    name="RSR_6M", category="technical", requires=["close"], params={"months": 6}
)
class RsrFactor(FactorBase):
    """N-month cumulative return (Rate of Return / Momentum).

    ``close[t] / close[t-N] - 1`` where N = months * 21 trading days.
    """

    def compute(self, df: pd.DataFrame) -> pd.Series:
        months = self.params.get("months", 6)
        window = months * 21
        return df.groupby("symbol")["close"].transform(
            lambda x: x.pct_change(window)
        )


@register_factor(
    name="RSI_14", category="technical", requires=["close"], params={"window": 14}
)
class RsiFactor(FactorBase):
    """Relative Strength Index with Wilder smoothing.

    RSI = 100 - 100 / (1 + RS) where RS = average gain / average loss.
    RSI ∈ [0, 100].  >70 = overbought, <30 = oversold.
    """

    def compute(self, df: pd.DataFrame) -> pd.Series:
        window = self.params.get("window", 14)

        def _rsi(close: pd.Series) -> pd.Series:
            delta = close.diff()
            gain = delta.clip(lower=0)
            loss = (-delta).clip(lower=0)

            avg_gain = gain.ewm(alpha=1.0 / window, min_periods=window).mean()
            avg_loss = loss.ewm(alpha=1.0 / window, min_periods=window).mean()

            rs = avg_gain / avg_loss.replace(0, np.nan)
            rsi = 100 - 100 / (1 + rs)
            return rsi

        return df.groupby("symbol")["close"].transform(_rsi)


@register_factor(
    name="WR_14", category="technical", requires=["high", "low", "close"], params={"window": 14}
)
class WrFactor(FactorBase):
    """Williams %R.

    ``(highest_high - close) / (highest_high - lowest_low) * -100``
    Ranges from -100 to 0.  < -80 = oversold, > -20 = overbought.
    """

    def compute(self, df: pd.DataFrame) -> pd.Series:
        window = self.params.get("window", 14)

        highest_high = df.groupby("symbol")["high"].transform(
            lambda x: x.rolling(window, min_periods=window).max()
        )
        lowest_low = df.groupby("symbol")["low"].transform(
            lambda x: x.rolling(window, min_periods=window).min()
        )

        denominator = highest_high - lowest_low
        return -100 * (highest_high - df["close"]) / denominator.replace(0, np.nan)
