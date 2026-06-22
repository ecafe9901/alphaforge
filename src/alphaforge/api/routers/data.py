"""Data management API endpoints."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter

from alphaforge.api.models import DownloadRequest
from alphaforge.utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter()

DATA_DIR = Path("data/parquet")


@router.get("/status")
def get_data_status():
    """Get data download status."""
    tables = {}
    store_dir = DATA_DIR
    if store_dir.exists():
        for p in store_dir.rglob("*.parquet"):
            table_name = p.parent.name
            tables[table_name] = tables.get(table_name, 0) + 1

    return {
        "status": "ok",
        "tables": tables,
        "symbol_count": 0,
    }


@router.post("/download")
def trigger_download(body: DownloadRequest):
    """Trigger data download/update — placeholder until async support."""
    n_syms = len(body.symbols or [])
    logger.info("download requested", symbols=n_syms, start=body.start, end=body.end)
    return {
        "status": "ok",
        "message": "Download queued (async execution not yet implemented)",
        "symbols_downloaded": len(body.symbols or []),
        "rows_written": 0,
        "tables": body.tables or [],
    }


@router.get("/symbols")
def list_symbols(_exchange: str = ""):
    """List available symbols from the AKShare adapter."""
    try:
        from alphaforge.data.sources.akshare_adapter import AKShareAdapter
        adapter = AKShareAdapter()
        df = adapter.get_symbols()
        if df.empty:
            return {"symbols": [], "count": 0}

        symbols = df.to_dict(orient="records")
        return {"symbols": symbols, "count": len(symbols)}
    except Exception:
        logger.warning("symbol listing failed", exc_info=True)
        return {"symbols": [], "count": 0}
