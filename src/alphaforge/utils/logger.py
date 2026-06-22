"""Logger configuration for AlphaForge."""

from __future__ import annotations

import structlog


def setup_logger(_log_level: str = "INFO") -> None:
    """Configure structured logging for AlphaForge.

    Args:
        log_level: Python log level string (DEBUG, INFO, WARNING, ERROR).
    """
    structlog.configure(
        processors=[
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.dev.ConsoleRenderer(),
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str | None = None) -> structlog.stdlib.BoundLogger:
    """Get a structured logger instance.

    Args:
        name: Logger name, typically ``__name__``.

    Returns:
        A structured logger bound with the module name.
    """
    return structlog.get_logger(name or __name__)
