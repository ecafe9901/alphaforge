"""Factor engineering — computation, evaluation, and processing."""

# Import factor implementations to trigger @register_factor decorators
from alphaforge.factors import (
    alternative,  # noqa: F401
    fundamental,  # noqa: F401
    technical,  # noqa: F401
)
from alphaforge.factors.base import FactorBase, FactorConfig, FactorRegistry, register_factor
from alphaforge.factors.evaluator import (
    compute_forward_returns,
    decile_analysis,
    factor_correlation_matrix,
    factor_turnover,
    fama_macbeth,
    ic,
    icir,
    rank_ic,
)
from alphaforge.factors.loader import FactorLoader
from alphaforge.factors.processor import (
    DropInsufficientData,
    Neutralize,
    ProcessorChain,
    Standardize,
    Winsorize,
    build_pipeline,
)

__all__ = [
    "FactorBase",
    "FactorConfig",
    "FactorLoader",
    "FactorRegistry",
    "register_factor",
    # Evaluator
    "compute_forward_returns",
    "decile_analysis",
    "factor_correlation_matrix",
    "factor_turnover",
    "fama_macbeth",
    "ic",
    "icir",
    "rank_ic",
    # Processor
    "DropInsufficientData",
    "Neutralize",
    "ProcessorChain",
    "Standardize",
    "Winsorize",
    "build_pipeline",
]
