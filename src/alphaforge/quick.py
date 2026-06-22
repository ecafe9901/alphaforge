"""High-level Quick API — 三行代码完成完整回测流程。

自动处理数据下载、索引转换、列补齐、因子计算、策略构建和回测执行。

Examples:
    >>> from alphaforge.quick import QuickBacktest
    >>> qb = QuickBacktest(symbols=["600519.SH", "000858.SZ"],
    ...                    start="2025-01-01", end="2025-06-01")
    >>> result = qb.run(weight_scheme="equal")
    >>> result.summary()
"""

from __future__ import annotations

from typing import Any, Literal

import pandas as pd

from alphaforge.backtest.engine import BacktestEngine
from alphaforge.backtest.cost import AShareCostModel
from alphaforge.backtest.results import BacktestResult
from alphaforge.factors import FactorRegistry
from alphaforge.strategy.base import Strategy
from alphaforge.utils.logger import get_logger

logger = get_logger(__name__)


class TopSignalStrategy(Strategy):
    """策略：选择因子值最高的 top-K 只股票，等权持有。"""

    max_positions: int = 5
    _factor_name: str = "RSI_14"

    def generate_signals(
        self, data: pd.DataFrame, context: dict[str, Any] | None = None
    ) -> pd.Series:
        if self._factor_name in data.columns:
            return data[self._factor_name].fillna(0)
        return data.get("close", pd.Series(dtype=float, index=data.index))


def _prepare_data(
    symbols: list[str],
    start: str,
    end: str,
) -> pd.DataFrame:
    """下载数据并转换为 (date, symbol) 多级索引格式。"""
    from alphaforge.data.sources.akshare_adapter import AKShareAdapter

    adapter = AKShareAdapter()
    raw = adapter.get_daily(symbols=symbols, start=start, end=end)

    if raw.empty:
        msg = f"未获取到数据：symbols={symbols}, start={start}, end={end}"
        raise ValueError(msg)

    raw["date"] = pd.to_datetime(raw["date"])
    df = raw.set_index(["date", "symbol"]).sort_index()

    # 补充因子和回测所需列
    if "pct_chg" not in df.columns:
        df["pct_chg"] = df.groupby("symbol")["close"].pct_change() * 100

    # 用 DataFram 的列补齐缺失字段
    _ensure_columns(df, [
        "turnover_rate", "pe_ttm", "pb", "market_cap", "st_status",
    ])

    return df


def _ensure_columns(df: pd.DataFrame, cols: list[str]) -> None:
    """为缺失的列填充默认值。"""
    defaults = {
        "turnover_rate": 0.0,
        "pe_ttm": 0.0,
        "pb": 0.0,
        "market_cap": 1e10,
        "st_status": False,
    }
    for col in cols:
        if col not in df.columns:
            df[col] = defaults.get(col, 0.0)


class QuickBacktest:
    """一键回测 — 自动完成数据下载 → 因子计算 → 回测 → 指标。

    Parameters
    ----------
    symbols : list of str
        股票代码列表，如 ``["600519.SH", "000858.SZ"]``。
    start : str
        起始日期，如 ``"2025-01-01"``。
    end : str
        结束日期，如 ``"2025-06-01"``。
    factor : str, optional
        使用的因子名。默认 ``"RSI_14"``。
        设为 ``None`` 则使用收盘价作为信号。
    """

    def __init__(
        self,
        symbols: list[str],
        start: str,
        end: str,
        factor: str | None = "RSI_14",
    ) -> None:
        self.symbols = symbols
        self.start = start
        self.end = end
        self.factor = factor
        self._data: pd.DataFrame | None = None
        self._factors: pd.DataFrame | None = None

    def prepare(self) -> pd.DataFrame:
        """下载并准备好全量数据（含因子列）。可单独调用查看中间结果。

        Returns
        -------
        pd.DataFrame
            (date, symbol) 多级索引 DataFrame，包含 OHLCV + 因子列。
        """
        df = _prepare_data(self.symbols, self.start, self.end)
        self._data = df

        if self.factor:
            logger.info("计算因子", factor=self.factor)
            results = FactorRegistry.compute_all(
                df, factor_names=[self.factor] if self.factor else None
            )
            self._factors = results
            df = df.join(results)

        return df

    def run(
        self,
        max_positions: int = 5,
        weight_scheme: Literal[
            "equal", "signal_weighted", "volatility_weighted"
        ] = "equal",
        t_plus_1: bool = False,
        price_limit_check: bool = False,
        **kwargs: Any,
    ) -> BacktestResult:
        """执行完整回测流程。

        Parameters
        ----------
        max_positions : int
            最大持仓数。
        weight_scheme : str
            权重方案（equal / signal_weighted / volatility_weighted）。
        t_plus_1 : bool
            启用 T+1 交收限制。
        price_limit_check : bool
            启用涨跌停限制。
        **kwargs : Any
            传递给 :class:`VectorizedBacktest` 的额外参数。

        Returns
        -------
        BacktestResult
            包含收益、持仓、换手率、绩效指标的回测结果。
        """
        df = self.prepare()

        strategy = TopSignalStrategy()
        strategy.max_positions = max_positions
        if self.factor:
            strategy._factor_name = self.factor

        engine = BacktestEngine(cost_model=AShareCostModel())
        result = engine.run(
            strategy,
            df,
            weight_scheme=weight_scheme,
            t_plus_1=t_plus_1,
            price_limit_check=price_limit_check,
            **kwargs,
        )

        logger.info(
            "回测完成",
            sharpe=result.metrics.get("sharpe_ratio"),
            ret=result.metrics.get("cumulative_return"),
            dd=result.metrics.get("max_drawdown"),
        )

        return result
