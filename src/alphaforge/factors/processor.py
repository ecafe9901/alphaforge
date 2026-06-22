"""Factor processing pipeline — winsorize, neutralize, standardize.

Processors are chainable via the ``>>`` operator::

    pipeline = Winsorize(method="mad", threshold=5) >> Neutralize(by="industry") >> Standardize()
    result = pipeline.process(df, factor_col="RSI_14")
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Literal

import numpy as np
import pandas as pd
from scipy import stats


class FactorProcessor(ABC):
    """Base class for factor processing steps."""

    @abstractmethod
    def process(self, df: pd.DataFrame, factor_col: str) -> pd.Series:
        """Apply processing and return the transformed factor Series."""

    def __rshift__(self, other: FactorProcessor) -> ProcessorChain:
        """Chain processors with ``>>``."""
        if isinstance(self, ProcessorChain):
            return ProcessorChain(*self._steps, other)
        return ProcessorChain(self, other)


class ProcessorChain(FactorProcessor):
    """Composite processor that runs steps in sequence."""

    def __init__(self, *steps: FactorProcessor) -> None:
        self._steps = list(steps)

    def process(self, df: pd.DataFrame, factor_col: str) -> pd.Series:
        result = df[factor_col].copy()
        for step in self._steps:
            temp_df = df.copy()
            temp_df[factor_col] = result
            result = step.process(temp_df, factor_col)
        return result


# ---------------------------------------------------------------------------
# Concrete processors
# ---------------------------------------------------------------------------


class Winsorize(FactorProcessor):
    """Clip extreme values.

    Parameters
    ----------
    method : ``"mad"`` or ``"percentile"``
        MAD: clip to ``median +/- threshold * MAD``.
        Percentile: clip at specified quantiles.
    threshold : float
        Number of MADs (default 5) for MAD method.
    min_pct : float
        Lower quantile for percentile method (default 0.01).
    max_pct : float
        Upper quantile for percentile method (default 0.99).
    """

    def __init__(
        self,
        method: Literal["mad", "percentile"] = "mad",
        threshold: float = 5.0,
        min_pct: float = 0.01,
        max_pct: float = 0.99,
    ) -> None:
        self._method = method
        self._threshold = threshold
        self._min_pct = min_pct
        self._max_pct = max_pct

    def process(self, df: pd.DataFrame, factor_col: str) -> pd.Series:
        values = df[factor_col]
        if self._method == "mad":
            median = values.median()
            mad = (values - median).abs().median() * 1.4826  # normal-consistent
            if mad == 0:
                return values
            lower = median - self._threshold * mad
            upper = median + self._threshold * mad
        else:
            lower = values.quantile(self._min_pct)
            upper = values.quantile(self._max_pct)
        return values.clip(lower, upper)


class Neutralize(FactorProcessor):
    """Remove correlation with known variables via regression residual.

    Parameters
    ----------
    by : str or list of str
        Variable(s) to neutralize against.  Supported:
        - ``"industry"``: use dummy encoding of the ``industry_shenwan`` column
        - ``"market_cap"``: use ``log(market_cap)``
        - Column names present in the DataFrame are used directly.
    """

    def __init__(self, by: str | list[str]) -> None:
        self._by = [by] if isinstance(by, str) else by

    def process(self, df: pd.DataFrame, factor_col: str) -> pd.Series:
        values = df[factor_col].copy()
        design_vars: list[pd.Series] = []

        for var in self._by:
            if var == "industry" and "industry_shenwan" in df.columns:
                dummies = pd.get_dummies(df["industry_shenwan"], prefix="ind")
                design_vars.append(dummies)
            elif var == "market_cap" and "market_cap" in df.columns:
                mcap = np.log(df["market_cap"].clip(lower=1))
                mcap = (mcap - mcap.mean()) / mcap.std()
                design_vars.append(mcap.to_frame("log_mcap"))
            elif var in df.columns:
                design_vars.append(df[[var]])

        if not design_vars:
            return values  # nothing to neutralize against

        X = pd.concat(design_vars, axis=1).fillna(0)  # noqa: N806
        X = X.astype(float)  # noqa: N806

        # Cross-sectional regression per time period via groupby
        result = values.copy()
        for date_idx in df.index.get_level_values("date").unique():
            mask = df.index.get_level_values("date") == date_idx
            idx = values.loc[mask].index  # preserve pandas Index for assignment
            X_t = X.loc[mask].values  # noqa: N806
            y_t = values.loc[mask].values
            # Drop NaN in y so a single stock with missing data does not
            # corrupt the entire cross-section
            finite_mask = np.isfinite(y_t)
            X_t = X_t[finite_mask]  # noqa: N806
            y_t = y_t[finite_mask]
            if len(y_t) < X_t.shape[1] + 2:
                continue
            try:
                X_t_with_const = np.column_stack([np.ones(len(X_t)), X_t])  # noqa: N806
                beta = np.linalg.lstsq(X_t_with_const, y_t, rcond=None)[0]
                residual = y_t - X_t_with_const @ beta
                # Only assign residuals back to finite positions
                result.loc[idx] = np.nan
                result.loc[idx[finite_mask]] = residual
            except np.linalg.LinAlgError:
                continue

        return result


class Standardize(FactorProcessor):
    """Normalize factor to z-scores or ranks.

    Parameters
    ----------
    method : ``"zscore"`` or ``"rank"``
        Z-score: ``(x - mean) / std``.
        Rank: convert to percentile ranks, then map to normal distribution.
    """

    def __init__(self, method: Literal["zscore", "rank"] = "zscore") -> None:
        self._method = method

    def process(self, df: pd.DataFrame, factor_col: str) -> pd.Series:
        values = df[factor_col]

        if self._method == "rank":
            ranks = values.rank(pct=True)
            return pd.Series(
                stats.norm.ppf(ranks.clip(1e-6, 1 - 1e-6)),
                index=values.index,
            )

        # Z-score per time period
        result = values.copy()
        for date_idx in df.index.get_level_values("date").unique():
            mask = df.index.get_level_values("date") == date_idx
            slice_ = values.loc[mask]
            std = slice_.std()
            result.loc[mask] = (slice_ - slice_.mean()) / max(std, 1e-10)
        return result


class DropInsufficientData(FactorProcessor):
    """Drop symbols or dates with too few observations."""

    def __init__(self, min_obs: int = 30) -> None:
        self._min_obs = min_obs

    def process(self, df: pd.DataFrame, factor_col: str) -> pd.Series:
        values = df[factor_col].copy()
        obs_per_symbol = values.groupby(level="symbol").count()
        valid_symbols = obs_per_symbol[obs_per_symbol >= self._min_obs].index
        return values[values.index.get_level_values("symbol").isin(valid_symbols)]


# ---------------------------------------------------------------------------
# Pipeline factory
# ---------------------------------------------------------------------------


def build_pipeline(steps: list[dict[str, Any]]) -> FactorProcessor:
    """Build a processing pipeline from configuration dicts.

    Parameters
    ----------
    steps : list of dict
        Each dict has a ``"type"`` key and processor-specific kwargs.
        Example::

            [
                {"type": "winsorize", "method": "mad", "threshold": 5},
                {"type": "neutralize", "by": "industry"},
                {"type": "standardize", "method": "zscore"},
            ]
    """
    TYPE_MAP: dict[str, type[FactorProcessor]] = {  # noqa: N806
        "winsorize": Winsorize,
        "neutralize": Neutralize,
        "standardize": Standardize,
        "drop_insufficient": DropInsufficientData,
    }
    chain = ProcessorChain()
    for step_cfg in steps:
        cfg = dict(step_cfg)
        cls = TYPE_MAP.get(cfg.pop("type"))
        if cls is None:
            msg = f"Unknown processor type: {step_cfg.get('type')}"
            raise ValueError(msg)
        chain._steps.append(cls(**cfg))
    return chain
