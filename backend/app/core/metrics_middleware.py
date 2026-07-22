"""FastAPI ASGI middleware for tracking HTTP request counters and active gauges."""

from __future__ import annotations

from time import perf_counter
from typing import Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.metrics import (
    HTTP_REQUEST_DURATION_SECONDS,
    HTTP_REQUESTS_ACTIVE,
    HTTP_REQUESTS_TOTAL,
)


class PrometheusMetricsMiddleware(BaseHTTPMiddleware):
    """ASGI middleware for recording Prometheus request counts and latencies."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Ignore metrics scraping endpoint itself from request counts
        if request.url.path in ("/metrics", "/api/v1/metrics"):
            return await call_next(request)

        HTTP_REQUESTS_ACTIVE.inc()
        t_start = perf_counter()

        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        finally:
            duration = perf_counter() - t_start
            HTTP_REQUESTS_ACTIVE.dec()

            # Normalize endpoint path for low cardinality
            from starlette.routing import Match
            endpoint = request.url.path
            for route in request.app.routes:
                match, _ = route.matches(request.scope)
                if match == Match.FULL and hasattr(route, "path"):
                    endpoint = route.path
                    break

            HTTP_REQUESTS_TOTAL.labels(
                method=request.method,
                endpoint=endpoint,
                status_code=str(status_code),
            ).inc()

            HTTP_REQUEST_DURATION_SECONDS.labels(
                method=request.method,
                endpoint=endpoint,
            ).observe(duration)
