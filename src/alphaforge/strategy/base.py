"""Strategy abstract base class."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

import pandas as pd


@dataclass
class Universe:
    """Stock universe definition.

    Defines the pool of stocks a strategy trades.
    """

    index: str = ""  # e.g. "000300.SH" for CSI 300
    symbols: list[str] | None = None  # explicit list if not index-based
    exclude_ST: bool = True
    exclude_paused: bool = True
    min_listing_days: int = 365
    max_price: float = 0.0  # 0 = no limit
    min_price: float = 0.0


class Strategy(ABC):
    """Abstract base class for all strategies.

    Subclasses define:
      - universe: the stock pool
      - factors: list of FactorConfig
      - rebalance_freq: how often to rebalance
      - generate_signals: produce trading signals
    """

    universe: Universe = field(default_factory=Universe)
    factors: list[dict[str, Any]] = field(default_factory=list)
    rebalance_freq: str = "monthly"
    max_positions: int = 20
    weight_scheme: str = "equal"

    def __init__(self, **kwargs: Any) -> None:
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)

    @abstractmethod
    def generate_signals(
        self,
        data: pd.DataFrame,
        context: dict[str, Any] | None = None,
    ) -> pd.Series:
        """Generate trading signals.

        Args:
            data: DataFrame with factor values indexed by (date, symbol).
            context: Optional shared state dict.

        Returns:
            Series of signal scores indexed by symbol.
        """

    def before_rebalance(self, context: dict[str, Any]) -> None:
        """Hook called before each rebalance event."""
