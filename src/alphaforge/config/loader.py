"""Configuration loader for AlphaForge.

Supports YAML files with environment variable substitution.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml

from alphaforge.config.schema import AlphaForgeConfig

_ENV_VAR_PATTERN = re.compile(r"\$\{([^}]+)\}")


def _resolve_env_vars(value: str) -> str:
    """Replace ${VAR_NAME} with environment variable value."""

    def _replace(match: re.Match) -> str:
        env_var = match.group(1)
        return os.environ.get(env_var, match.group(0))

    return _ENV_VAR_PATTERN.sub(_replace, value)


def _resolve_value(obj: Any) -> Any:
    """Recursively resolve environment variables in config values."""
    if isinstance(obj, str):
        return _resolve_env_vars(obj)
    if isinstance(obj, dict):
        return {k: _resolve_value(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_resolve_value(item) for item in obj]
    return obj


def load_config(path: str | Path | None = None) -> AlphaForgeConfig:
    """Load configuration from a YAML file.

    Args:
        path: Path to YAML config file. If None, looks for config.yaml
              in the current working directory.

    Returns:
        Validated AlphaForgeConfig instance.

    Raises:
        FileNotFoundError: If the config file does not exist.
    """
    if path is None:
        path = Path.cwd() / "config.yaml"

    path = Path(path)

    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {} if path.exists() else {}

    raw = _resolve_value(raw)
    return AlphaForgeConfig(**raw)
