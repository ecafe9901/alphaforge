"""Signal-based strategy implementation."""

from __future__ import annotations

from typing import Any

import pandas as pd

from alphaforge.strategy.base import Strategy


class SignalStrategy(Strategy):
    """A strategy that generates trading signals from factor values.

    Signals are computed as weighted combinations of factor values
    after optional neutralization and standardization.
    """

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)

    def generate_signals(
        self,
        data: pd.DataFrame,
        context: dict[str, Any] | None = None,
    ) -> pd.Series:
        """Generate combined signals from multiple factors.

        Default implementation: equal-weighted combination of all factor columns.
        Subclasses override this for custom logic.
        """
        factor_cols = [c for c in data.columns if c != "symbol"]
        if not factor_cols:
            return pd.Series(dtype=float)

        signals = data[factor_cols].mean(axis=1)
        return signals
