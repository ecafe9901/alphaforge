"""Factor loader with transparent Feather caching."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pandas as pd

from alphaforge.factors.base import FactorRegistry
from alphaforge.utils.logger import get_logger

logger = get_logger(__name__)


class FactorLoader:
    """Load factor values with auto-caching.

    Cache key = MD5(factor_name + sorted_universe + start + end).
    Storage format: Feather (fast single-Series read/write).

    Usage::

        loader = FactorLoader("data/cache/factors")
        rsi = loader.load("RSI_14", universe=["600519.SH"],
                          date_range=("2025-01-01", "2025-06-01"), data=df)
    """

    def __init__(self, cache_dir: str = "data/cache/factors") -> None:
        self._cache_dir = Path(cache_dir)
        self._cache_dir.mkdir(parents=True, exist_ok=True)

    def load(
        self,
        factor_name: str,
        universe: list[str],
        date_range: tuple[str, str],
        data: pd.DataFrame | None = None,
        force_recompute: bool = False,
    ) -> pd.Series:
        """Load factor values, from cache if available.

        Parameters
        ----------
        factor_name : str
            Registered factor name (e.g. ``"RSI_14"``).
        universe : list of str
            Stock symbols defining the universe.
        date_range : tuple of str
            ``(start, end)`` in ``YYYY-MM-DD`` format.
        data : pd.DataFrame, optional
            Input data for computing the factor.  Required on cache miss.
        force_recompute : bool
            If ``True``, ignore cache and recompute.

        Returns
        -------
        pd.Series
            Factor values indexed by ``(date, symbol)``.
        """
        cache_key = self._make_key(factor_name, universe, date_range)
        cache_path = self._cache_dir / f"{factor_name}_{cache_key}.feather"

        if not force_recompute and cache_path.exists():
            logger.debug("cache hit", factor=factor_name, key=cache_key)
            raw = pd.read_feather(cache_path)
            raw = raw.set_index(["date", "symbol"])
            if raw.shape[1] == 1:
                return raw.squeeze()
            return raw.iloc[:, 0]

        if data is None:
            msg = f"data required for cache miss on factor '{factor_name}'"
            raise ValueError(msg)

        factor_cls = FactorRegistry.get(factor_name)
        if factor_cls is None:
            msg = f"Factor '{factor_name}' not registered"
            raise KeyError(msg)

        logger.info("computing factor", factor=factor_name, universe=len(universe))
        factor_instance = factor_cls()
        result = factor_instance.compute(data)

        self._save(cache_path, result)
        logger.debug("cached factor", factor=factor_name, key=cache_key)
        return result

    def invalidate(self, factor_name: str | None = None) -> None:
        """Clear cache for a factor, or the entire cache."""
        if factor_name:
            for p in self._cache_dir.glob(f"{factor_name}_*.feather"):
                p.unlink()
            logger.info("invalidated cache", factor=factor_name)
        else:
            for p in self._cache_dir.glob("*.feather"):
                p.unlink()
            logger.info("invalidated entire factor cache")

    @staticmethod
    def _make_key(
        factor_name: str, universe: list[str], date_range: tuple[str, str]
    ) -> str:
        sorted_universe = sorted(universe)
        raw = f"{factor_name}|{','.join(sorted_universe)}|{date_range[0]}|{date_range[1]}"
        return hashlib.md5(raw.encode()).hexdigest()[:16]

    @staticmethod
    def _save(path: Path, series: pd.Series) -> None:
        df = series.reset_index()
        df.to_feather(path)
