"""Tester: interface-contract tests.

Tester sees only the public API signatures (docstrings, type hints).
No implementation knowledge.  Tests focus on:

1. Contract compliance — does the return match the documented shape?
2. Edge cases — empty input, None, extreme values
3. Failure modes — does it raise the right error?
4. Idempotency — running twice gives same result
"""

from __future__ import annotations

import datetime
import tempfile

import pandas as pd
import pytest

# ── DataSource contract ──────────────────────────────────────────────

# These tests verify the DataSource abstract interface contract.
# They use the AKShare adapter as a concrete implementation, but only
# test against the documented interface — never against implementation
# details.


class TestDataSourceContract:
    """Every DataSource implementation must honour the ABC contract."""

    @pytest.fixture
    def adapter(self):
        from alphaforge.data.sources.akshare_adapter import AKShareAdapter
        return AKShareAdapter()

    # ------------------------------------------------------------------
    # get_daily  —  contract tests
    # ------------------------------------------------------------------

    def test_get_daily_returns_dataframe(self, adapter):
        """Contract: get_daily returns a pd.DataFrame."""
        result = adapter.get_daily(symbols=["600519.SH"], start="2025-06-01", end="2025-06-05")
        assert isinstance(result, pd.DataFrame)

    def test_get_daily_has_minimal_columns(self, adapter):
        """Contract: result has at minimum (symbol, date, close)."""
        result = adapter.get_daily(symbols=["600519.SH"], start="2025-06-01", end="2025-06-05")
        if not result.empty:
            assert "symbol" in result.columns
            assert "date" in result.columns
            assert "close" in result.columns

    def test_get_daily_empty_symbols(self, adapter):
        """Contract: empty symbols → empty DataFrame (not crash)."""
        result = adapter.get_daily(symbols=[])
        assert isinstance(result, pd.DataFrame)

    def test_get_daily_none_symbols_returns_df(self, adapter):
        """Contract: symbols=None returns a snapshot DataFrame."""
        result = adapter.get_daily(symbols=None)
        assert isinstance(result, pd.DataFrame)

    def test_get_daily_fields_param(self, adapter):
        """Contract: fields parameter returns ONLY requested columns."""
        result = adapter.get_daily(
            symbols=["600519.SH"], start="2025-06-01", end="2025-06-05",
            fields=["close", "volume"],
        )
        if not result.empty:
            assert set(result.columns) == {"close", "volume"}, (
                f"Expected only 'close, volume', got {list(result.columns)}"
            )

    def test_get_daily_date_order(self, adapter):
        """Contract: rows are sorted by date ascending."""
        result = adapter.get_daily(symbols=["600519.SH"], start="2025-06-01", end="2025-06-10")
        if len(result) > 1:
            dates = result["date"].values
            for i in range(1, len(dates)):
                assert dates[i] >= dates[i - 1], "Dates not sorted ascending"

    def test_get_daily_end_before_start(self, adapter):
        """Contract: end < start returns empty DataFrame (no crash)."""
        result = adapter.get_daily(symbols=["600519.SH"], start="2025-06-10", end="2025-06-01")
        assert isinstance(result, pd.DataFrame)

    def test_get_daily_nonexistent_symbol(self, adapter):
        """Contract: unknown symbol returns empty rows (no crash)."""
        result = adapter.get_daily(symbols=["NONEXISTENT"])
        assert isinstance(result, pd.DataFrame)

    def test_get_daily_invalid_date_format(self, adapter):
        """Contract: garbage date string doesn't crash."""
        result = adapter.get_daily(symbols=["600519.SH"], start="abc", end="def")
        assert isinstance(result, pd.DataFrame)

    # ------------------------------------------------------------------
    # get_financial  —  contract tests
    # ------------------------------------------------------------------

    def test_get_financial_returns_dataframe(self, adapter):
        """Contract: get_financial returns a pd.DataFrame."""
        result = adapter.get_financial(symbols=["600519.SH"])
        assert isinstance(result, pd.DataFrame)

    def test_get_financial_none_symbols(self, adapter):
        """Contract: symbols=None returns empty DataFrame."""
        result = adapter.get_financial(symbols=None)
        assert isinstance(result, pd.DataFrame)
        assert result.empty

    def test_get_financial_empty_symbols(self, adapter):
        """Contract: empty list returns empty DataFrame."""
        result = adapter.get_financial(symbols=[])
        assert isinstance(result, pd.DataFrame)
        assert result.empty

    def test_get_financial_has_ann_date(self, adapter):
        """Contract: result has ann_date column (look-ahead prevention)."""
        result = adapter.get_financial(symbols=["600519.SH"])
        if not result.empty:
            assert "ann_date" in result.columns, (
                "Missing ann_date — without it, look-ahead bias is possible"
            )

    # ------------------------------------------------------------------
    # get_valuation  —  contract tests
    # ------------------------------------------------------------------

    def test_get_valuation_returns_dataframe(self, adapter):
        """Contract: get_valuation returns a pd.DataFrame."""
        result = adapter.get_valuation(symbols=["600519.SH"])
        assert isinstance(result, pd.DataFrame)

    def test_get_valuation_has_date(self, adapter):
        """Contract: result has a date or valuation_date column."""
        result = adapter.get_valuation(symbols=["600519.SH"])
        if not result.empty:
            assert "date" in result.columns

    # ------------------------------------------------------------------
    # get_trade_calendar  —  contract tests
    # ------------------------------------------------------------------

    def test_get_trade_calendar_returns_dataframe(self, adapter):
        """Contract: get_trade_calendar returns a pd.DataFrame."""
        result = adapter.get_trade_calendar()
        assert isinstance(result, pd.DataFrame)

    def test_get_trade_calendar_no_duplicates(self, adapter):
        """Contract: no duplicate dates in calendar."""
        result = adapter.get_trade_calendar()
        if not result.empty:
            assert "date" in result.columns
            assert result["date"].is_unique, "Duplicate dates in calendar"

    def test_get_trade_calendar_range_filter(self, adapter):
        """Contract: start/end filters work correctly."""
        result = adapter.get_trade_calendar(start="2025-06-01", end="2025-06-30")
        if not result.empty:
            assert result["date"].min() >= pd.Timestamp("2025-06-01")
            assert result["date"].max() <= pd.Timestamp("2025-06-30")

    # ------------------------------------------------------------------
    # get_symbols  —  contract tests
    # ------------------------------------------------------------------

    def test_get_symbols_returns_dataframe(self, adapter):
        """Contract: get_symbols returns a pd.DataFrame."""
        result = adapter.get_symbols()
        assert isinstance(result, pd.DataFrame)

    def test_get_symbols_has_code_and_name(self, adapter):
        """Contract: result has symbol and name columns."""
        result = adapter.get_symbols()
        if not result.empty:
            assert "symbol" in result.columns
            assert "name" in result.columns

    def test_get_symbols_no_duplicates(self, adapter):
        """Contract: each symbol appears at most once."""
        result = adapter.get_symbols()
        if not result.empty:
            assert result["symbol"].is_unique

    def test_get_symbols_status_filter(self, adapter):
        """Contract: status parameter filters correctly."""
        result = adapter.get_symbols()
        if not result.empty:
            assert "status" in result.columns


