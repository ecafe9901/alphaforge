"""FastAPI application entry point for AlphaForge."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from alphaforge.api.routers import backtests, data, factors, strategies
from alphaforge.utils.logger import get_logger

logger = get_logger(__name__)


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="AlphaForge API",
        description="A-share Quantitative Research Platform API",
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # CORS — allow frontend dev server
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Register routers
    app.include_router(data.router, prefix="/api/v1/data", tags=["Data"])
    app.include_router(factors.router, prefix="/api/v1/factors", tags=["Factors"])
    app.include_router(strategies.router, prefix="/api/v1/strategies", tags=["Strategies"])
    app.include_router(backtests.router, prefix="/api/v1/backtests", tags=["Backtests"])

    @app.get("/health")
    def health_check():
        return {"status": "ok", "version": "0.1.0"}

    return app


app = create_app()
