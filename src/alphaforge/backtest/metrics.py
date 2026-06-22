"""Performance metrics computation for backtest results.

All functions accept a return series and compute standard quantitative
metrics.  Multiple functions can be composed via
:func:`compute_performance_metrics`.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

TRADING_DAYS_PER_YEAR = 252
RISK_FREE_RATE = 0.02  # 2% risk-free rate for A-share


def compute_performance_metrics(
    returns: pd.Series,
    benchmark_returns: pd.Series | None = None,
    turnover: pd.Series | None = None,
) -> dict[str, float]:
    """Compute comprehensive performance metrics from a return series.

    When ``benchmark_returns`` is provided, alpha, beta, and information
    ratio are also computed.  When ``turnover`` is provided, holding period
    and turnover analysis are included.

    Args:
        returns: Series of portfolio period returns.
        benchmark_returns: Optional benchmark return series, same index.
        turnover: Optional turnover series (fraction of portfolio turned over
            each period).

    Returns:
        Dictionary of performance metric names to values.
    """
    if returns.empty or returns.isna().all():
        return {}

    metrics: dict[str, float] = {}

    # Basic return
    cumulative = (1 + returns).prod() - 1
    metrics["cumulative_return"] = float(cumulative)

    n = len(returns)
    ann_factor = TRADING_DAYS_PER_YEAR / max(n, 1)
    metrics["annualized_return"] = float((1 + cumulative) ** ann_factor - 1)

    # Volatility
    vol = returns.std()
    metrics["annualized_vol"] = float(vol * np.sqrt(TRADING_DAYS_PER_YEAR))

    # Sharpe ratio
    excess = returns.mean() - RISK_FREE_RATE / TRADING_DAYS_PER_YEAR
    metrics["sharpe_ratio"] = float(
        excess / vol * np.sqrt(TRADING_DAYS_PER_YEAR) if vol > 0 else 0.0
    )

    # Sortino ratio
    downside = returns[returns < 0].std()
    metrics["sortino_ratio"] = float(
        excess / downside * np.sqrt(TRADING_DAYS_PER_YEAR) if downside > 0 else 0.0
    )

    # Max drawdown
    wealth = (1 + returns).cumprod()
    peak = wealth.cummax()
    drawdown = (wealth - peak) / peak
    metrics["max_drawdown"] = float(drawdown.min())

    # Calmar ratio
    max_dd = abs(metrics["max_drawdown"])
    metrics["calmar_ratio"] = float(
        metrics["annualized_return"] / max_dd if max_dd > 0 else 0.0
    )

    # Hit rate (win rate)
    metrics["hit_rate"] = float(
        (returns > 0).sum() / max(n, 1)
    )

    # Profit/Loss ratio
    avg_win = returns[returns > 0].mean() if (returns > 0).any() else 0.0
    avg_loss = abs(returns[returns < 0].mean()) if (returns < 0).any() else 0.0
    metrics["profit_loss_ratio"] = float(
        avg_win / avg_loss if avg_loss > 0 else 0.0
    )

    # Benchmark-relative metrics
    if benchmark_returns is not None:
        ab = alpha_beta(returns, benchmark_returns)
        metrics.update(ab)
        metrics["information_ratio"] = information_ratio(returns, benchmark_returns)

    # Turnover-based metrics
    if turnover is not None:
        metrics["avg_holding_period"] = avg_holding_period(turnover)
        ta = turnover_analysis(turnover)
        metrics["avg_daily_turnover"] = ta["avg_daily_turnover"]
        metrics["turnover_std"] = ta["turnover_std"]

    # Consecutive wins/losses
    streaks = max_consecutive_wins_losses(returns)
    metrics.update(streaks)

    return metrics


def alpha_beta(
    returns: pd.Series, benchmark_returns: pd.Series,
) -> dict[str, float]:
    """Compute alpha and beta relative to a benchmark.

    Regresses excess returns on excess benchmark returns:
    ``R_portfolio - R_f = alpha + beta * (R_benchmark - R_f) + epsilon``

    Args:
        returns: Portfolio return series.
        benchmark_returns: Benchmark return series, same index.

    Returns:
        dict with keys ``alpha`` (annualized), ``beta``, and ``r_squared``.
    """
    aligned = pd.concat(
        [returns, benchmark_returns], axis=1, join="inner", keys=["portfolio", "benchmark"]
    ).dropna()

    if len(aligned) < 10:
        return {"alpha": 0.0, "beta": 0.0, "r_squared": 0.0}

    rf_daily = RISK_FREE_RATE / TRADING_DAYS_PER_YEAR
    p_excess = aligned["portfolio"] - rf_daily
    b_excess = aligned["benchmark"] - rf_daily

    beta, alpha_excess, r_value, _, _ = stats.linregress(b_excess.values, p_excess.values)
    alpha_ann = alpha_excess * TRADING_DAYS_PER_YEAR

    return {
        "alpha": float(alpha_ann),
        "beta": float(beta),
        "r_squared": float(r_value ** 2),
    }


def information_ratio(returns: pd.Series, benchmark_returns: pd.Series) -> float:
    """Information ratio — annualized tracking error adjusted excess return.

    ``IR = mean(R_portfolio - R_benchmark) / std(R_portfolio - R_benchmark) * sqrt(252)``
    """
    aligned = pd.concat(
        [returns, benchmark_returns], axis=1, join="inner", keys=["portfolio", "benchmark"]
    ).dropna()

    if len(aligned) < 2:
        return 0.0

    excess = aligned["portfolio"] - aligned["benchmark"]
    tracking_error = excess.std()
    if tracking_error <= 0:
        return 0.0

    return float(excess.mean() / tracking_error * np.sqrt(TRADING_DAYS_PER_YEAR))


def win_rate_by_period(returns: pd.Series, freq: str = "ME") -> pd.Series:
    """Compute win rate (fraction of positive periods) by calendar period.

    Args:
        returns: Return series with DatetimeIndex.
        freq: Resample frequency — ``"ME"`` (month-end, default), ``"YE"``, etc.

    Returns:
        Series indexed by period boundary with win rate values.
    """
    return returns.resample(freq).apply(
        lambda x: (x > 0).sum() / max(len(x), 1) if len(x) > 0 else float("nan")
    )


def max_consecutive_wins_losses(returns: pd.Series) -> dict[str, float]:
    """Find the longest consecutive win/loss streak.

    Returns:
        dict with keys ``max_consecutive_wins``, ``max_consecutive_losses``,
        ``avg_win_streak``, ``avg_loss_streak``.
    """
    signs = np.sign(returns.values)

    current_win = 0
    current_loss = 0
    max_win = 0
    max_loss = 0
    win_streaks: list[int] = []
    loss_streaks: list[int] = []

    for s in signs:
        if s > 0:
            current_win += 1
            if current_loss > 0:
                loss_streaks.append(current_loss)
                current_loss = 0
            max_win = max(max_win, current_win)
        elif s < 0:
            current_loss += 1
            if current_win > 0:
                win_streaks.append(current_win)
                current_win = 0
            max_loss = max(max_loss, current_loss)
        else:
            # s == 0 — breaks both streaks
            if current_win > 0:
                win_streaks.append(current_win)
                current_win = 0
            if current_loss > 0:
                loss_streaks.append(current_loss)
                current_loss = 0

    # Final flush
    if current_win > 0:
        win_streaks.append(current_win)
    if current_loss > 0:
        loss_streaks.append(current_loss)

    return {
        "max_consecutive_wins": float(max_win),
        "max_consecutive_losses": float(max_loss),
        "avg_win_streak": float(np.mean(win_streaks)) if win_streaks else 0.0,
        "avg_loss_streak": float(np.mean(loss_streaks)) if loss_streaks else 0.0,
    }


def avg_holding_period(turnover: pd.Series) -> float:
    """Estimate average holding period from turnover.

    ``holding_period = 2 / avg_daily_turnover`` (approximate, in days).
    A turnover of 0.5 means half the portfolio is replaced each period,
    implying an average holding period of 2/0.5 = 4 days.

    Args:
        turnover: Series of turnover fractions (0.0 to 1.0+).

    Returns:
        Estimated average holding period in trading days.
    """
    avg_to = turnover.mean()
    if avg_to <= 0:
        return float("inf")
    return float(2.0 / avg_to)


def turnover_analysis(turnover: pd.Series) -> dict[str, float]:
    """Compute turnover summary statistics.

    Args:
        turnover: Series of turnover fractions.

    Returns:
        dict with ``avg_daily_turnover``, ``avg_monthly_turnover``,
        and ``turnover_std``.
    """
    avg_daily = float(turnover.mean())
    std_daily = float(turnover.std())
    avg_monthly = float(turnover.mean()) * 21 if len(turnover) > 1 else avg_daily

    return {
        "avg_daily_turnover": avg_daily,
        "avg_monthly_turnover": avg_monthly,
        "turnover_std": std_daily,
    }
