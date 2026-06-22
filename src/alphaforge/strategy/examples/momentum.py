"""Example momentum strategy for AlphaForge."""

from typing import Any

import pandas as pd

from alphaforge.strategy.base import Universe
from alphaforge.strategy.signal import SignalStrategy


class MomentumStrategy(SignalStrategy):
    """Simple momentum strategy.

    Ranks stocks by N-month momentum and holds the top K.
    """

    def __init__(self, momentum_window: int = 126, **kwargs: Any) -> None:
        kwargs.setdefault("universe", Universe(index="000300.SH"))
        kwargs.setdefault("rebalance_freq", "monthly")
        kwargs.setdefault("max_positions", 20)
        kwargs.setdefault("weight_scheme", "equal")
        super().__init__(**kwargs)
        self.momentum_window = momentum_window

    def generate_signals(
        self,
        data: pd.DataFrame,
        context: dict[str, Any] | None = None,
    ) -> pd.Series:
        """Compute momentum as N-day cumulative return."""
        if "close" not in data.columns:
            return pd.Series(dtype=float)

        momentum = (
            data.groupby("symbol")["close"]
            .transform(lambda x: x.pct_change(self.momentum_window))
        )
        return momentum
