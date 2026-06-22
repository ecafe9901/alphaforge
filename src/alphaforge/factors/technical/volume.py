"""Volume-based factors: OBV, Volume Ratio, MFI."""

from __future__ import annotations

import numpy as np
import pandas as pd

from alphaforge.factors.base import FactorBase, register_factor


@register_factor(
    name="OBV", category="technical", requires=["close", "volume"], params={}
)
class ObvFactor(FactorBase):
    """On-Balance Volume — cumulative volume adjusted by price direction.

    Returns z-score normalized OBV for cross-sectional comparability.
    """

    def compute(self, df: pd.DataFrame) -> pd.Series:
        def _obv(close: pd.Series, volume: pd.Series) -> pd.Series:
            price_direction = np.sign(close.diff())
            obv = (price_direction * volume).cumsum()
            # Normalize
            obv = (obv - obv.rolling(252, min_periods=60).mean())
            obv = obv / obv.rolling(252, min_periods=60).std().replace(0, np.nan)
            return obv

        return df.groupby("symbol", group_keys=False).apply(
            lambda g: _obv(g["close"], g["volume"])
        )


@register_factor(
    name="VOL_RATIO",
    category="technical",
    requires=["volume"],
    params={"window": 5},
)
class VolumeRatioFactor(FactorBase):
    """Volume ratio — current volume divided by moving average volume.

    > 1 = higher than average volume, < 1 = lower than average.
    """

    def compute(self, df: pd.DataFrame) -> pd.Series:
        window = self.params.get("window", 5)
        avg_vol = df.groupby("symbol")["volume"].transform(
            lambda x: x.rolling(window, min_periods=window).mean()
        )
        return df["volume"] / avg_vol.replace(0, np.nan)


@register_factor(
    name="MFI_14",
    category="technical",
    requires=["high", "low", "close", "volume"],
    params={"window": 14},
)
class MfiFactor(FactorBase):
    """Money Flow Index — volume-weighted RSI analogue.

    MFI = 100 - 100 / (1 + positive_mf / negative_mf).
    > 80 = overbought, < 20 = oversold.
    """

    def compute(self, df: pd.DataFrame) -> pd.Series:
        window = self.params.get("window", 14)

        def _mfi(group: pd.DataFrame) -> pd.Series:
            typical_price = (group["high"] + group["low"] + group["close"]) / 3
            money_flow = typical_price * group["volume"]

            price_change = typical_price.diff()
            positive_flow = money_flow.where(price_change > 0, 0.0)
            negative_flow = money_flow.where(price_change < 0, 0.0)

            pos_sum = positive_flow.rolling(window, min_periods=window).sum()
            neg_sum = negative_flow.rolling(window, min_periods=window).sum()

            mfr = pos_sum / neg_sum.replace(0, np.nan)
            mfi = 100 - 100 / (1 + mfr)
            return mfi

        return df.groupby("symbol", group_keys=False).apply(_mfi)
