"""Tests for the A-share transaction cost model.

Tester perspective: tests against public API only.
No knowledge of implementation internals.
"""

from __future__ import annotations

import pytest

from alphaforge.backtest.cost import AShareCostModel


class TestAShareCostModelContract:
    """Contract tests for AShareCostModel."""

    @pytest.fixture
    def model(self) -> AShareCostModel:
        return AShareCostModel()

    # ── calc_execution_price ──────────────────────────────────────────

    def test_calc_execution_price_buy_increases_price(self, model: AShareCostModel):
        """Buy execution price must be >= base price (slippage adds cost)."""
        result = model.calc_execution_price(price=100.0, is_buy=True)
        assert result >= 100.0

    def test_calc_execution_price_sell_decreases_price(self, model: AShareCostModel):
        """Sell execution price must be <= base price (slippage subtracts)."""
        result = model.calc_execution_price(price=100.0, is_buy=False)
        assert result <= 100.0

    def test_calc_execution_price_slippage_magnitude(self, model: AShareCostModel):
        """Difference from mid must equal slippage amount."""
        buy_result = model.calc_execution_price(price=100.0, is_buy=True)
        sell_result = model.calc_execution_price(price=100.0, is_buy=False)
        expected = 100.0 * model.slippage_rate
        assert abs(buy_result - 100.0 - expected) < 1e-10
        assert abs(100.0 - sell_result - expected) < 1e-10

    def test_calc_execution_price_zero_price(self, model: AShareCostModel):
        """Zero price must return 0 (no slippage on zero)."""
        assert model.calc_execution_price(price=0.0, is_buy=True) == 0.0
        assert model.calc_execution_price(price=0.0, is_buy=False) == 0.0

    def test_calc_execution_price_zero_slippage(self):
        """Zero slippage rate must return same price."""
        model = AShareCostModel(slippage_rate=0.0)
        assert model.calc_execution_price(100.0, is_buy=True) == 100.0
        assert model.calc_execution_price(100.0, is_buy=False) == 100.0

    # ── calc_trade_cost ───────────────────────────────────────────────

    def test_calc_trade_cost_buy_no_stamp_duty(self, model: AShareCostModel):
        """Buy trades must NOT include stamp duty."""
        cost = model.calc_trade_cost(price=100.0, shares=1000, is_buy=True)
        # Commission + transfer fee only (stamp duty = 0 for buy)
        turnover = 100.0 * 1000
        expected_min = turnover * model.commission_rate + turnover * model.transfer_fee_rate
        assert cost >= expected_min
        # Verify stamp duty is NOT included by checking upper bound
        stamp_duty = turnover * model.stamp_duty_rate
        assert cost <= expected_min + stamp_duty  # stamp duty would push it over

    def test_calc_trade_cost_sell_includes_stamp_duty(self, model: AShareCostModel):
        """Sell trades must include stamp duty."""
        cost = model.calc_trade_cost(price=100.0, shares=1000, is_buy=False)
        turnover = 100.0 * 1000
        commission = max(turnover * model.commission_rate, model.min_commission)
        stamp_duty = turnover * model.stamp_duty_rate
        transfer = turnover * model.transfer_fee_rate
        expected = commission + stamp_duty + transfer
        assert abs(cost - expected) < 1e-6

    def test_calc_trade_cost_min_commission(self, model: AShareCostModel):
        """Very small trade must enforce min_commission floor."""
        cost = model.calc_trade_cost(price=1.0, shares=100, is_buy=True)
        # turnover = 100, commission = max(100 * 0.00025, 5.0) = 5.0
        assert cost >= model.min_commission

    def test_calc_trade_cost_zero_shares(self, model: AShareCostModel):
        """Zero shares must return zero cost."""
        cost = model.calc_trade_cost(price=100.0, shares=0, is_buy=True)
        assert cost == 0.0

    def test_calc_trade_cost_negative_shares(self, model: AShareCostModel):
        """Negative shares must be handled same as positive (abs)."""
        cost_pos = model.calc_trade_cost(price=100.0, shares=1000, is_buy=True)
        cost_neg = model.calc_trade_cost(price=100.0, shares=-1000, is_buy=True)
        assert cost_pos == cost_neg

    # ── estimate_round_trip ────────────────────────────────────────────

    def test_estimate_round_trip_positive(self, model: AShareCostModel):
        """Round trip estimate must be positive and reasonable."""
        rate = model.estimate_round_trip(turnover_rmb=1_000_000)
        assert 0 < rate < 0.01  # less than 1% round-trip

    def test_estimate_round_trip_zero_turnover(self, model: AShareCostModel):
        """Zero turnover must return 0."""
        assert model.estimate_round_trip(0) == 0.0

    def test_estimate_round_trip_very_small(self, model: AShareCostModel):
        """Very small turnover — min_commission dominates, rate may be high."""
        rate = model.estimate_round_trip(turnover_rmb=100)
        # With min_commission=5 on each side, that's >= 10/100 = 10%
        assert rate > 0.05

    # ── total_cost_rate ────────────────────────────────────────────────

    def test_total_cost_rate(self, model: AShareCostModel):
        """One-way cost rate must be a reasonable small fraction."""
        rate = model.total_cost_rate()
        assert 0 < rate < 0.01

    # ── Custom config ──────────────────────────────────────────────────

    def test_custom_config(self):
        """Custom rates must be respected."""
        model = AShareCostModel(
            commission_rate=0.001,
            stamp_duty_rate=0.001,
            slippage_rate=0.002,
        )
        buy_price = model.calc_execution_price(100.0, is_buy=True)
        assert abs(buy_price - 100.2) < 1e-10

        cost = model.calc_trade_cost(price=100.0, shares=1000, is_buy=False)
        turnover = 100.0 * 1000
        expected = max(turnover * 0.001, 5.0) + turnover * 0.001 + turnover * 0.00001
        assert abs(cost - expected) < 1e-6
