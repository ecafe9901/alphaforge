"""Factor base classes and registry for AlphaForge."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, ClassVar

import pandas as pd

from alphaforge.utils.logger import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Factor registry
# ---------------------------------------------------------------------------

class FactorRegistry:
    """Global registry of all factor implementations.

    Factors are auto-registered via the @register_factor decorator.
    """

    _registry: dict[str, type[FactorBase]] = {}

    @classmethod
    def register(cls, name: str, factor_cls: type[FactorBase]) -> None:
        cls._registry[name] = factor_cls

    @classmethod
    def get(cls, name: str) -> type[FactorBase] | None:
        return cls._registry.get(name)

    @classmethod
    def list_factors(cls, category: str | None = None) -> list[dict[str, Any]]:
        """List registered factors, optionally filtered by category."""
        results = []
        for name, fcls in cls._registry.items():
            if category is None or fcls.category == category:
                results.append({
                    "name": name,
                    "category": fcls.category,
                    "requires": list(fcls.requires),
                })
        return results

    @classmethod
    def compute_all(
        cls,
        data: pd.DataFrame,
        factor_names: list[str] | None = None,
    ) -> pd.DataFrame:
        """Compute multiple factors and return a wide DataFrame.

        Factors whose required columns are missing are silently skipped.
        Factor computation errors are logged and the factor is skipped.
        """
        names = factor_names or list(cls._registry.keys())
        results: dict[str, pd.Series] = {}
        for name in names:
            fcls = cls.get(name)
            if fcls is None:
                continue
            missing = fcls.requires - set(data.columns)
            if missing:
                continue  # silently skip factors with missing data
            try:
                factor = fcls()
                s = factor.compute(data)
                if isinstance(s, pd.Series):
                    results[name] = s
                else:
                    results[name] = pd.Series(s, index=data.index)
            except Exception:  # noqa: BLE001
                logger.warning("factor compute failed", factor=name, exc_info=True)
                continue
        return pd.DataFrame(results)


def register_factor(
    name: str,
    category: str = "technical",
    requires: list[str] | None = None,
    params: dict[str, Any] | None = None,
):
    """Decorator to register a factor class.

    Args:
        name: Unique factor name (e.g., 'SMA_20').
        category: Factor category ('technical', 'fundamental', 'alternative').
        requires: Required data columns.
        params: Default parameter values.
    """
    def decorator(cls: type[FactorBase]) -> type[FactorBase]:
        cls.name = name
        cls.category = category
        cls.requires = set(requires or [])
        cls.params = params or {}
        FactorRegistry.register(name, cls)
        return cls
    return decorator


# ---------------------------------------------------------------------------
# Base classes
# ---------------------------------------------------------------------------

class FactorBase(ABC):
    """Abstract base class for all factors.

    Subclasses implement ``compute()`` and are registered via
    the ``@register_factor`` decorator.
    """

    name: ClassVar[str] = ""
    category: ClassVar[str] = "technical"
    requires: ClassVar[set] = set()
    params: ClassVar[dict[str, Any]] = {}

    @abstractmethod
    def compute(self, df: pd.DataFrame) -> pd.Series:
        """Compute factor values.

        Args:
            df: Multi-index (date, symbol) DataFrame with required columns.

        Returns:
            Series indexed by (date, symbol) with factor values.
        """


@dataclass
class FactorConfig:
    """Configuration for a single factor in a strategy."""

    name: str
    params: dict[str, Any] = field(default_factory=dict)
    weight: float = 1.0
    neutralize: bool = True
    standardize: bool = True
