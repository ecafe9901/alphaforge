"""Pydantic models for the AlphaForge configuration system."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class DataSourceType(StrEnum):
    """Supported data source backends."""

    AKSHARE = "akshare"
    TUSHARE = "tushare"
    LOCAL = "local"
    CSV = "csv"


class StorageFormat(StrEnum):
    """Local storage format for raw data."""

    PARQUET = "parquet"
    FEATHER = "feather"
    HDF5 = "hdf5"


class CostModel(BaseModel):
    """A-share transaction cost model."""

    commission_rate: float = Field(default=0.00025, ge=0, description="Commission rate (e.g. 0.025%)")
    min_commission: float = Field(default=5.0, ge=0, description="Minimum commission per trade (RMB)")
    stamp_duty_rate: float = Field(default=0.0005, ge=0, description="Stamp duty on sell side")
    transfer_fee_rate: float = Field(default=0.00001, ge=0, description="CSDC transfer fee (both sides)")
    slippage: float = Field(default=0.001, ge=0, description="Slippage rate per trade")


class BacktestConfig(BaseModel):
    """Backtesting engine configuration."""

    default_mode: Literal["vectorized", "event_driven"] = "vectorized"
    cost_model: CostModel = Field(default_factory=CostModel)
    benchmark: str = Field(default="000300.SH", description="Benchmark index code")


class DataSourceConfig(BaseModel):
    """Configuration for a single data source."""

    enabled: bool = True
    token: str | None = None


class NeutralizationConfig(BaseModel):
    """Factor neutralization settings."""

    industry: bool = Field(default=True, description="Neutralize by Shenwan industry")
    market_cap: bool = Field(default=True, description="Neutralize by log market cap")
    custom_factors: list[str] = Field(default_factory=list)


class FactorConfig(BaseModel):
    """Factor engineering pipeline configuration."""

    cache_enabled: bool = True
    cache_format: Literal["feather", "parquet"] = "feather"
    neutralization: NeutralizationConfig = Field(default_factory=NeutralizationConfig)


class DataConfig(BaseModel):
    """Data layer configuration."""

    default_source: DataSourceType = DataSourceType.AKSHARE
    local_path: str = Field(default="./data", description="Path to local data directory")
    format: StorageFormat = StorageFormat.PARQUET
    update_after_close: bool = True
    sources: dict[str, DataSourceConfig] = Field(default_factory=lambda: {"akshare": DataSourceConfig()})


class ProjectConfig(BaseModel):
    """Top-level project configuration."""

    name: str = Field(default="alphaforge_demo")
    base_currency: str = "CNY"


class AlphaForgeConfig(BaseModel):
    """Root configuration model for AlphaForge."""

    project: ProjectConfig = Field(default_factory=ProjectConfig)
    data: DataConfig = Field(default_factory=DataConfig)
    factors: FactorConfig = Field(default_factory=FactorConfig)
    backtest: BacktestConfig = Field(default_factory=BacktestConfig)

    @field_validator("data")
    @classmethod
    def validate_data_path(cls, v: DataConfig) -> DataConfig:
        """Ensure the data path is valid."""
        if not v.local_path:
            msg = "data.local_path must not be empty"
            raise ValueError(msg)
        return v