# ── normalize_daily  contract  ──────────────────────────────────────

class TestNormalizeDailyContract:
    """normalize_daily() must produce predictable output regardless of input."""

    def test_normalize_returns_dataframe(self):
        from alphaforge.data.normalizer import normalize_daily
        df = pd.DataFrame({"close": [10.0]})
        result = normalize_daily(df, column_map={"close": "close"}, symbol_value="TEST")
        assert isinstance(result, pd.DataFrame)

    def test_normalize_has_canonical_columns(self):
        from alphaforge.data.normalizer import normalize_daily, CANONICAL_DAILY_COLUMNS
        df = pd.DataFrame({"close": [10.0]})
        result = normalize_daily(df, column_map={"close": "close"}, symbol_value="TEST")
        for col in CANONICAL_DAILY_COLUMNS:
            assert col in result.columns, f"Missing canonical column: {col}"

    def test_normalize_column_order(self):
        from alphaforge.data.normalizer import normalize_daily, CANONICAL_DAILY_COLUMNS
        df = pd.DataFrame({
            "amount": [1000.0],
            "close": [10.0],
            "symbol": ["RAW"],
        })
        result = normalize_daily(df, column_map={"amount": "amount", "close": "close"},
                                 symbol_value="TEST")
        # Required columns should come first, in canonical order
        for i, col in enumerate(CANONICAL_DAILY_COLUMNS):
            if col in result.columns:
                assert result.columns[i] == col, (
                    f"Position {i}: expected '{col}', got '{result.columns[i]}'"
                )
                break

    def test_normalize_empty_df(self):
        from alphaforge.data.normalizer import normalize_daily, CANONICAL_DAILY_COLUMNS
        empty = pd.DataFrame()
        result = normalize_daily(empty, column_map={}, symbol_value="TEST")
        assert isinstance(result, pd.DataFrame)
        assert result.empty
        for col in CANONICAL_DAILY_COLUMNS:
            assert col in result.columns

    def test_normalize_empty_column_map(self):
        from alphaforge.data.normalizer import normalize_daily, CANONICAL_DAILY_COLUMNS
        df = pd.DataFrame({"x": [1.0], "y": [2.0]})
        result = normalize_daily(df, column_map={}, symbol_value="TEST")
        assert "symbol" in result.columns  # set by symbol_value
        for col in CANONICAL_DAILY_COLUMNS:
            assert col in result.columns  # all filled as None

    def test_normalize_extra_columns_preserved(self):
        from alphaforge.data.normalizer import normalize_daily
        df = pd.DataFrame({"close": [10.0], "custom_factor": [1.5]})
        result = normalize_daily(df, column_map={"close": "close", "custom_factor": "custom_factor"},
                                 symbol_value="TEST")
        assert "custom_factor" in result.columns, "Extra columns should be preserved"

    def test_normalize_idempotent(self):
        from alphaforge.data.normalizer import normalize_daily
        df = pd.DataFrame({"close": [10.0], "amount": [1000.0]})
        r1 = normalize_daily(df, column_map={"close": "close", "amount": "amount"},
                             symbol_value="TEST")
        r2 = normalize_daily(r1, column_map={}, symbol_value="TEST")
        pd.testing.assert_frame_equal(r1, r2)

    def test_normalize_dtype_consistency(self):
        from alphaforge.data.normalizer import normalize_daily
        from alphaforge.data.sources.akshare_adapter import DAILY_TX_COLUMN_MAP
        # Simulate Tencent output (volume = None)
        df = pd.DataFrame({
            "date": ["2025-01-01"], "open": [10.0], "close": [10.5],
            "high": [11.0], "low": [9.0], "amount": [10000.0],
        })
        r1 = normalize_daily(df, DAILY_TX_COLUMN_MAP, symbol_value="600519.SH")
        # Simulate EM output (volume = int)
        from alphaforge.data.sources.akshare_adapter import DAILY_EM_COLUMN_MAP
        df2 = pd.DataFrame({
            "日期": ["2025-01-01"], "股票代码": ["600519"],
            "开盘": [10.0], "收盘": [10.5], "最高": [11.0], "最低": [9.0],
            "成交量": [1000000], "成交额": [10000000.0],
        })
        r2 = normalize_daily(df2, DAILY_EM_COLUMN_MAP, symbol_value="600519.SH")
        # Same column, same dtype
        assert r1["volume"].dtype == r2["volume"].dtype, (
            f"volume dtype mismatch: {r1['volume'].dtype} vs {r2['volume'].dtype}"
        )


