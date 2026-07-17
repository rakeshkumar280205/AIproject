"""FastAPI middleware for API request logging."""

from __future__ import annotations

import time
from uuid import uuid4

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.types import ASGIApp

from app.core.logging.logger import get_api_logger


class ApiLoggingMiddleware(BaseHTTPMiddleware):
    """Log API requests and responses as structured events."""

    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        request_id = request.headers.get("X-Request-Id") or uuid4().hex
        api_logger = get_api_logger(
            request_id=request_id,
            method=request.method,
            path=request.url.path,
            query_string=str(request.url.query) if request.url.query else None,
        )

        request.state.request_id = request_id
        start_time = time.perf_counter()
        api_logger.info("request_started")

        try:
            response = await call_next(request)
        except Exception:
            duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
            api_logger.exception("request_failed", duration_ms=duration_ms)
            raise

        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
        api_logger.bind(status_code=response.status_code, duration_ms=duration_ms).info(
            "request_completed"
        )
        response.headers["X-Request-Id"] = request_id
        return response
