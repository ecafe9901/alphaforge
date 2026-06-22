"""Tests for the event-driven backtesting engine."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alphaforge.backtest.cost import AShareCostModel
from alphaforge.backtest.event_driven.engine import (
    EventDrivenBacktest,
    Order,
    Portfolio,
    Position,
)
from alphaforge.backtest.results import BacktestResult
from alphaforge.strategy.base import Strategy


class SimpleStrategy(Strategy):
    """Strategy that always picks the highest-priced stocks."""
    max_positions: int = 3

    def generate_signals(self, data: pd.DataFrame, **kwargs) -> pd.Series:
        return data["close"] if "close" in data.columns else pd.Series(dtype=float)


@pytest.fixture
def backtest_data() -> pd.DataFrame:
    """5 symbols, 30 trading days for event-driven tests."""
    np.random.seed(42)
    dates = pd.date_range("2025-01-01", periods=30, freq="B")
    symbols = ["600519.SH", "000858.SZ", "002415.SZ", "601318.SH", "000333.SZ"]
    records = []
    prices = {sym: float(np.random.uniform(20, 80)) for sym in symbols}
    for d in dates:
        for sym in symbols:
            vol = np.random.normal(0, 0.02)
            prices[sym] = prices[sym] * (1 + vol)
            records.append({
                "symbol": sym, "date": d,
                "open": prices[sym] * 0.99, "high": prices[sym] * 1.01,
                "low": prices[sym] * 0.99, "close": prices[sym],
                "volume": np.random.randint(1e5, 1e7),
                "limit_status": 0,
                "st_status": False,
            })
    return pd.DataFrame(records).set_index(["date", "symbol"])


class TestPortfolio:
    """Tests for Portfolio."""

    def test_initial_state(self):
        p = Portfolio(initial_capital=500_000)
        assert p.cash == 500_000
        assert p.total_equity == 500_000

    def test_buy_reduces_cash(self):
        p = Portfolio(initial_capital=1_000_000)
        p.buy("600519.SH", price=100.0, quantity=1000, cost=5.0)
        assert p.cash < 1_000_000
        assert "600519.SH" in p.positions

    def test_sell_increases_cash(self):
        p = Portfolio(initial_capital=1_000_000)
        p.buy("600519.SH", price=100.0, quantity=1000, cost=5.0)
        cash_after_buy = p.cash
        # Unlock
        p.unlock_positions()
        p.sell("600519.SH", price=105.0, quantity=500, cost=3.0)
        assert p.cash > cash_after_buy

    def test_can_sell_locked_shares(self):
        p = Portfolio(initial_capital=1_000_000)
        p.buy("600519.SH", price=100.0, quantity=1000, cost=5.0)
        # Locked: cannot sell
        assert not p.can_sell("600519.SH", 500)
        # After unlock: can sell
        p.unlock_positions()
        assert p.can_sell("600519.SH", 500)

    def test_buy_exceeds_cash_partial_fill(self):
        p = Portfolio(initial_capital=10_000)
        p.buy("600519.SH", price=100.0, quantity=1000, cost=500.0)
        # Should partially fill within available cash
        assert p.cash == 0.0  # spent all cash

    def test_sell_nonexistent_position(self):
        p = Portfolio(initial_capital=1_000_000)
        p.sell("NONEXISTENT", price=100.0, quantity=100, cost=0.0)  # no crash
        assert p.cash == 1_000_000

    def test_equity_history_recorded(self):
        p = Portfolio(initial_capital=1_000_000)
        p.record_equity(pd.Timestamp("2025-01-01"), {})
        assert len(p.equity_history) == 1
        assert p.equity_history[0]["total_equity"] == 1_000_000


class TestOrder:
    """Tests for Order dataclass."""

    def test_default_status(self):
        o = Order(symbol="600519.SH", side="buy", quantity=1000)
        assert o.status == "pending"
        assert o.filled_quantity == 0

    def test_limit_order(self):
        o = Order(symbol="600519.SH", side="sell", quantity=500, order_type="limit", price=105.0)
        assert o.order_type == "limit"
        assert o.price == 105.0


class TestEventDrivenBacktestContract:
    """Contract tests for EventDrivenBacktest."""

    def test_run_returns_backtestresult(self, backtest_data):
        ed = EventDrivenBacktest(t_plus_1=False, price_limit_check=False)
        result = ed.run(SimpleStrategy(), backtest_data)
        assert isinstance(result, BacktestResult)

    def test_run_has_returns(self, backtest_data):
        ed = EventDrivenBacktest(t_plus_1=False, price_limit_check=False)
        result = ed.run(SimpleStrategy(), backtest_data)
        if not result.returns.empty:
            assert "returns" in result.returns.name or result.returns.name == "returns"

    def test_run_has_positions(self, backtest_data):
        ed = EventDrivenBacktest(t_plus_1=False, price_limit_check=False)
        result = ed.run(SimpleStrategy(), backtest_data)
        assert isinstance(result.positions, pd.DataFrame)
        assert result.positions.shape[1] == 5

    def test_run_has_trades(self, backtest_data):
        ed = EventDrivenBacktest(t_plus_1=False, price_limit_check=False)
        result = ed.run(SimpleStrategy(), backtest_data)
        # Should have some trades
        assert isinstance(result.trades, pd.DataFrame)

    def test_empty_data(self):
        ed = EventDrivenBacktest()
        result = ed.run(SimpleStrategy(), pd.DataFrame())
        assert isinstance(result, BacktestResult)

    def test_t_plus_1_enabled(self, backtest_data):
        ed = EventDrivenBacktest(t_plus_1=True, price_limit_check=False)
        result = ed.run(SimpleStrategy(), backtest_data)
        assert isinstance(result, BacktestResult)

    def test_price_limit_check(self, backtest_data):
        ed = EventDrivenBacktest(t_plus_1=False, price_limit_check=True)
        result = ed.run(SimpleStrategy(), backtest_data)
        assert isinstance(result, BacktestResult)

    def test_custom_cost_model(self, backtest_data):
        cm = AShareCostModel(commission_rate=0.001)
        ed = EventDrivenBacktest(cost_model=cm, t_plus_1=False, price_limit_check=False)
        result = ed.run(SimpleStrategy(), backtest_data)
        assert isinstance(result, BacktestResult)

    def test_turnover_non_negative(self, backtest_data):
        ed = EventDrivenBacktest(t_plus_1=False, price_limit_check=False)
        result = ed.run(SimpleStrategy(), backtest_data)
        to = result.turnover.dropna()
        if len(to) > 0:
            assert (to >= 0).all()

    def test_volume_likelihood_fill(self, backtest_data):
        ed = EventDrivenBacktest(
            t_plus_1=False, price_limit_check=False, fill_model="volume_likelihood",
        )
        result = ed.run(SimpleStrategy(), backtest_data)
        assert isinstance(result, BacktestResult)