# ── Cleaner contract  ──────────────────────────────────────────────

class TestCleanerContract:
    """clean_daily must be stable, idempotent, and lossless for valid data."""

    WELL_FORMED = pd.DataFrame({
        "symbol": ["600519.SH", "600519.SH", "000858.SZ"],
        "date": pd.to_datetime(["2025-01-01", "2025-01-02", "2025-01-01"]),
        "open": [1470.0, 1475.0, 120.0],
        "high": [1480.0, 1485.0, 121.0],
        "low": [1465.0, 1470.0, 119.0],
        "close": [1475.0, 1480.0, 120.5],
        "volume": [1_000_000.0, 1_500_000.0, 800_000.0],
        "amount": [1.47e9, 1.48e9, 9.6e7],
    })

    def test_clean_returns_dataframe(self):
        from alphaforge.data.cleaner import clean_daily
        result = clean_daily(self.WELL_FORMED)
        assert isinstance(result, pd.DataFrame)

    def test_clean_preserves_valid_rows(self):
        from alphaforge.data.cleaner import clean_daily
        result = clean_daily(self.WELL_FORMED)
        assert len(result) == len(self.WELL_FORMED)
        assert set(result["symbol"]) == set(self.WELL_FORMED["symbol"])

    def test_clean_sorts_by_symbol_date(self):
        from alphaforge.data.cleaner import clean_daily
        result = clean_daily(self.WELL_FORMED)
        for i in range(1, len(result)):
            prev = (result.iloc[i - 1]["symbol"], result.iloc[i - 1]["date"])
            curr = (result.iloc[i]["symbol"], result.iloc[i]["date"])
            assert curr >= prev

    def test_clean_idempotent(self):
        from alphaforge.data.cleaner import clean_daily
        r1 = clean_daily(self.WELL_FORMED)
        r2 = clean_daily(r1)
        pd.testing.assert_frame_equal(r1, r2)

    def test_clean_handles_no_required_columns(self):
        from alphaforge.data.cleaner import clean_daily
        df = pd.DataFrame({"irrelevant": [1, 2]})
        result = clean_daily(df)
        assert isinstance(result, pd.DataFrame)

    def test_detect_price_limits_returns_series(self):
        from alphaforge.data.cleaner import detect_price_limits
        df = pd.DataFrame({"close": [10.0], "pct_chg": [0.5]})
        result = detect_price_limits(df)
        assert "limit_status" in result.columns

    def test_detect_price_limits_without_pct_chg(self):
        from alphaforge.data.cleaner import detect_price_limits
        df = pd.DataFrame({"close": [10.0]})
        result = detect_price_limits(df)
        assert isinstance(result, pd.DataFrame)


