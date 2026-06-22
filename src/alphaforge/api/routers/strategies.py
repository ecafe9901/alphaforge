"""Strategy management API endpoints — in-memory storage."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException

from alphaforge.api.models import (
    BacktestTriggerRequest,
    BacktestTriggerResponse,
    StrategyCreateRequest,
)
from alphaforge.utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter()

# In-memory storage (will be replaced with DB in production)
_strategies: dict[str, dict] = {}


@router.get("")
def list_strategies():
    """List saved strategies."""
    return {
        "strategies": [
            {
                "id": sid,
                "name": s["name"],
                "max_positions": s["max_positions"],
                "rebalance_freq": s["rebalance_freq"],
                "weight_scheme": s["weight_scheme"],
                "created_at": s["created_at"],
            }
            for sid, s in _strategies.items()
        ],
        "count": len(_strategies),
    }


@router.post("")
def create_strategy(data: StrategyCreateRequest):
    """Create a new strategy."""
    sid = str(uuid.uuid4())[:8]
    _strategies[sid] = {
        "id": sid,
        "name": data.name,
        "factors": data.factors,
        "max_positions": data.max_positions,
        "rebalance_freq": data.rebalance_freq,
        "weight_scheme": data.weight_scheme,
        "params": data.params,
        "created_at": datetime.now(UTC).isoformat(),
    }
    logger.info("strategy created", id=sid, name=data.name)
    return {"id": sid, "name": data.name, "status": "ok"}


@router.post("/{strategy_id}/backtest")
def run_strategy_backtest(strategy_id: str, req: BacktestTriggerRequest):
    """Run backtest for a strategy."""
    strategy_data = _strategies.get(strategy_id)
    if strategy_data is None:
        raise HTTPException(status_code=404, detail=f"Strategy '{strategy_id}' not found")

    backtest_id = str(uuid.uuid4())[:8]
    logger.info(
        "backtest triggered",
        id=backtest_id,
        strategy=strategy_id,
        mode=req.mode,
    )

    return BacktestTriggerResponse(
        backtest_id=backtest_id,
        status="pending (data loading not yet implemented in API layer)",
        strategy_id=strategy_id,
    )
