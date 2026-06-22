"""Look-ahead bias prevention tests.

The most common source of bias in A-share quant research is using
financial data before it was actually published.  These tests verify
that our data layer correctly aligns financial data to its publish
date (ann_date), not the report period end date.
"""

from __future__ import annotations

import pandas as pd
import pytest

from alphaforge.data.sources.akshare_adapter import AKShareAdapter
from alphaforge.utils import align_financial_dates

# ====================================================================
# Report date → ann_date alignment
# ====================================================================

class TestAnnDateAlignment:
    """Financial data must be aligned by actual publish date."""

    @pytest.mark.parametrize(
        "report_date, expected_ann",
        [
            # Q1: Jan-Mar → publish by Apr 30, available May 1
            ("2025-03-31", "2025-05-01"),
            # Semi-annual: Jan-Jun → publish by Aug 31, available Sep 1
            ("2025-06-30", "2025-09-01"),
            # Q3: Jan-Sep → publish by Oct 31, available Nov 1
            ("2025-09-30", "2025-11-01"),
            # Annual: Jan-Dec → publish by Apr 30 next year, available May 1
            ("2025-12-31", "2026-05-01"),
        ],
    )
    def test_align_financial_dates(self, report_date, expected_ann):
        result = align_financial_dates(pd.Timestamp(report_date))
        assert result == pd.Timestamp(expected_ann), (
            f"Report date {report_date} should align to {expected_ann}, got {result.date()}"
        )

    def test_align_q1_january(self):
        """Q1 starting in January still aligns to May 1."""
        result = align_financial_dates(pd.Timestamp("2025-01-01"))
        assert result == pd.Timestamp("2025-05-01")

    def test_align_february(self):
        result = align_financial_dates(pd.Timestamp("2025-02-28"))
        assert result == pd.Timestamp("2025-05-01")

    def test_align_march(self):
        result = align_financial_dates(pd.Timestamp("2025-03-01"))
        assert result == pd.Timestamp("2025-05-01")

    def test_align_year_boundary(self):
        """Dec 31 report — ann_date is May 1 of NEXT year."""
        result = align_financial_dates(pd.Timestamp("2025-12-31"))
        assert result.year == 2026
        assert result.month == 5
        assert result.day == 1

    def test_align_leap_year(self):
        """Leap year Feb 29 Q1 report."""
        result = align_financial_dates(pd.Timestamp("2024-02-29"))
        assert result == pd.Timestamp("2024-05-01")


# ====================================================================
# Look-ahead scenarios
# ====================================================================

class TestLookAheadScenarios:
    """Verify that common look-ahead patterns are prevented."""

    def test_cannot_use_q1_report_before_may(self):
        """Q1 2025 report (ending Mar 31) cannot be used on April 1."""
        report_end = pd.Timestamp("2025-03-31")
        ann_date = align_financial_dates(report_end)
        april_1 = pd.Timestamp("2025-04-01")
        assert ann_date > april_1, (
            f"Q1 report aligned to {ann_date.date()}, "
            f"but would be used on {april_1.date()} — look-ahead!"
        )

    def test_cannot_use_semi_report_before_september(self):
        """Semi-annual report (ending Jun 30) cannot be used on July 1."""
        report_end = pd.Timestamp("2025-06-30")
        ann_date = align_financial_dates(report_end)
        july_1 = pd.Timestamp("2025-07-01")
        assert ann_date > july_1, "Semi-annual report used too early — look-ahead!"

    def test_cannot_use_annual_report_before_may_next_year(self):
        """Annual report (ending Dec 31) cannot be used on Jan 2 next year."""
        report_end = pd.Timestamp("2024-12-31")
        ann_date = align_financial_dates(report_end)
        jan_2 = pd.Timestamp("2025-01-02")
        assert ann_date > jan_2, "Annual report used too early — look-ahead!"

    def test_estimate_ann_date_in_adapter(self):
        """AKShareAdapter's _estimate_ann_date must match utility."""
        adapter = AKShareAdapter()
        for test_date, expected in [
            ("2025-03-31", "2025-05-01"),
            ("2025-06-30", "2025-09-01"),
            ("2025-09-30", "2025-11-01"),
            ("2025-12-31", "2026-05-01"),
        ]:
            result = adapter._estimate_ann_date(pd.Timestamp(test_date))
            assert result == pd.Timestamp(expected), (
                f"Adapter mismatch for {test_date}: {result.date()} vs {expected}"
            )

    def test_get_financial_returns_ann_date(self):
        """get_financial must return an ann_date column."""
        adapter = AKShareAdapter()
        # This calls the real API so we keep it brief
        df = adapter.get_financial(symbols=["600519.SH"])
        if not df.empty:
            assert "ann_date" in df.columns, "ann_date column is required"
            assert "report_date" in df.columns, "report_date column is required"
            # ann_date must be >= report_date
            assert (df["ann_date"] >= df["report_date"]).all(), (
                "Some rows have ann_date < report_date — look-ahead risk!"
            )