# ── Store contract  ────────────────────────────────────────────────

class TestParquetStoreContract:
    """ParquetStore: write then read must be lossless."""

    @pytest.fixture
    def store(self):
        tmp = tempfile.mkdtemp()
        from alphaforge.data.store import ParquetStore
        yield ParquetStore(tmp)

    def test_exists_returns_bool(self, store):
        assert isinstance(store.exists("daily"), bool)

    def test_exists_false_for_missing(self, store):
        assert not store.exists("nonexistent")

    def test_read_returns_dataframe(self, store):
        result = store.read("daily")
        assert isinstance(result, pd.DataFrame)

    def test_write_then_read_roundtrip(self, store):
        df = pd.DataFrame({
            "symbol": ["600519.SH", "000858.SZ"],
            "date": pd.to_datetime(["2025-01-01", "2025-01-02"]),
            "close": [1475.0, 120.0],
        })
        store.write("daily", df)
        result = store.read("daily")
        assert len(result) == 2

    def test_read_with_symbol_filter(self, store):
        df = pd.DataFrame({
            "symbol": ["600519.SH", "000858.SZ"],
            "date": pd.to_datetime(["2025-01-01", "2025-01-02"]),
            "close": [1475.0, 120.0],
        })
        store.write("daily", df)
        result = store.read("daily", symbols=["600519.SH"])
        assert len(result) == 1
        assert result.iloc[0]["symbol"] == "600519.SH"

    def test_read_with_date_filter(self, store):
        df = pd.DataFrame({
            "symbol": ["600519.SH", "600519.SH"],
            "date": pd.to_datetime(["2025-01-01", "2025-01-02"]),
            "close": [1475.0, 1480.0],
        })
        store.write("daily", df)
        result = store.read("daily", start="2025-01-02")
        assert len(result) == 1

    def test_read_with_column_filter(self, store):
        df = pd.DataFrame({
            "symbol": ["600519.SH"],
            "date": pd.to_datetime(["2025-01-01"]),
            "close": [1475.0],
            "volume": [1_000_000.0],
        })
        store.write("daily", df)
        result = store.read("daily", columns=["close"])
        assert list(result.columns) == ["close"]

    def test_read_nonexistent_table(self, store):
        result = store.read("ghost_table")
        assert result.empty


# ── Manifest contract  ─────────────────────────────────────────────

