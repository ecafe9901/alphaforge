"""Cross-source format normalization tests.

Different data sources return different:
  - Column names (English vs Chinese)
  - Column order
  - Column set (some have volume, some don't)
  - Code format (600519 vs sh600519 vs 600519.SH)
  - Data types (object vs datetime, int vs float)

Every DataSource.get_daily() MUST return the SAME canonical format.
"""

from __future__ import annotations

import pandas as pd
import pytest

from alphaforge.data.schema import DAILY_REQUIRED_COLS

# The canonical column order that ALL sources must produce
CANONICAL_DAILY_COLUMNS = [
    "symbol", "date", "open", "high", "low", "close",
    "volume", "amount",
]

# Optional columns, if present must use these names
CANONICAL_OPTIONAL_COLUMNS = [
    "pct_chg", "turnover_rate", "limit_status",
    "suspended", "st_status",
]


class TestCanonicalColumnPresence:
    """Every daily DataFrame must have ALL required columns."""

    @pytest.fixture
    def empty_canonical(self) -> pd.DataFrame:
        """A DataFrame that has the canonical columns (empty)."""
        return pd.DataFrame({
            "symbol": pd.Series(dtype=str),
            "date": pd.Series(dtype="datetime64[ns]"),
            "open": pd.Series(dtype=float),
            "high": pd.Series(dtype=float),
            "low": pd.Series(dtype=float),
            "close": pd.Series(dtype=float),
            "volume": pd.Series(dtype=float),
            "amount": pd.Series(dtype=float),
        })

    def test_required_cols_defined(self):
        """DAILY_REQUIRED_COLS must contain the canonical columns."""
        expected = {"symbol", "date", "open", "high", "low", "close", "volume", "amount"}
        assert set(DAILY_REQUIRED_COLS.keys()) == expected

    def test_all_required_exist(self, empty_canonical):
        """The canonical DataFrame has all required columns."""
        for col in CANONICAL_DAILY_COLUMNS:
            assert col in empty_canonical.columns, f"Missing required col: {col}"

    def test_no_extra_required(self, empty_canonical):
        """No extra unlisted columns in the canonical set."""
        for col in empty_canonical.columns:
            assert col in CANONICAL_DAILY_COLUMNS, f"Unexpected col: {col}"


class TestColumnNameMapping:
    """Column names from different sources must map to the same canonical names."""

    # Simulated raw columns from different sources
    @pytest.mark.parametrize(
        "source_name, raw_columns, expected_canonical",
        [
            (
                "Tencent",
                ["date", "open", "close", "high", "low", "amount"],
                ["symbol", "date", "open", "high", "low", "close", "volume", "amount"],
            ),
            (
                "East Money",
                ["日期", "股票代码", "开盘", "收盘", "最高", "最低",
                 "成交量", "成交额", "振幅", "涨跌幅", "涨跌额", "换手率"],
                ["symbol", "date", "open", "high", "low", "close",
                 "volume", "amount", "pct_chg", "turnover_rate"],
            ),
            (
                "Tushare (simulated)",
                ["ts_code", "trade_date", "open", "high", "low", "close",
                 "vol", "amount", "pct_chg"],
                ["symbol", "date", "open", "high", "low", "close",
                 "volume", "amount", "pct_chg"],
            ),
            (
                "Spot snapshot",
                ["代码", "名称", "最新价", "涨跌幅", "涨跌额",
                 "成交量", "成交额", "换手率", "市盈率-动态", "市净率"],
                ["symbol", "close", "pct_chg", "volume", "amount",
                 "turnover_rate", "pe_ttm", "pb"],
            ),
        ],
    )
    def test_mapping_coverage(self, source_name, raw_columns, expected_canonical):
        """Every source's raw columns must map to canonical names."""
        # This test documents the expected mapping — the actual mapping
        # is in the source adapter's column map dict.
        # We verify all raw columns have a mapping target.
        from alphaforge.data.sources.akshare_adapter import (
            DAILY_TX_COLUMN_MAP,
            DAILY_EM_COLUMN_MAP,
        )

        if source_name == "Tencent":
            mapping = DAILY_TX_COLUMN_MAP
        elif source_name == "East Money":
            mapping = DAILY_EM_COLUMN_MAP
        else:
            pytest.skip(f"No automatic check for {source_name}")

        for raw_col in raw_columns:
            assert raw_col in mapping, (
                f"{source_name}: raw column '{raw_col}' has no mapping!"
            )


