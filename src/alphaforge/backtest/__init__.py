"""Backtesting engine — vectorized and event-driven modes with A-share constraints."""

from alphaforge.backtest.engine import BacktestEngine
from alphaforge.backtest.results import BacktestResult
from alphaforge.backtest.vectorized import VectorizedBacktest

__all__ = [
    "BacktestEngine",
    "BacktestResult",
    "VectorizedBacktest",
]
