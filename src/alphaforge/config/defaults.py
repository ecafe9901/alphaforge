"""Default configuration values and factory functions."""

from alphaforge.config.schema import AlphaForgeConfig


def create_default_config() -> AlphaForgeConfig:
    """Create a default configuration for AlphaForge."""
    return AlphaForgeConfig()