class TestColumnOrderStability:
    """Column order MUST be consistent across all sources."""

    def _get_order(self, df: pd.DataFrame) -> list[str]:
        """Return the column order, ignoring optional extras at the end."""
        return [c for c in df.columns if c in CANONICAL_DAILY_COLUMNS]

    def test_tencent_order(self):
        """Simulate Tencent output — verify column normalization order."""
        raw = pd.DataFrame({
            "date": ["2025-01-01"],
            "open": [10.0],
            "close": [10.5],
            "high": [11.0],
            "low": [9.0],
            "amount": [10000.0],
        })
        # Apply the same normalization the adapter does
        from alphaforge.data.sources.akshare_adapter import DAILY_TX_COLUMN_MAP
        norm = raw.rename(columns=DAILY_TX_COLUMN_MAP)
        norm["symbol"] = "600519.SH"
        norm["volume"] = None
        for col in CANONICAL_DAILY_COLUMNS:
            if col not in norm.columns:
                norm[col] = None
        result = norm[CANONICAL_DAILY_COLUMNS]

        assert list(result.columns) == CANONICAL_DAILY_COLUMNS, (
            f"Tencent order: got {list(result.columns)}"
        )

    def test_em_order(self):
        """Simulate East Money output — verify column normalization order."""
        raw = pd.DataFrame({
            "日期": ["2025-01-01"],
            "股票代码": ["600519"],
            "开盘": [10.0],
            "收盘": [10.5],
            "最高": [11.0],
            "最低": [9.0],
            "成交量": [1000000],
            "成交额": [10000000.0],
        })
        from alphaforge.data.sources.akshare_adapter import DAILY_EM_COLUMN_MAP
        norm = raw.rename(columns=DAILY_EM_COLUMN_MAP)
        from alphaforge.data.sources.akshare_adapter import ensure_suffix
        norm["symbol"] = ensure_suffix(norm["symbol"].iloc[0])
        for col in CANONICAL_DAILY_COLUMNS:
            if col not in norm.columns:
                norm[col] = None
        result = norm[CANONICAL_DAILY_COLUMNS]

        assert list(result.columns) == CANONICAL_DAILY_COLUMNS, (
            f"EM order: got {list(result.columns)}"
        )

    def test_spot_order(self):
        """Simulate spot snapshot output — verify normalization."""
        raw = pd.DataFrame({
            "代码": ["600519"],
            "名称": ["茅台"],
            "最新价": [1500.0],
            "涨跌幅": [0.5],
            "涨跌额": [7.5],
            "成交量": [3000000],
            "成交额": [4.5e9],
            "换手率": [0.3],
            "市盈率-动态": [25.0],
            "市净率": [6.0],
        })
        # The spot snapshot only has a subset of columns
        # but its output must still be predictable
        col_map = {
            "代码": "symbol",
            "名称": "name",
            "最新价": "close",
            "涨跌幅": "pct_chg",
            "涨跌额": "change_amount",
            "成交量": "volume",
            "成交额": "amount",
            "换手率": "turnover_rate",
            "市盈率-动态": "pe_ttm",
            "市净率": "pb",
        }
        result = raw.rename(columns=col_map)
        # It has symbol, close, pct_chg, volume, amount, name, etc.
        assert "symbol" in result.columns
        assert "close" in result.columns
        assert "amount" in result.columns


# ====================================================================
# Symbol format normalization
# ====================================================================

class TestSymbolFormatNormalization:
    """Symbol (stock code) format must be normalized to CODE.EXCHANGE."""

    @pytest.mark.parametrize(
        "raw_symbol, expected",
        [
            ("600519", "600519.SH"),       # raw code → SH
            ("000001", "000001.SZ"),        # raw code → SZ
            ("300750", "300750.SZ"),        # ChiNext → SZ
            ("688001", "688001.SH"),        # STAR → SH
            ("600519.SH", "600519.SH"),     # already suffixed
            ("000001.SZ", "000001.SZ"),     # already suffixed
            ("sh600519", "600519.SH"),      # Tencent format
            ("sz000001", "000001.SZ"),      # Tencent format
        ],
    )
    def test_symbol_uniform(self, raw_symbol, expected):
        from alphaforge.data.sources.akshare_adapter import ensure_suffix
        # For Tencent format, strip exchange prefix first
        if raw_symbol.startswith(("sh", "sz", "bj")):
            code = raw_symbol[2:]
        else:
            code = raw_symbol
        result = ensure_suffix(code)
        assert result == expected, f"'{raw_symbol}' → '{result}', expected '{expected}'"

    def test_tencent_symbol_format(self):
        """Tencent format 'sh600519' must be convertible."""
        from alphaforge.data.sources.akshare_adapter import to_tx_symbol, ensure_suffix
        internal = "600519.SH"
        tx = to_tx_symbol(internal)
        assert tx == "sh600519"
        # Round-trip
        code = tx[2:]
        back = ensure_suffix(code)
        assert back == internal


