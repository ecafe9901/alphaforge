"""Tests for the FastAPI API layer using TestClient."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from alphaforge.api.main import create_app


@pytest.fixture
def app() -> FastAPI:
    return create_app()


@pytest.fixture
def client(app: FastAPI) -> TestClient:
    return TestClient(app)


@pytest.fixture(autouse=True)
def cleanup(client: TestClient):
    """Ensure test isolation — reset shared in-memory state."""
    yield
    # Clean module-level state from routers
    from alphaforge.api.routers.strategies import _strategies
    from alphaforge.api.routers.backtests import _results
    _strategies.clear()
    _results.clear()


class TestHealth:
    """Tests for the health check endpoint."""

    def test_health_returns_ok(self, client: TestClient):
        resp = client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert "version" in data

    def test_health_returns_json(self, client: TestClient):
        resp = client.get("/health")
        assert resp.headers["content-type"].startswith("application/json")


class TestDataRouter:
    """Tests for /api/v1/data endpoints."""

    def test_status_returns_ok(self, client: TestClient):
        resp = client.get("/api/v1/data/status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"

    def test_download_accepts_post(self, client: TestClient):
        resp = client.post("/api/v1/data/download", json={"symbols": ["600519.SH"]})
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"

    def test_symbols_returns_list(self, client: TestClient):
        resp = client.get("/api/v1/data/symbols")
        assert resp.status_code == 200
        data = resp.json()
        assert "symbols" in data
        assert "count" in data


class TestFactorsRouter:
    """Tests for /api/v1/factors endpoints."""

    def test_list_factors(self, client: TestClient):
        resp = client.get("/api/v1/factors")
        assert resp.status_code == 200
        data = resp.json()
        assert "factors" in data
        assert data["count"] >= 20  # at least 20 registered factors

    def test_list_factors_with_category(self, client: TestClient):
        resp = client.get("/api/v1/factors?category=technical")
        assert resp.status_code == 200
        data = resp.json()
        for f in data["factors"]:
            assert f["category"] == "technical"

    def test_get_factor_detail(self, client: TestClient):
        resp = client.get("/api/v1/factors/RSI_14")
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "RSI_14"
        assert "requires" in data
        assert "params" in data

    def test_get_nonexistent_factor(self, client: TestClient):
        resp = client.get("/api/v1/factors/NONEXISTENT")
        assert resp.status_code == 404

    def test_compute_factor_validates(self, client: TestClient):
        resp = client.post("/api/v1/factors/SMA_20/compute", json={"universe": [], "start": "", "end": ""})
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["factor"] == "SMA_20"

    def test_compute_unknown_factor(self, client: TestClient):
        resp = client.post("/api/v1/factors/UNKNOWN/compute", json={})
        assert resp.status_code == 404


class TestStrategiesRouter:
    """Tests for /api/v1/strategies endpoints."""

    def test_list_strategies_empty(self, client: TestClient):
        resp = client.get("/api/v1/strategies")
        assert resp.status_code == 200
        data = resp.json()
        assert data["count"] == 0

    def test_create_strategy(self, client: TestClient):
        resp = client.post("/api/v1/strategies", json={
            "name": "Test Strategy",
            "max_positions": 5,
            "rebalance_freq": "weekly",
            "weight_scheme": "equal",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert "id" in data

    def test_create_then_list(self, client: TestClient):
        client.post("/api/v1/strategies", json={"name": "Momentum"})
        resp = client.get("/api/v1/strategies")
        data = resp.json()
        assert data["count"] >= 1

    def test_backtest_unknown_strategy(self, client: TestClient):
        resp = client.post("/api/v1/strategies/UNKNOWN/backtest", json={})
        assert resp.status_code == 404

    def test_backtest_known_strategy(self, client: TestClient):
        create = client.post("/api/v1/strategies", json={"name": "My Strategy"}).json()
        sid = create["id"]
        resp = client.post(f"/api/v1/strategies/{sid}/backtest", json={
            "start": "2025-01-01",
            "end": "2025-06-01",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert "backtest_id" in data


class TestBacktestsRouter:
    """Tests for /api/v1/backtests endpoints."""

    def test_get_nonexistent(self, client: TestClient):
        resp = client.get("/api/v1/backtests/NONEXISTENT")
        assert resp.status_code == 404

    def test_get_report_nonexistent(self, client: TestClient):
        resp = client.get("/api/v1/backtests/NONEXISTENT/report")
        assert resp.status_code == 404

    def test_get_trades_nonexistent(self, client: TestClient):
        resp = client.get("/api/v1/backtests/NONEXISTENT/trades")
        assert resp.status_code == 404

    def test_get_known_result(self, client: TestClient):
        """Create a strategy and trigger a backtest."""
        resp = client.post("/api/v1/strategies", json={"name": "BT"})
        assert resp.status_code == 200
        sid = resp.json()["id"]

        resp2 = client.post(f"/api/v1/strategies/{sid}/backtest", json={})
        assert resp2.status_code == 200
        bt = resp2.json()
        assert "backtest_id" in bt
        assert "status" in bt
