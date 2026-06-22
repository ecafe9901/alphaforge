"""Shared utilities for AlphaForge."""

from pathlib import Path

import pandas as pd


def ensure_dir(path: str | Path) -> Path:
    """Ensure a directory exists, creating it if necessary."""
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_trading_dates(start: str, end: str) -> pd.DatetimeIndex:
    """Generate a placeholder trading date range.

    In Phase 1, this will use the actual A-share trading calendar.
    For now, it generates business days as a rough approximation.
    """
    return pd.bdate_range(start=start, end=end, freq="B")


def align_financial_dates(report_date: pd.Timestamp) -> pd.Timestamp:
    """Get the first date when financial data becomes tradable.

    A-share reporting deadlines:
      - Q1 (Jan-Mar): publish by Apr 30 -> available from May 1
      - Semi-annual (Jan-Jun): publish by Aug 31 -> available from Sep 1
      - Q3 (Jan-Sep): publish by Oct 31 -> available from Nov 1
      - Annual (Jan-Dec): publish by Apr 30 -> available from May 1
    """
    m = report_date.month
    y = report_date.year
    if m <= 3:  # Q1 / Annual
        return pd.Timestamp(year=y, month=5, day=1)
    if m <= 6:  # Semi-annual
        return pd.Timestamp(year=y, month=9, day=1)
    if m <= 9:  # Q3
        return pd.Timestamp(year=y, month=11, day=1)
    # Q4 / Annual
    return pd.Timestamp(year=y + 1, month=5, day=1)