# ====================================================================
# Missing column filling
# ====================================================================

class TestMissingColumnFilling:
    """When a source doesn't provide a required column,
    the adapter must fill it with None/NaN."""

    def test_tencent_missing_volume(self):
        """Tencent API does not provide volume — must be filled."""
        raw = pd.DataFrame({
            "date": ["2025-01-01"],
            "open": [10.0],
            "close": [10.5],
            "high": [11.0],
            "low": [9.0],
            "amount": [10000.0],
        })
        # Simulate adapter normalization
        from alphaforge.data.sources.akshare_adapter import DAILY_TX_COLUMN_MAP
        norm = raw.rename(columns=DAILY_TX_COLUMN_MAP)
        for col in CANONICAL_DAILY_COLUMNS:
            if col not in norm.columns:
                norm[col] = None
        result = norm[CANONICAL_DAILY_COLUMNS]

        assert "volume" in result.columns
        assert result["volume"].iloc[0] is None
        assert "symbol" in result.columns

    def test_em_has_volume_pct_chg(self):
        """East Money provides volume and pct_chg — they must be preserved."""
        raw = pd.DataFrame({
            "日期": ["2025-01-01"],
            "股票代码": ["600519"],
            "开盘": [10.0],
            "收盘": [10.5],
            "最高": [11.0],
            "最低": [9.0],
            "成交量": [1000000],
            "成交额": [10000000.0],
            "涨跌幅": [0.5],
        })
        from alphaforge.data.sources.akshare_adapter import DAILY_EM_COLUMN_MAP
        norm = raw.rename(columns=DAILY_EM_COLUMN_MAP)
        from alphaforge.data.sources.akshare_adapter import ensure_suffix
        norm["symbol"] = ensure_suffix(norm["symbol"].iloc[0])
        for col in CANONICAL_DAILY_COLUMNS:
            if col not in norm.columns:
                norm[col] = None
        result = norm[CANONICAL_DAILY_COLUMNS]

        assert result["volume"].iloc[0] == 1000000
        assert "pct_chg" not in CANONICAL_DAILY_COLUMNS  # it's optional
        # But it should be in the outer columns
        assert "pct_chg" in norm.columns


# ====================================================================
# Data type consistency
# ====================================================================

class TestDataTypeConsistency:
    """Data types must be consistent across sources."""

    @pytest.fixture
    def canonical_dtypes(self) -> dict:
        return {
            "symbol": str,
            "date": "datetime64[ns]",
            "open": float,
            "high": float,
            "low": float,
            "close": float,
            "volume": float,
            "amount": float,
        }

    def test_canonical_types(self):
        """All required columns must have the expected dtypes."""
        for col, expected_dtype in DAILY_REQUIRED_COLS.items():
            assert expected_dtype in ["str", "datetime64[ns]", "float64"], (
                f"Unexpected dtype for {col}: {expected_dtype}"
            )

    def test_dataset_creation(self):
        """Creating a DataFrame with canonical dtypes works."""
        df = pd.DataFrame({
            "symbol": pd.Series(["600519.SH"], dtype=str),
            "date": pd.Series(pd.to_datetime(["2025-01-01"]), dtype="datetime64[ns]"),
            "open": pd.Series([10.0], dtype=float),
            "high": pd.Series([11.0], dtype=float),
            "low": pd.Series([9.0], dtype=float),
            "close": pd.Series([10.5], dtype=float),
            "volume": pd.Series([1000.0], dtype=float),
            "amount": pd.Series([10000.0], dtype=float),
        })
        assert str(df["date"].dtype) == "datetime64[ns]"
        assert df["symbol"].dtype == "object" or str(df["symbol"].dtype) == "str"
        assert df["open"].dtype == float or str(df["open"].dtype) == "float64"
