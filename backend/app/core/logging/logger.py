"""Reusable Loguru logger helpers."""

from __future__ import annotations

from typing import Any

from loguru import logger


def get_logger(**context: object) -> Any:
    """Return a base application logger bound to shared context."""

    return logger.bind(component="app", **context)


def get_api_logger(**context: object) -> Any:
    """Return a logger bound to the API component."""

    return logger.bind(component="api", **context)


def get_ingestion_logger(**context: object) -> Any:
    """Return a logger bound to the ingestion component."""

    return logger.bind(component="ingestion", **context)


def get_error_logger(**context: object) -> Any:
    """Return a logger bound to the error component."""

    return logger.bind(component="error", **context)


def bind_context(component: str, **context: object) -> Any:
    """Bind arbitrary structured context to the shared Loguru logger."""

    return logger.bind(component=component, **context)
