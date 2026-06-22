"""Backtest results API endpoints — in-memory storage."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from alphaforge.utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter()

# In-memory backtest result storage
_results: dict[str, dict] = {}


def store_result(backtest_id: str, result: dict) -> None:
    """Store a backtest result (called by backtest execution)."""
    _results[backtest_id] = result


@router.get("/{backtest_id}")
def get_backtest_result(backtest_id: str):
    """Get backtest result by ID."""
    result = _results.get(backtest_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Backtest '{backtest_id}' not found")
    return {
        "backtest_id": backtest_id,
        "status": result.get("status", "unknown"),
        "metrics": result.get("metrics", {}),
        "n_periods": len(result.get("returns", [])),
    }


@router.get("/{backtest_id}/report")
def get_backtest_report(backtest_id: str):
    """Get full backtest performance report."""
    result = _results.get(backtest_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Backtest '{backtest_id}' not found")
    return {
        "backtest_id": backtest_id,
        "metrics": result.get("metrics", {}),
        "drawdowns": result.get("drawdowns", []),
        "period_breakdown": result.get("period_breakdown", []),
    }


@router.get("/{backtest_id}/trades")
def get_backtest_trades(backtest_id: str):
    """Get trade log for a backtest."""
    result = _results.get(backtest_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Backtest '{backtest_id}' not found")
    trades = result.get("trades", [])
    return {
        "backtest_id": backtest_id,
        "trades": trades,
        "count": len(trades),
    }
