"""FastAPI dependency helpers for application services and repositories."""

from __future__ import annotations

from fastapi import Request

from app.application.container import AppContainer


def get_container(request: Request) -> AppContainer:
    """Return the application container from FastAPI state."""

    return request.app.state.container
