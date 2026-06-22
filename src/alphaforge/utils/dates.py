"""Date utility functions for A-share market."""

from __future__ import annotations

import pandas as pd

# A-share trading session constants
TRADING_DAYS_PER_YEAR = 252
MORNING_SESSION = ("09:30", "11:30")
AFTERNOON_SESSION = ("13:00", "15:00")


def is_trading_day(date: pd.Timestamp | str) -> bool:
    """Check if a date is a likely A-share trading day (weekday)."""
    dt = pd.Timestamp(date)
    return dt.weekday() < 5


def get_trading_days(start: str, end: str) -> pd.DatetimeIndex:
    """Get business days between start and end (approximation until calendar is built)."""
    return pd.bdate_range(start=start, end=end, freq="B")


def align_to_trading_day(date: pd.Timestamp) -> pd.Timestamp:
    """Align a date to the next trading day if it falls on a non-trading day."""
    while not is_trading_day(date):
        date += pd.Timedelta(days=1)
    return date


def years_between(start: str, end: str) -> float:
    """Calculate years between two dates (trading day count / 252)."""
    days = len(pd.bdate_range(start=start, end=end, freq="B"))
    return days / TRADING_DAYS_PER_YEAR


def format_freq_days(freq: str) -> int:
    """Convert frequency string to approximate number of trading days."""
    mapping = {
        "daily": 1,
        "weekly": 5,
        "biweekly": 10,
        "monthly": 21,
        "quarterly": 63,
        "yearly": 252,
    }
    return mapping.get(freq, 21)
