"""In-memory rate-limiting middleware for API protection."""

from __future__ import annotations

import time
from collections import defaultdict
from threading import Lock

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import JSONResponse
from starlette.types import ASGIApp


class RateLimitingMiddleware(BaseHTTPMiddleware):
    """Rate limits requests per minute per IP address / user identifier."""

    def __init__(self, app: ASGIApp, rate_limit_per_minute: int = 120, enabled: bool = True) -> None:
        super().__init__(app)
        self.rate_limit_per_minute = rate_limit_per_minute
        self.enabled = enabled
        self._requests: dict[str, list[float]] = defaultdict(list)
        self._lock = Lock()

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        # Skip rate limiting for static files, docs, health, metrics if needed
        path = request.url.path
        if not self.enabled or path in ("/metrics", "/api/v1/health", "/docs", "/redoc", "/openapi.json"):
            return await call_next(request)

        # Identify client by Auth token header or client host IP
        auth_header = request.headers.get("Authorization", "")
        client_ip = request.client.host if request.client else "unknown"
        client_key = auth_header[:32] if auth_header else client_ip

        now = time.time()
        window_start = now - 60.0

        with self._lock:
            # Clean expired timestamps older than 60 seconds
            timestamps = [t for t in self._requests[client_key] if t > window_start]
            if len(timestamps) >= self.rate_limit_per_minute:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Rate limit exceeded. Please wait before retrying."},
                    headers={"Retry-After": "60"},
                )
            timestamps.append(now)
            self._requests[client_key] = timestamps

        return await call_next(request)
