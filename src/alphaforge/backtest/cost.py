"""A-share transaction cost model.

Separates slippage (price impact) from explicit transaction costs.
Explicit costs: commission (min 5 RMB), stamp duty (sell side 0.05%),
transfer fee (CSDC, both sides).

Stamp duty rate of 0.05% reflects the August 2024 reduction.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class AShareCostModel:
    """Transaction cost model specific to the A-share market.

    Includes commission (with 5 RMB minimum), stamp duty (sell side),
    transfer fee (CSDC), and configurable slippage.

    Slippage is modeled as a price impact via ``calc_execution_price()``,
    separate from the explicit transaction costs in ``calc_trade_cost()``.
    """

    commission_rate: float = 0.00025
    min_commission: float = 5.0
    stamp_duty_rate: float = 0.0005
    transfer_fee_rate: float = 0.00001
    slippage_rate: float = 0.001

    def calc_execution_price(self, price: float, is_buy: bool) -> float:
        """Apply slippage to get the estimated execution price.

        For buys, slippage increases the price (chasing the ask).
        For sells, slippage decreases the price (hitting the bid).

        Args:
            price: Mid or last-traded price.
            is_buy: True for buy orders, False for sell orders.

        Returns:
            Estimated execution price after slippage.
        """
        slippage = price * self.slippage_rate
        return price + slippage if is_buy else price - slippage

    def calc_trade_cost(self, price: float, shares: int, is_buy: bool) -> float:
        """Calculate explicit transaction costs for a single trade.

        Does NOT include slippage — slippage is modeled separately via
        :meth:`calc_execution_price`.

        Args:
            price: Execution price per share.
            shares: Number of shares (sign ignored).
            is_buy: True for buy, False for sell.

        Returns:
            Total explicit transaction cost in RMB.
        """
        turnover = price * abs(shares)
        if turnover <= 0:
            return 0.0
        commission = max(turnover * self.commission_rate, self.min_commission)
        stamp_duty = turnover * self.stamp_duty_rate if not is_buy else 0.0
        transfer_fee = turnover * self.transfer_fee_rate
        return commission + stamp_duty + transfer_fee

    def estimate_round_trip(self, turnover_rmb: float) -> float:
        """Estimate round-trip cost (buy + sell) for a given turnover.

        Includes explicit costs only.  Slippage should be added separately
        as a price impact estimate.

        Args:
            turnover_rmb: Total traded value.

        Returns:
            Estimated total cost as a fraction of turnover.
        """
        if turnover_rmb <= 0:
            return 0.0
        buy_cost = max(turnover_rmb * self.commission_rate, self.min_commission)
        sell_cost = (
            max(turnover_rmb * self.commission_rate, self.min_commission)
            + turnover_rmb * self.stamp_duty_rate
        )
        transfer = turnover_rmb * self.transfer_fee_rate * 2
        return (buy_cost + sell_cost + transfer) / turnover_rmb

    def total_cost_rate(self) -> float:
        """Estimated one-way explicit cost rate (as fraction of turnover).

        Useful for quick approximate cost deductions in vectorised backtests.

        Note: stamp duty is divided by 2 because it applies only on sell side.
        This approximation assumes balanced buy/sell turnover.  For strategies
        with asymmetric turnover (mostly buying or mostly selling), the actual
        cost will differ systematically.
        """
        return self.commission_rate + self.transfer_fee_rate + self.stamp_duty_rate / 2