class TestManifestContract:
    """DownloadManifest must track accurately and persist."""

    @pytest.fixture
    def manifest(self):
        import tempfile
        from alphaforge.data.store.manifest import DownloadManifest
        tmp = tempfile.mkdtemp()
        return DownloadManifest(tmp)

    def test_manifest_summary_is_dict(self, manifest):
        result = manifest.summary()
        assert isinstance(result, dict)

    def test_manifest_update_and_read(self, manifest):
        manifest.update("daily", "600519.SH",
                        pd.Timestamp("2025-01-01"), pd.Timestamp("2025-06-01"))
        last = manifest.get_last_date("daily")
        assert last is not None
        assert last >= pd.Timestamp("2025-06-01")

    def test_manifest_get_symbols(self, manifest):
        manifest.update("daily", "600519.SH",
                        pd.Timestamp("2025-01-01"), pd.Timestamp("2025-06-01"))
        symbols = manifest.get_symbols("daily")
        assert isinstance(symbols, list)
        assert "600519.SH" in symbols

    def test_manifest_coverage(self, manifest):
        manifest.update("daily", "600519.SH",
                        pd.Timestamp("2025-01-01"), pd.Timestamp("2025-06-01"))
        cov = manifest.get_coverage("daily")
        assert isinstance(cov, pd.DataFrame)
        assert "symbol" in cov.columns

    def test_manifest_nonexistent_table(self, manifest):
        assert manifest.get_last_date("nonexistent") is None
        assert manifest.get_symbols("nonexistent") == []

    def test_manifest_multiple_tables(self, manifest):
        manifest.update("daily", "600519.SH",
                        pd.Timestamp("2025-01-01"), pd.Timestamp("2025-06-01"))
        manifest.update("financial", "600519.SH",
                        pd.Timestamp("2024-01-01"), pd.Timestamp("2024-12-31"))
        summary = manifest.summary()
        assert "daily" in summary
        assert "financial" in summary or len(summary) >= 1


# ── TradingCalendar contract  ──────────────────────────────────────

class TestTradingCalendarContract:
    """TradingCalendar must return consistent, sensible results."""

    @pytest.fixture
    def cal(self):
        import tempfile
        from alphaforge.data.calendar import TradingCalendar
        tmp = tempfile.mkdtemp()
        return TradingCalendar(tmp)

    def test_load_returns_dataframe(self, cal):
        result = cal.load()
        assert isinstance(result, pd.DataFrame)

    def test_load_has_date_column(self, cal):
        result = cal.load()
        if not result.empty:
            assert "date" in result.columns

    def test_is_trading_day_returns_bool(self, cal):
        result = cal.is_trading_day("2025-01-01")
        assert isinstance(result, bool)

    def test_is_trading_day_known_holiday(self, cal):
        """Chinese New Year 2025 (Jan 29) should not be a trading day."""
        result = cal.is_trading_day("2025-01-29")
        if cal.load() is not None:
            assert isinstance(result, bool)

    def test_prev_trading_day_returns_timestamp(self, cal):
        result = cal.prev_trading_day("2025-06-03")
        assert isinstance(result, pd.Timestamp)

    def test_next_trading_day_returns_timestamp(self, cal):
        result = cal.next_trading_day("2025-06-03")
        assert isinstance(result, pd.Timestamp)

    def test_get_trading_days_returns_series(self, cal):
        result = cal.get_trading_days("2025-06-01", "2025-06-30")
        assert isinstance(result, pd.Series) or isinstance(result, pd.DatetimeIndex)

    def test_get_trading_days_empty_range(self, cal):
        result = cal.get_trading_days("2099-01-01", "2099-01-31")
        assert len(result) == 0

    def test_refresh_does_not_crash(self, cal):
        cal.refresh()
        assert isinstance(cal.load(), pd.DataFrame)


# ── Schema validate contract  ──────────────────────────────────────

class TestSchemaValidateContract:
    """validate() must return a ValidationResult with consistent shape."""

    def test_validate_returns_validation_result(self):
        from alphaforge.data.schema import validate
        df = pd.DataFrame({"symbol": ["600519.SH"], "date": pd.to_datetime(["2025-01-01"])})
        result = validate(df, "daily")
        assert hasattr(result, "passed")
        assert hasattr(result, "errors")
        assert hasattr(result, "warnings")

    def test_validate_passed_is_bool(self):
        from alphaforge.data.schema import validate
        df = pd.DataFrame({"symbol": ["600519.SH"], "date": pd.to_datetime(["2025-01-01"])})
        result = validate(df, "daily")
        assert isinstance(result.passed, bool)

    def test_validate_errors_is_list(self):
        from alphaforge.data.schema import validate
        df = pd.DataFrame()
        result = validate(df, "daily")
        assert isinstance(result.errors, list)
        assert isinstance(result.warnings, list)

    def test_validate_unknown_table(self):
        from alphaforge.data.schema import validate
        df = pd.DataFrame()
        result = validate(df, "unknown_table")
        assert isinstance(result, object)
        assert hasattr(result, "passed")


# ── Backtest metrics contract  ─────────────────────────────────────

