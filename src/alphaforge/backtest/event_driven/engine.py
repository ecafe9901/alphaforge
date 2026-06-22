"""Event-driven backtesting engine — bar-by-bar simulation.

Order types, portfolio tracking, and daily simulation loop.
Phase 3 provides a basic version: full-fill for market orders,
volume-likelihood fill for larger orders, T+1 settlement,
and price-limit checks.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

import pandas as pd

from alphaforge.backtest.cost import AShareCostModel
from alphaforge.backtest.results import BacktestResult
from alphaforge.strategy.base import Strategy
from alphaforge.utils.logger import get_logger

logger = get_logger(__name__)


# ── Order types ──────────────────────────────────────────────────────


@dataclass
class Order:
    """A single trade order."""

    symbol: str
    side: Literal["buy", "sell"]
    quantity: int
    order_type: Literal["market", "limit"] = "market"
    price: float | None = None
    status: Literal["pending", "filled", "partial", "cancelled"] = "pending"
    filled_quantity: int = 0
    avg_fill_price: float = 0.0


# ── Portfolio management ─────────────────────────────────────────────


@dataclass
class Position:
    """A single stock position."""

    symbol: str
    quantity: int = 0
    avg_cost: float = 0.0
    locked_quantity: int = 0  # T+1: bought today, cannot sell today


class Portfolio:
    """Tracks cash, positions, and equity over time."""

    def __init__(self, initial_capital: float = 1_000_000.0) -> None:
        self.initial_capital = initial_capital
        self.cash = initial_capital
        self.positions: dict[str, Position] = {}
        self.equity_history: list[dict[str, Any]] = []
        # Cost model reference for recalculating costs on partial fills
        self._cost_model: AShareCostModel | None = None

    def set_cost_model(self, cm: AShareCostModel) -> None:
        self._cost_model = cm

    @property
    def total_equity(self) -> float:
        """Current total equity = cash + positions at cost (fallback).

        For market-value valuation use :meth:`valuation_with_prices`.
        """
        return self.cash + sum(p.quantity * p.avg_cost for p in self.positions.values())

    def valuation_with_prices(self, prices: dict[str, float]) -> float:
        """Total equity with positions valued at current market prices."""
        return self.cash + sum(
            p.quantity * prices.get(p.symbol, p.avg_cost)
            for p in self.positions.values()
        )

    def get_position(self, symbol: str) -> Position:
        """Get or create a position for the given symbol."""
        if symbol not in self.positions:
            self.positions[symbol] = Position(symbol=symbol)
        return self.positions[symbol]

    def can_sell(self, symbol: str, quantity: int) -> bool:
        """Check if quantity is sellable considering T+1 locks."""
        pos = self.get_position(symbol)
        return quantity <= (pos.quantity - pos.locked_quantity)

    def buy(self, symbol: str, price: float, quantity: int, cost: float) -> None:
        """Execute a buy — deduct cash, create/increase position."""
        turnover = price * quantity
        if turnover + cost > self.cash:
            # Partial fill: buy as many shares as cash allows
            max_shares = int((self.cash - cost) / price)
            quantity = max(0, max_shares)
            if quantity == 0:
                return
            turnover = price * quantity
            # Recalculate cost for reduced quantity
            if self._cost_model is not None:
                cost = self._cost_model.calc_trade_cost(price, quantity, is_buy=True)

        pos = self.get_position(symbol)
        total_cost = pos.avg_cost * pos.quantity + turnover
        pos.quantity += quantity
        pos.avg_cost = total_cost / pos.quantity if pos.quantity > 0 else 0.0
        # Lock newly bought shares for T+1
        pos.locked_quantity += quantity
        self.cash -= turnover + cost

    def sell(self, symbol: str, price: float, quantity: int, cost: float) -> None:
        """Execute a sell — add cash, reduce/remove position."""
        pos = self.get_position(symbol)
        sellable = min(quantity, pos.quantity - pos.locked_quantity)
        if sellable <= 0:
            return

        turnover = price * sellable
        pos.quantity -= sellable
        if pos.quantity <= 0:
            del self.positions[symbol]
        self.cash += turnover - cost

    def unlock_positions(self) -> None:
        """At end of day, unlock today's locked shares for tomorrow."""
        for pos in self.positions.values():
            pos.locked_quantity = 0

    def record_equity(self, date: pd.Timestamp, prices: dict[str, float]) -> None:
        """Record daily equity for the equity curve."""
        market_value = sum(
            pos.quantity * prices.get(pos.symbol, pos.avg_cost)
            for pos in self.positions.values()
        )
        self.equity_history.append({
            "date": date,
            "cash": self.cash,
            "market_value": market_value,
            "total_equity": self.cash + market_value,
        })


# ── Event-driven engine ──────────────────────────────────────────────


