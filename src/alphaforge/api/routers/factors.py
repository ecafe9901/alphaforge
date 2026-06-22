"""Factor management API endpoints."""

from fastapi import APIRouter, HTTPException

from alphaforge.api.models import FactorComputeRequest, FactorComputeResponse
from alphaforge.factors.base import FactorRegistry

router = APIRouter()


@router.get("")
def list_factors(category: str = ""):
    """List available factors, optionally filtered by category."""
    factors = FactorRegistry.list_factors(category or None)
    return {"factors": factors, "count": len(factors)}


@router.get("/{name}")
def get_factor_detail(name: str):
    """Get factor detail."""
    fcls = FactorRegistry.get(name)
    if fcls is None:
        raise HTTPException(status_code=404, detail=f"Factor '{name}' not found")
    return {
        "name": fcls.name,
        "category": fcls.category,
        "requires": list(fcls.requires),
        "params": fcls.params,
    }


@router.post("/{name}/compute", response_model=FactorComputeResponse)
def compute_factor(name: str, body: FactorComputeRequest):
    """Trigger factor computation.

    Note: full computation requires pre-loaded data.  This endpoint
    validates the factor exists and returns a registration status.
    Live computation with real data is available via the Python SDK.
    """
    fcls = FactorRegistry.get(name)
    if fcls is None:
        raise HTTPException(status_code=404, detail=f"Factor '{name}' not found")

    return FactorComputeResponse(
        status="ok",
        factor=name,
        category=fcls.category,
        requires=list(fcls.requires),
        n_values=len(body.universe if body else []),
        cache_hit=False,
    )
