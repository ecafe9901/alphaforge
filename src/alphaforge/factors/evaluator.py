"""Factor evaluation metrics — IC, ICIR, decile analysis, Fama-MacBeth, correlation, turnover."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from scipy import stats


def compute_forward_returns(
    close: pd.Series, periods: list[int] | None = None
) -> pd.DataFrame:
    """Compute forward returns for given holding periods.

    Parameters
    ----------
    close : pd.Series
        Close prices with (date, symbol) MultiIndex.
    periods : list of int, optional
        Holding periods in trading days.  Default ``[1, 5, 20]``.

    Returns
    -------
    pd.DataFrame
        Columns ``ret_1d``, ``ret_5d``, ``ret_20d`` etc.
    """
    if periods is None:
        periods = [1, 5, 20]
    result: dict[str, pd.Series] = {}
    for p in periods:
        result[f"ret_{p}d"] = (
            close.groupby("symbol").shift(-p) / close - 1
        )
    return pd.DataFrame(result)


def ic(factor: pd.Series, forward_return: pd.Series) -> pd.Series:
    """Information Coefficient — cross-sectional Spearman rank correlation.

    Computed per time period.

    Parameters
    ----------
    factor : pd.Series
        Factor values with (date, symbol) MultiIndex.
    forward_return : pd.Series
        Forward returns with same index.

    Returns
    -------
    pd.Series
        IC value per date.
    """
    dates = factor.index.get_level_values("date").unique()
    ic_values: dict[pd.Timestamp, float] = {}

    for d in dates:
        mask_f = factor.index.get_level_values("date") == d
        mask_r = forward_return.index.get_level_values("date") == d
        f_vals = factor.loc[mask_f].dropna()
        r_vals = forward_return.loc[mask_r].dropna()
        common = f_vals.index.intersection(r_vals.index)
        if len(common) < 10:
            continue
        ic_values[d], _ = stats.spearmanr(f_vals.loc[common], r_vals.loc[common])

    return pd.Series(ic_values, name="IC")


def rank_ic(factor: pd.Series, forward_return: pd.Series) -> pd.Series:
    """Alias for IC (Spearman rank by default)."""
    return ic(factor, forward_return)


def icir(ic_series: pd.Series) -> float:
    """IC Information Ratio — ``mean(IC) / std(IC)``.

    Higher absolute values indicate more consistent predictive power.
    """
    if len(ic_series) < 2 or ic_series.std() == 0:
        return 0.0
    return float(ic_series.mean() / ic_series.std())


def decile_analysis(
    factor: pd.Series,
    forward_return: pd.Series,
    n_bins: int = 10,
) -> dict[str, Any]:
    """Decile analysis — split into groups and compute forward returns.

    Parameters
    ----------
    factor : pd.Series
        Factor values with (date, symbol) MultiIndex.
    forward_return : pd.Series
        Forward returns with same index.
    n_bins : int
        Number of quantiles (default 10 for deciles).

    Returns
    -------
    dict
        ``decile_returns``: DataFrame indexed by date, columns = decile 1..n.
        ``long_short``: cumulative return of top - bottom decile.
        ``spread_mean``: mean period spread.
        ``spread_t_stat``: t-stat of spread.
        ``top_hold_mean``: mean return of top decile.
    """
    dates = factor.index.get_level_values("date").unique()
    decile_cols = list(range(1, n_bins + 1))
    decile_returns: dict[pd.Timestamp, list[float]] = {}

    for d in sorted(dates):
        mask_f = factor.index.get_level_values("date") == d
        mask_r = forward_return.index.get_level_values("date") == d
        f_vals = factor.loc[mask_f].dropna()
        r_vals = forward_return.loc[mask_r].dropna()
        common = f_vals.index.intersection(r_vals.index)
        if len(common) < n_bins:
            continue

        ranks = f_vals.loc[common].rank()
        bins = pd.qcut(ranks, n_bins, labels=list(range(1, n_bins + 1)))
        decile_returns[d] = [
            r_vals.loc[common][bins == b].mean() for b in decile_cols
        ]

    df = pd.DataFrame.from_dict(decile_returns, orient="index", columns=decile_cols)
    df.index.name = "date"

    if df.empty:
        return {
            "decile_returns": df,
            "long_short": pd.Series(dtype=float),
            "spread_mean": 0.0,
            "spread_t_stat": 0.0,
            "top_hold_mean": 0.0,
        }

    long_short = (df[n_bins] - df[1]).dropna()
    spread_mean = float(long_short.mean())
    spread_t = float(
        spread_mean / (long_short.std() / np.sqrt(len(long_short)))
        if len(long_short) > 1
        else 0.0
    )

    return {
        "decile_returns": df,
        "long_short": long_short,
        "spread_mean": spread_mean,
        "spread_t_stat": spread_t,
        "top_hold_mean": float(df[n_bins].mean()),
    }


def fama_macbeth(
    factor: pd.Series,
    forward_return: pd.Series,
    control_vars: pd.DataFrame | None = None,
) -> dict[str, float]:
    """Fama-MacBeth regression.

    Cross-sectional regression each period, then time-series average
    of the coefficients.

    Parameters
    ----------
    factor : pd.Series
        Factor values with (date, symbol) MultiIndex.
    forward_return : pd.Series
        Forward returns with same index.
    control_vars : pd.DataFrame, optional
        Additional control variables with same index.

    Returns
    -------
    dict
        ``mean_gamma``: time-series mean of factor coefficient.
        ``t_stat``: t-statistic of mean_gamma.
        ``std_err``: standard error.
        ``n_periods``: number of periods with valid regression.
    """
    dates = factor.index.get_level_values("date").unique()
    betas: list[float] = []

    for d in dates:
        mask_f = factor.index.get_level_values("date") == d
        mask_r = forward_return.index.get_level_values("date") == d
        f_vals = factor.loc[mask_f].dropna()
        r_vals = forward_return.loc[mask_r].dropna()
        common = f_vals.index.intersection(r_vals.index)
        if len(common) < 10:
            continue

        y = r_vals.loc[common].values
        X = f_vals.loc[common].values  # noqa: N806

        if control_vars is not None:
            c_vals = control_vars.loc[common]
            X = np.column_stack([X, c_vals.values])  # noqa: N806

        X_with_const = np.column_stack([np.ones(len(X)), X])  # noqa: N806
        try:
            beta = np.linalg.lstsq(X_with_const, y, rcond=None)[0]
            betas.append(beta[1])  # first coefficient after constant
        except np.linalg.LinAlgError:
            continue

    if len(betas) < 2:
        return {"mean_gamma": 0.0, "t_stat": 0.0, "std_err": 0.0, "n_periods": len(betas)}

    betas_arr = np.array([b for b in betas if not np.isnan(b)])
    if len(betas_arr) < 2:
        return {"mean_gamma": 0.0, "t_stat": 0.0, "std_err": 0.0, "n_periods": len(betas_arr)}

    mean_gamma = float(betas_arr.mean())
    std_err = float(np.std(betas_arr, ddof=1) / np.sqrt(len(betas_arr)))
    t_stat = mean_gamma / std_err if std_err > 0 else 0.0

    return {
        "mean_gamma": mean_gamma,
        "t_stat": t_stat,
        "std_err": std_err,
        "n_periods": len(betas),
    }


def factor_correlation_matrix(factor_df: pd.DataFrame) -> pd.DataFrame:
    """Pairwise cross-sectional correlation matrix of factors.

    Parameters
    ----------
    factor_df : pd.DataFrame
        Columns are factor names, rows are (date, symbol) MultiIndex.

    Returns
    -------
    pd.DataFrame
        Correlation matrix (n_factors x n_factors).
    """
    return factor_df.corr(method="spearman")


def factor_turnover(factor: pd.Series, quantiles: int = 10) -> float:
    """Average fraction of stocks changing quantile between consecutive periods.

    Parameters
    ----------
    factor : pd.Series
        Factor values with (date, symbol) MultiIndex.
    quantiles : int
        Number of quantile groups (default 10).

    Returns
    -------
    float
        Average turnover rate (0 = no change, 1 = complete turnover).
    """
    dates = sorted(factor.index.get_level_values("date").unique())
    if len(dates) < 2:
        return 0.0

    # Compute quantile membership per date
    quantile_map: dict[pd.Timestamp, pd.Series] = {}
    for d in dates:
        mask = factor.index.get_level_values("date") == d
        f_vals = factor.loc[mask].dropna()
        if len(f_vals) < quantiles or f_vals.nunique() < 2:
            continue
        try:
            quantile_map[d] = pd.qcut(f_vals.rank(), quantiles, labels=False, duplicates="drop")
        except ValueError:
            continue

    changes: list[float] = []
    for i in range(1, len(dates)):
        prev_d = quantile_map.get(dates[i - 1])
        curr_d = quantile_map.get(dates[i])
        if prev_d is None or curr_d is None:
            continue
        common = prev_d.index.intersection(curr_d.index)
        if len(common) == 0:
            continue
        changes.append((prev_d.loc[common] != curr_d.loc[common]).mean())

    return float(np.mean(changes)) if changes else 0.0
