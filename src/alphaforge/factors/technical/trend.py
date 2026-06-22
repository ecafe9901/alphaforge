"""Trend factors: SMA, EMA, MACD, ADX."""

from __future__ import annotations

import numpy as np
import pandas as pd

from alphaforge.factors.base import FactorBase, register_factor


@register_factor(name="SMA_20", category="technical", requires=["close"], params={"window": 20})
class SmaFactor(FactorBase):
    """Simple Moving Average ratio.

    Returns ``SMA(window) / close`` — a ratio > 1 means the stock is
    trading below its moving average, and vice versa.
    """

    def compute(self, df: pd.DataFrame) -> pd.Series:
        window = self.params.get("window", 20)
        sma = df.groupby("symbol")["close"].transform(
            lambda x: x.rolling(window, min_periods=window).mean()
        )
        return sma / df["close"]


@register_factor(name="EMA_20", category="technical", requires=["close"], params={"span": 20})
class EmaFactor(FactorBase):
    """Exponential Moving Average ratio.

    Returns ``EMA(span) / close``.
    """

    def compute(self, df: pd.DataFrame) -> pd.Series:
        span = self.params.get("span", 20)
        ema = df.groupby("symbol")["close"].transform(
            lambda x: x.ewm(span=span, min_periods=span).mean()
        )
        return ema / df["close"]


@register_factor(name="MACD", category="technical", requires=["close"], params={})
class MacdFactor(FactorBase):
    """MACD histogram.

    MACD Line = EMA_12 - EMA_26.
    Signal Line = EMA_9 of MACD Line.
    Returns histogram = MACD - Signal (normalized by close).
    """

    def compute(self, df: pd.DataFrame) -> pd.Series:
        def _macd(close: pd.Series) -> pd.Series:
            ema12 = close.ewm(span=12, min_periods=12).mean()
            ema26 = close.ewm(span=26, min_periods=26).mean()
            macd_line = ema12 - ema26
            signal = macd_line.ewm(span=9, min_periods=9).mean()
            return (macd_line - signal) / close

        return df.groupby("symbol")["close"].transform(_macd)


@register_factor(
    name="ADX_14", category="technical", requires=["high", "low", "close"], params={"window": 14}
)
class AdxFactor(FactorBase):
    """Average Directional Index — trend strength.

    ADX values: 0-25 = weak trend, 25-50 = strong trend, 50+ = very strong.
    """

    def compute(self, df: pd.DataFrame) -> pd.Series:
        window = self.params.get("window", 14)

        def _adx(group: pd.DataFrame) -> pd.Series:
            high = group["high"].values
            low = group["low"].values
            close = group["close"].values

            # True Range
            prev_close = np.roll(close, 1)
            prev_close[0] = close[0]
            tr = np.maximum(high - low,
                np.maximum(np.abs(high - prev_close), np.abs(low - prev_close)))

            # Directional movement
            up_move = high - np.roll(high, 1)
            down_move = np.roll(low, 1) - low
            up_move[0] = 0
            down_move[0] = 0

            plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
            minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)

            # Smoothed over window (Wilder smoothing)
            def _smooth(arr: np.ndarray, n: int) -> np.ndarray:
                # Replace NaN with 0 so a single missing value does not
                # cascade through the entire recursive Wilder smoother
                arr_clean = np.nan_to_num(arr, nan=0.0)
                smoothed = np.full_like(arr_clean, np.nan)
                first_valid = n
                if first_valid >= len(arr_clean):
                    return smoothed
                smoothed[first_valid] = np.nansum(arr_clean[: first_valid + 1])
                for i in range(first_valid + 1, len(arr_clean)):
                    smoothed[i] = smoothed[i - 1] - smoothed[i - 1] / n + arr_clean[i]
                return smoothed

            tr_smooth = _smooth(tr, window)
            plus_di = 100 * _smooth(plus_dm, window) / np.where(tr_smooth > 0, tr_smooth, 1.0)
            minus_di = 100 * _smooth(minus_dm, window) / np.where(tr_smooth > 0, tr_smooth, 1.0)

            dx = 100 * np.abs(plus_di - minus_di) / np.where(plus_di + minus_di > 0,
                plus_di + minus_di, 1.0)
            adx = _smooth(dx, window)
            return pd.Series(adx, index=group.index)

        return df.groupby("symbol", group_keys=False).apply(_adx)
