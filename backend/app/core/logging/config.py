"""Centralized Loguru logging configuration."""

from __future__ import annotations

import inspect
import logging
import sys
from typing import Any

from loguru import logger

from app.infrastructure.config import Settings


class InterceptHandler(logging.Handler):
    """Route standard library logging into Loguru."""

    def emit(self, record: logging.LogRecord) -> None:
        message = record.getMessage()
        if "Failed to send telemetry event" in message or "chromadb.telemetry" in record.name:
            return

        try:
            level: Any = logger.level(record.levelname).name
        except ValueError:
            level = record.levelno

        frame = inspect.currentframe()
        depth = 2
        while frame is not None and frame.f_code.co_filename == logging.__file__:
            frame = frame.f_back
            depth += 1

        logger.opt(depth=depth, exception=record.exc_info).log(level, message)


def _console_format(record: dict[str, Any]) -> str:
    extra = record["extra"]
    component = extra.get("component", "app")
    request_id = extra.get("request_id")
    request_part = f" request_id={request_id}" if request_id else ""
    return "{time:YYYY-MM-DD HH:mm:ss.SSS} | {level:<8} | " + f"{component:<11}{request_part} | {{message}}\n"


def _component_filter(component_name: str):
    def filter_record(record: dict[str, Any]) -> bool:
        return record["extra"].get("component") == component_name

    return filter_record


def _error_filter(record: dict[str, Any]) -> bool:
    return record["level"].no >= logging.ERROR


def configure_logging(settings: Settings) -> None:
    """Configure console, rotating file, error, API, and ingestion sinks."""

    settings.log_directory.mkdir(parents=True, exist_ok=True)

    logger.remove()
    logger.configure(extra={"component": "app"})

    logger.add(
        sys.stdout,
        level=settings.log_level,
        format=_console_format,
        colorize=True,
        enqueue=True,
        backtrace=False,
        diagnose=False,
    )
    logger.add(
        settings.log_directory / "app.log",
        level=settings.log_level,
        rotation="10 MB",
        retention="14 days",
        compression="zip",
        enqueue=True,
        backtrace=False,
        diagnose=False,
        serialize=True,
    )
    logger.add(
        settings.log_directory / "error.log",
        level="ERROR",
        rotation="10 MB",
        retention="30 days",
        compression="zip",
        enqueue=True,
        backtrace=False,
        diagnose=False,
        serialize=True,
        filter=_error_filter,
    )
    logger.add(
        settings.log_directory / "api.log",
        level="INFO",
        rotation="10 MB",
        retention="14 days",
        compression="zip",
        enqueue=True,
        backtrace=False,
        diagnose=False,
        serialize=True,
        filter=_component_filter("api"),
    )
    logger.add(
        settings.log_directory / "ingestion.log",
        level="INFO",
        rotation="10 MB",
        retention="14 days",
        compression="zip",
        enqueue=True,
        backtrace=False,
        diagnose=False,
        serialize=True,
        filter=_component_filter("ingestion"),
    )

    logging.basicConfig(handlers=[InterceptHandler()], level=0, force=True)
    for logger_name in ("uvicorn", "uvicorn.error", "uvicorn.access", "fastapi"):
        stdlib_logger = logging.getLogger(logger_name)
        stdlib_logger.handlers = [InterceptHandler()]
        stdlib_logger.propagate = False

