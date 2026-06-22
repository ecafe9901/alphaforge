"""Volatility factors: Bollinger Bands, ATR."""

from __future__ import annotations

import numpy as np
import pandas as pd

from alphaforge.factors.base import FactorBase, register_factor


@register_factor(
    name="BB_%B",
    category="technical",
    requires=["close"],
    params={"window": 20, "num_std": 2},
)
class BollingerBandsFactor(FactorBase):
    """Bollinger Bands %B and bandwidth.

    Returns %B — normalized position within the bands.
    ``(close - lower) / (upper - lower)``.
    %B < 0 = below lower band (oversold), > 1 = above upper band (overbought).
    """

    def compute(self, df: pd.DataFrame) -> pd.Series:
        window = self.params.get("window", 20)
        num_std = self.params.get("num_std", 2)

        sma = df.groupby("symbol")["close"].transform(
            lambda x: x.rolling(window, min_periods=window).mean()
        )
        std = df.groupby("symbol")["close"].transform(
            lambda x: x.rolling(window, min_periods=window).std()
        )

        lower = sma - num_std * std
        upper = sma + num_std * std
        bb = (df["close"] - lower) / (upper - lower).replace(0, np.nan)
        return bb


@register_factor(
    name="BB_width",
    category="technical",
    requires=["close"],
    params={"window": 20, "num_std": 2},
)
class BollingerBandsWidthFactor(FactorBase):
    """Bollinger bandwidth — ``(upper - lower) / SMA``.

    Low bandwidth = squeeze (potential breakout), high = expansion.
    """

    def compute(self, df: pd.DataFrame) -> pd.Series:
        window = self.params.get("window", 20)
        num_std = self.params.get("num_std", 2)

        sma = df.groupby("symbol")["close"].transform(
            lambda x: x.rolling(window, min_periods=window).mean()
        )
        std = df.groupby("symbol")["close"].transform(
            lambda x: x.rolling(window, min_periods=window).std()
        )

        bandwidth = 2 * num_std * std / sma.replace(0, np.nan)
        return bandwidth


@register_factor(
    name="ATR_14",
    category="technical",
    requires=["high", "low", "close"],
    params={"window": 14},
)
class AtrFactor(FactorBase):
    """Average True Range — volatility measure.

    ATR = SMA of True Range over window.
    True Range = max(high - low, |high - prev_close|, |low - prev_close|).
    """

    def compute(self, df: pd.DataFrame) -> pd.Series:
        window = self.params.get("window", 14)

        def _atr(group: pd.DataFrame) -> pd.Series:
            high = group["high"].values
            low = group["low"].values
            close = group["close"].values

            prev_close = np.roll(close, 1)
            prev_close[0] = close[0]

            tr = np.maximum(
                high - low,
                np.maximum(np.abs(high - prev_close), np.abs(low - prev_close)),
            )
            # SMA of TR
            atr = pd.Series(tr).rolling(window, min_periods=window).mean()
            atr.index = group.index
            return atr / close  # normalize by price

        return df.groupby("symbol", group_keys=False).apply(_atr)