class EventDrivenBacktest:
    """Bar-by-bar backtest simulation.

    Iterates over each trading day, calling the strategy for signals,
    executing orders, and recording portfolio state.

    Parameters
    ----------
    cost_model : AShareCostModel, optional
        Transaction cost model.
    initial_capital : float
        Starting cash.
    t_plus_1 : bool
        Enforce T+1 settlement.
    price_limit_check : bool
        Block trades on limit-hit stocks.
    fill_model : str
        ``"full"`` = always fill (basic).  ``"volume_likelihood"`` =
        fill probability proportional to order size vs daily volume.
    """

    def __init__(
        self,
        cost_model: AShareCostModel | None = None,
        initial_capital: float = 1_000_000.0,
        t_plus_1: bool = True,
        price_limit_check: bool = True,
        fill_model: str = "full",
    ) -> None:
        self._cost_model = cost_model or AShareCostModel()
        self._initial_capital = initial_capital
        self._t_plus_1 = t_plus_1
        self._price_limit_check = price_limit_check
        self._fill_model = fill_model

    def run(
        self,
        strategy: Strategy,
        data: pd.DataFrame,
    ) -> BacktestResult:
        """Execute bar-by-bar backtest.

        Args:
            strategy: Strategy instance.
            data: Multi-index (date, symbol) DataFrame with at minimum
                ``open``, ``high``, ``low``, ``close``, ``volume``.

        Returns:
            BacktestResult with returns, positions, and trade diary.
        """
        logger.info(
            "running event-driven backtest",
            strategy=strategy.__class__.__name__,
            rows=len(data),
        )

        if data.empty or "close" not in data.columns:
            return BacktestResult(
                returns=pd.Series(dtype=float),
                positions=pd.DataFrame(),
                turnover=pd.Series(dtype=float),
                metrics={},
            )

        portfolio = Portfolio(self._initial_capital)
        portfolio.set_cost_model(self._cost_model)
        dates = sorted(data.index.get_level_values("date").unique())
        symbols = data.index.get_level_values("symbol").unique()
        trade_log: list[dict[str, Any]] = []
        daily_returns: list[float] = []
        daily_positions: list[pd.Series] = []
        prev_equity = float(self._initial_capital)

        for date in dates:
            day_data = data.loc[date]
            prices = day_data["close"].to_dict() if "close" in day_data.columns else {}

            # Get signals from strategy
            signals = strategy.generate_signals(day_data)
            if signals is None or signals.empty:
                signals = pd.Series(0.0, index=symbols)

            # Determine target positions from signals
            k = strategy.max_positions
            valid = signals.notna()
            if valid.any():
                ranks = signals[valid].rank(ascending=False)
                target = signals.where(ranks <= k, 0.0).fillna(0.0)
                target_weight = target / target.sum() if target.sum() > 0 else target
            else:
                target_weight = pd.Series(0.0, index=symbols)

            # Current portfolio weights
            port_value = portfolio.valuation_with_prices(prices)
            current_weight = pd.Series(0.0, index=symbols)
            for sym in symbols:
                pos = portfolio.get_position(sym)
                mkt_val = pos.quantity * prices.get(sym, 0.0)
                current_weight[sym] = mkt_val / port_value if port_value > 0 else 0.0

            # Generate orders to reconcile current → target
            weight_diff = target_weight - current_weight

            for sym in symbols:
                diff = weight_diff.get(sym, 0.0)
                if abs(diff) < 1e-6:
                    continue

                price = prices.get(sym, 0.0)
                if price <= 0:
                    continue

                # Price limit check
                if self._price_limit_check:
                    ls_col = "limit_status"
                    limit_status = day_data.loc[sym, ls_col] if ls_col in day_data.columns else 0
                    if (diff > 0 and limit_status == 1) or (diff < 0 and limit_status == -1):
                        side = "buy" if diff > 0 else "sell"
                        logger.debug("blocked by price limit", symbol=sym, side=side)
                        continue

                # T+1 check for sells
                if diff < 0 and self._t_plus_1:
                    pos = portfolio.get_position(sym)
                    if pos.locked_quantity > 0:
                        # Can only sell unlocked portion
                        sellable = pos.quantity - pos.locked_quantity
                        if sellable <= 0:
                            continue
                        diff = max(diff, -sellable * price / port_value if port_value > 0 else diff)

                # Convert weight diff to shares
                target_turnover = abs(diff) * port_value
                shares = int(target_turnover / price)

                if shares <= 0:
                    continue

                # Fill model
                if self._fill_model == "volume_likelihood":
                    daily_vol = day_data.loc[sym, "volume"] if "volume" in day_data.columns else 1e6
                    tp = shares * price
                    fill_rate = min(1.0, daily_vol / tp) if tp > 0 else 1.0
                    shares = int(shares * fill_rate)
                    if shares <= 0:
                        continue

                is_buy = diff > 0
                execution_price = self._cost_model.calc_execution_price(price, is_buy=is_buy)
                cost = self._cost_model.calc_trade_cost(execution_price, shares, is_buy=is_buy)

                # Execute
                if is_buy:
                    portfolio.buy(sym, execution_price, shares, cost)
                else:
                    portfolio.sell(sym, execution_price, shares, cost)

                trade_log.append({
                    "date": date,
                    "symbol": sym,
                    "side": "buy" if is_buy else "sell",
                    "price": execution_price,
                    "shares": shares,
                    "cost": cost,
                })

            # Record daily state
            portfolio.record_equity(date, prices)
            current_equity = portfolio.equity_history[-1]["total_equity"]
            daily_ret = (current_equity / prev_equity - 1) if prev_equity > 0 else 0.0
            daily_returns.append(daily_ret)
            prev_equity = current_equity

            # Position weights for this date
            pos_series = pd.Series(0.0, index=symbols)
            for sym in symbols:
                pos = portfolio.get_position(sym)
                mkt_val = pos.quantity * prices.get(sym, 0.0)
                pos_series[sym] = mkt_val / current_equity if current_equity > 0 else 0.0
            daily_positions.append(pos_series)

            # Unlock T+1 shares at end of day
            if self._t_plus_1:
                portfolio.unlock_positions()

        # Build result
        index = pd.DatetimeIndex(dates)
        returns = pd.Series(daily_returns, index=index, name="returns")
        positions_df = pd.DataFrame(daily_positions, index=index)
        turnover = positions_df.diff().abs().sum(axis=1)
        trades_df = pd.DataFrame(trade_log) if trade_log else pd.DataFrame()

        return BacktestResult(
            returns=returns,
            positions=positions_df,
            turnover=turnover,
            metrics={},
            trades=trades_df,
        )
