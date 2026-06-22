"""Tests for configuration loader and schema."""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest
import yaml

from alphaforge.config.loader import load_config
from alphaforge.config.schema import AlphaForgeConfig, CostModel, DataSourceType


def test_default_config():
    """Minimal config should produce valid defaults."""
    cfg = load_config()
    assert cfg.project.name == "alphaforge_demo"
    assert cfg.data.default_source == DataSourceType.AKSHARE
    assert cfg.data.local_path == "./data"


def test_config_file_loading():
    """Loading from a YAML file."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump({
            "project": {"name": "custom_project"},
            "backtest": {"benchmark": "000905.SH"},
        }, f)
        f_path = f.name

    try:
        cfg = load_config(f_path)
        assert cfg.project.name == "custom_project"
        assert cfg.backtest.benchmark == "000905.SH"
    finally:
        Path(f_path).unlink()


def test_config_env_var_substitution():
    """Environment variable substitution in config values."""
    import os
    os.environ["TEST_TOKEN"] = "my_secret_token"
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump({
            "data": {
                "sources": {
                    "tushare": {
                        "token": "${TEST_TOKEN}",
                    }
                }
            }
        }, f)
        f_path = f.name

    try:
        cfg = load_config(f_path)
        assert cfg.data.sources["tushare"].token == "my_secret_token"
    finally:
        Path(f_path).unlink()


def test_cost_model_defaults():
    cost = CostModel()
    assert cost.commission_rate == 0.00025
    assert cost.min_commission == 5.0
    assert cost.stamp_duty_rate == 0.0005


def test_invalid_data_path():
    with pytest.raises(Exception):
        AlphaForgeConfig(data={"local_path": ""})


def test_config_round_trip():
    cfg = AlphaForgeConfig()
    data = cfg.model_dump()
    cfg2 = AlphaForgeConfig(**data)
    assert cfg2.project.name == cfg.project.name