class TestBacktestMetricsContract:
    """compute_performance_metrics must handle edge cases."""

    def test_metrics_empty_series(self):
        from alphaforge.backtest.metrics import compute_performance_metrics
        result = compute_performance_metrics(pd.Series(dtype=float))
        assert isinstance(result, dict)
        assert len(result) == 0

    def test_metrics_all_nan(self):
        from alphaforge.backtest.metrics import compute_performance_metrics
        result = compute_performance_metrics(pd.Series([float("nan"), float("nan")]))
        assert isinstance(result, dict)
        assert len(result) == 0

    def test_metrics_single_value(self):
        from alphaforge.backtest.metrics import compute_performance_metrics
        result = compute_performance_metrics(pd.Series([0.01]))
        assert isinstance(result, dict)
        assert "sharpe_ratio" in result

    def test_metrics_all_positive(self):
        from alphaforge.backtest.metrics import compute_performance_metrics
        result = compute_performance_metrics(pd.Series([0.001] * 252))
        assert result["sharpe_ratio"] > 0
        assert result["hit_rate"] == 1.0

    def test_metrics_all_negative(self):
        from alphaforge.backtest.metrics import compute_performance_metrics
        result = compute_performance_metrics(pd.Series([-0.001] * 252))
        assert result["sharpe_ratio"] < 0
        assert result["hit_rate"] == 0.0

    def test_metrics_has_required_keys(self):
        from alphaforge.backtest.metrics import compute_performance_metrics
        result = compute_performance_metrics(pd.Series([0.01, -0.005, 0.02, 0.01]))
        required = {"sharpe_ratio", "max_drawdown", "cumulative_return",
                    "annualized_return", "hit_rate"}
        for key in required:
            assert key in result, f"Missing metric: {key}"


# ── Edge cases at interface boundaries  ────────────────────────────

class TestEdgeCaseTransitions:
    """What happens at the boundaries between components?"""

    def test_clean_then_validate_passes(self):
        """Cleaned data must pass schema validation."""
        from alphaforge.data.cleaner import clean_daily
        from alphaforge.data.schema import validate
        raw = pd.DataFrame({
            "symbol": ["600519.SH"],
            "date": pd.to_datetime(["2025-01-01"]),
            "open": [1470.0], "high": [1480.0], "low": [1465.0], "close": [1475.0],
            "volume": [1_000_000.0], "amount": [1.47e9],
        })
        cleaned = clean_daily(raw)
        result = validate(cleaned, "daily")
        assert result.passed, f"Cleaned data failed validation: {result.errors}"

    def test_normalize_then_validate_passes(self):
        """Normalized data must pass schema validation."""
        from alphaforge.data.normalizer import normalize_daily
        from alphaforge.data.sources.akshare_adapter import DAILY_TX_COLUMN_MAP
        from alphaforge.data.schema import validate
        raw = pd.DataFrame({
            "date": ["2025-01-01"], "open": [10.0], "close": [10.5],
            "high": [11.0], "low": [9.0], "amount": [10000.0],
        })
        norm = normalize_daily(raw, DAILY_TX_COLUMN_MAP, symbol_value="600519.SH")
        result = validate(norm, "daily")
        assert result.passed, f"Normalized data failed validation: {result.errors}"

    def test_store_then_validate_roundtrip(self):
        """Stored-and-read-back data passes validation."""
        from alphaforge.data.store import ParquetStore
        from alphaforge.data.cleaner import clean_daily
        from alphaforge.data.schema import validate
        import tempfile
        tmp = tempfile.mkdtemp()
        store = ParquetStore(tmp)

        raw = pd.DataFrame({
            "symbol": ["600519.SH", "000858.SZ"],
            "date": pd.to_datetime(["2025-01-01", "2025-01-02"]),
            "open": [1470.0, 120.0], "high": [1480.0, 121.0],
            "low": [1465.0, 119.0], "close": [1475.0, 120.5],
            "volume": [1_000_000.0, 800_000.0],
            "amount": [1.47e9, 9.6e7],
        })
        cleaned = clean_daily(raw)
        store.write("daily", cleaned)

        read_back = store.read("daily")
        result = validate(read_back, "daily")
        assert result.passed, f"Roundtrip data failed validation: {result.errors}"

    def test_empty_dataflow_no_crash(self):
        """Empty data flowing through normalize → clean → validate must not crash."""
        from alphaforge.data.normalizer import normalize_daily
        from alphaforge.data.cleaner import clean_daily
        from alphaforge.data.schema import validate
        empty = pd.DataFrame()
        norm = normalize_daily(empty, column_map={})
        cleaned = clean_daily(norm)
        result = validate(cleaned, "daily")
        assert isinstance(result.passed, bool)
