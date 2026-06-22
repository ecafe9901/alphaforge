"""Data reliability: schema compliance, OHLC consistency, date integrity."""

from __future__ import annotations

import pandas as pd
import pytest

from alphaforge.data.schema import (
    DAILY_SCHEMA,
    FINANCIAL_SCHEMA,
    VALUATION_SCHEMA,
    validate,
    validate_schema,
)


def _daily(**overrides) -> pd.DataFrame:
    """Helper: create a one-row daily DataFrame with all required columns."""
    row = {
        "symbol": ["600519.SH"],
        "date": pd.to_datetime(["2025-01-01"]),
        "open": [10.0],
        "high": [11.0],
        "low": [9.0],
        "close": [10.5],
        "volume": [1000.0],
        "amount": [10000.0],
    }
    row.update(overrides)
    max_len = max(len(v) for v in row.values())
    for k, v in row.items():
        if len(v) < max_len:
            row[k] = v * max_len
    return pd.DataFrame(row)


# ====================================================================
# Schema compliance
# ====================================================================

class TestSchemaCompliance:
    """Every DataFrame written to storage must conform to its schema."""

    def test_schema_has_all_columns(self):
        assert "symbol" in DAILY_SCHEMA
        assert "date" in DAILY_SCHEMA
        assert "open" in DAILY_SCHEMA
        assert "high" in DAILY_SCHEMA
        assert "low" in DAILY_SCHEMA
        assert "close" in DAILY_SCHEMA

    def test_daily_schema_price_and_volume(self):
        required = {"open", "high", "low", "close", "volume", "amount"}
        assert required.issubset(DAILY_SCHEMA.keys())

    def test_financial_schema_key_fields(self):
        required = {"symbol", "ann_date", "report_date", "revenue", "net_profit", "roe"}
        assert required.issubset(FINANCIAL_SCHEMA.keys())

    def test_valuation_schema_key_fields(self):
        required = {"symbol", "date", "pe_ttm", "pb", "market_cap"}
        assert required.issubset(VALUATION_SCHEMA.keys())

    def test_good_daily_passes_validation(self):
        result = validate(_daily(), "daily")
        assert result.passed, f"Expected pass, got: {result}"

    def test_missing_column_detected(self):
        bad = _daily().drop(columns=["open"])
        result = validate(bad, "daily")
        assert not result.passed
        assert any("open" in e for e in result.errors)

    def test_validate_schema_legacy(self):
        df = pd.DataFrame({"symbol": ["600519.SH"]})
        missing = validate_schema(df, DAILY_SCHEMA)
        assert "symbol" not in missing
        assert "date" in missing


# ====================================================================
# OHLC relationships
# ====================================================================

class TestOHLCIntegrity:
    """OHLC: high >= max(open,close), low <= min(open,close)."""

    def test_high_gte_max_open_close(self):
        result = validate(_daily(high=[9.5]), "daily")
        assert not result.passed
        assert any("high" in e for e in result.errors)

    def test_low_lte_min_open_close(self):
        result = validate(_daily(low=[10.1]), "daily")
        assert not result.passed

    def test_ohlc_valid_ok(self):
        result = validate(_daily(), "daily")
        assert result.passed

    def test_ohlc_tolerates_equal_values(self):
        result = validate(_daily(low=[10.0]), "daily")  # low == open
        assert result.passed


# ====================================================================
# Price non-negative
# ====================================================================

class TestPriceNonNegative:
    """Prices must be strictly positive."""

    def test_zero_price_rejected(self):
        result = validate(_daily(open=[0.0], low=[0.0]), "daily")
        assert not result.passed

    def test_negative_price_rejected(self):
        result = validate(_daily(open=[-5.0], low=[-5.0]), "daily")
        assert not result.passed

    @pytest.mark.parametrize("price", [0.01, 0.1, 1000.0, 1_000_000.0])
    def test_valid_prices_pass(self, price):
        result = validate(_daily(
            open=[price], high=[price * 1.1], low=[price * 0.9], close=[price],
        ), "daily")
        assert result.passed


# ====================================================================
# Date integrity
# ====================================================================

class TestDateIntegrity:
    """Date column must be populated with valid dates."""

    def test_nat_date_detected(self):
        result = validate(_daily(date=pd.to_datetime([pd.NaT])), "daily")
        assert not result.passed

    def test_date_as_string_coerced(self):
        df = _daily(date=["2025-01-01"])
        df["date"] = pd.to_datetime(df["date"])
        result = validate(df, "daily")
        assert result.passed

    def test_date_out_of_range_accepted(self):
        result = validate(_daily(date=pd.to_datetime(["1900-01-01"])), "daily")
        assert result.passed


# ====================================================================
# Uniqueness
# ====================================================================

class TestUniqueness:
    """Each (symbol, date) must be unique within a table."""

    def test_duplicate_key_detected(self):
        result = validate(_daily(
            symbol=["600519.SH", "600519.SH"],
            date=pd.to_datetime(["2025-01-01", "2025-01-01"]),
            open=[10.0, 10.1],
            close=[10.5, 10.6],
        ), "daily")
        assert not result.passed
        assert any("duplicate" in e.lower() for e in result.errors)

    def test_unique_data_passes(self):
        result = validate(_daily(
            symbol=["600519.SH", "000858.SZ"],
            date=pd.to_datetime(["2025-01-01", "2025-01-01"]),
            open=[10.0, 20.0],
            high=[11.0, 21.0],
            low=[9.0, 19.0],
            close=[10.5, 20.5],
        ), "daily")
        assert result.passed


# ====================================================================
# limit_status
# ====================================================================

class TestLimitStatus:
    """limit_status must be -1, 0, or 1."""

    def test_valid_limit_statuses(self):
        df = pd.concat([
            _daily(symbol=["A"], limit_status=[-1]),
            _daily(symbol=["B"], limit_status=[0]),
            _daily(symbol=["C"], limit_status=[1]),
        ], ignore_index=True)
        result = validate(df, "daily")
        assert result.passed

    def test_invalid_limit_status(self):
        result = validate(_daily(limit_status=[2]), "daily")
        assert not result.passed


# ====================================================================
# Empty data
# ====================================================================

class TestEmptyData:
    """Empty DataFrames should be handled gracefully."""

    def test_empty_df_has_errors_and_warnings(self):
        df = pd.DataFrame()
        result = validate(df, "daily")
        assert not result.passed  # missing all required cols
        assert result.warnings  # "DataFrame is empty"

    def test_empty_detected_when_required_cols_missing(self):
        """An empty/skeleton DF without all required columns fails validation."""
        df = pd.DataFrame({"symbol": pd.Series(dtype=str), "date": pd.Series(dtype="datetime64[ns]")})
        result = validate(df, "daily")
        assert not result.passed  # missing open/high/low/close/volume/amount
        assert any("open" in e for e in result.errors)