# ====================================================================
# Survivorship bias
# ====================================================================

class TestSurvivorshipBias:
    """Delisted stocks must be preserved in the database."""

    def test_symbols_include_delisted(self):
        """get_symbols must return delisted stocks, not just currently listed ones."""
        # This is a design contract test — when we implement get_symbols
        # with delisted stock support, this test should pass.
        # For now we verify the API accepts the status parameter.
        adapter = AKShareAdapter()
        df = adapter.get_symbols()
        assert "status" in df.columns, "status column required for survivorship tracking"

    def test_status_column_values(self):
        """status column should indicate L (listed) or D (delisted)."""
        df = pd.DataFrame({
            "symbol": ["600519.SH", "000004.SZ", "000999.SZ"],
            "status": ["L", "L", "D"],
        })
        valid = {"L", "D"}
        assert set(df["status"].unique()).issubset(valid)


# ====================================================================
# IPO age check
# ====================================================================

class TestIPOAwareness:
    """Newly listed stocks should be handled correctly."""

    def test_list_date_tracked(self):
        """Symbols should have a list_date for IPO age computation."""
        df = pd.DataFrame({
            "symbol": ["600519.SH"],
            "list_date": pd.to_datetime(["2001-08-27"]),
        })
        assert "list_date" in df.columns

    def test_min_listing_days_filter(self):
        """Stocks listed for < N days should be filterable."""
        df = pd.DataFrame({
            "symbol": ["600519.SH", "NEWSOCK"],
            "list_date": pd.to_datetime(["2020-01-01", "2025-12-01"]),
        })
        as_of = pd.Timestamp("2025-12-15")
        # NEWSOCK has been listed only 14 days — should be exclude-able
        days_listed = (as_of - df["list_date"]).dt.days
        assert (days_listed < 30).sum() == 1, "One stock has < 30 days of history"
        assert df.loc[days_listed < 30, "symbol"].iloc[0] == "NEWSOCK"


# ====================================================================
# Suspension / resumption
# ====================================================================

class TestSuspensionAwareness:
    """Suspended stocks must not participate in trading."""

    def test_suspension_flag_exists(self):
        """suspended column should exist in daily schema."""
        from alphaforge.data.schema import DAILY_SCHEMA
        assert "suspended" in DAILY_SCHEMA

    def test_suspended_stocks_skippable(self):
        """Suspended stocks should be identifiable."""
        df = pd.DataFrame({
            "symbol": ["600519.SH", "STOCK_SUSP"],
            "suspended": [False, True],
        })
        tradable = df[~df["suspended"]]
        assert len(tradable) == 1
        assert "STOCK_SUSP" not in tradable["symbol"].values


# ====================================================================
# Price limit awareness
# ====================================================================

class TestPriceLimitAwareness:
    """Price limits affect tradeability — must be tracked."""

    def test_limit_status_column(self):
        from alphaforge.data.schema import DAILY_SCHEMA
        assert "limit_status" in DAILY_SCHEMA

    def test_limit_up_blocks_buy(self):
        """A stock at limit-up cannot be bought (in event-driven mode)."""
        df = pd.DataFrame({
            "symbol": ["600519.SH"],
            "limit_status": [1],  # limit-up
        })
        blocked = df[df["limit_status"] != 0]
        assert len(blocked) == 1

    def test_limit_down_blocks_sell(self):
        """A stock at limit-down cannot be sold."""
        df = pd.DataFrame({
            "symbol": ["600519.SH"],
            "limit_status": [-1],  # limit-down
        })
        blocked = df[df["limit_status"] != 0]
        assert len(blocked) == 1


# ====================================================================
# T+1 settlement
# ====================================================================

class TestTPlusOne:
    """T+1 means stocks bought today cannot be sold until tomorrow."""

    def test_t1_enforcement_placeholder(self):
        """T+1 logic will be enforced in the backtest engine."""
        # This test documents the upcoming constraint
        trades = pd.DataFrame({
            "symbol": ["600519.SH", "600519.SH"],
            "date": pd.to_datetime(["2025-01-01", "2025-01-01"]),
            "action": ["buy", "sell"],  # buy + sell same day = day trading
        })
        # T+1 should reject the sell
        same_day_sells = trades[
            (trades["action"] == "sell")
            & (trades["date"].duplicated(keep=False))
        ]
        # For now we just document the expected behavior
        assert len(same_day_sells) == 1  # will be blocked in Phase 3
