"""API route registration."""

from alphaforge.api.routers import backtests, data, factors, strategies

__all__ = [
    "backtests",
    "data",
    "factors",
    "strategies",
]
