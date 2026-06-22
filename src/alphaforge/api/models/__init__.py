"""Pydantic request/response models for API endpoints."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

# ── Common ──────────────────────────────────────────────────────────


class ErrorResponse(BaseModel):
    """Standard error response."""
    error: str
    detail: str | None = None


# ── Data ────────────────────────────────────────────────────────────


class DataStatusResponse(BaseModel):
    """Response from GET /api/v1/data/status."""
    status: str = "ok"
    tables: dict[str, int] = {}
    date_range: dict[str, str | None] = {"start": None, "end": None}
    symbol_count: int = 0


class DownloadRequest(BaseModel):
    """Request body for POST /api/v1/data/download."""
    symbols: list[str] | None = None
    start: str = ""
    end: str = ""
    tables: list[str] | None = None


class DownloadResponse(BaseModel):
    """Response from POST /api/v1/data/download."""
    status: str = "ok"
    symbols_downloaded: int = 0
    rows_written: int = 0
    tables: list[str] = []


# ── Factors ─────────────────────────────────────────────────────────


class FactorInfo(BaseModel):
    """Factor metadata."""
    name: str
    category: str
    requires: list[str]
    params: dict[str, Any] = {}


class FactorComputeRequest(BaseModel):
    """Request body for POST /api/v1/factors/{name}/compute."""
    universe: list[str] = []
    start: str = ""
    end: str = ""
    force_recompute: bool = False


class FactorComputeResponse(BaseModel):
    """Response from POST /api/v1/factors/{name}/compute."""
    status: str = "ok"
    factor: str = ""
    category: str = ""
    requires: list[str] = []
    n_values: int = 0
    cache_hit: bool = False


# ── Strategies ──────────────────────────────────────────────────────


class StrategyCreateRequest(BaseModel):
    """Request body for POST /api/v1/strategies."""
    name: str
    factors: list[dict[str, Any]] = []
    max_positions: int = 20
    rebalance_freq: str = "monthly"
    weight_scheme: str = "equal"
    params: dict[str, Any] = {}


class StrategyResponse(BaseModel):
    """Strategy metadata."""
    id: str
    name: str
    max_positions: int
    rebalance_freq: str
    weight_scheme: str
    created_at: str


class BacktestTriggerRequest(BaseModel):
    """Request body for POST /api/v1/strategies/{id}/backtest."""
    start: str = ""
    end: str = ""
    mode: str = "vectorized"
    initial_capital: float = 1_000_000.0
    t_plus_1: bool = True
    price_limit_check: bool = True
    weight_scheme: str = "equal"


class BacktestTriggerResponse(BaseModel):
    """Response from triggering a backtest."""
    backtest_id: str = ""
    status: str = "pending"
    strategy_id: str = ""


# ── Backtests ───────────────────────────────────────────────────────


class DrawdownInfo(BaseModel):
    """Drawdown period info."""
    start_date: str
    end_date: str
    depth: float
    recovery_date: str | None = None
    duration: int = 0


class PeriodBreakdown(BaseModel):
    """Period breakdown info."""
    period: str
    period_return: float = 0.0
    volatility: float = 0.0
    sharpe: float = 0.0
    win_rate: float = 0.0


class TradeInfo(BaseModel):
    """Trade record."""
    date: str
    symbol: str
    side: str
    price: float = 0.0
    cost: float = 0.0
