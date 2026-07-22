"""FastAPI application factory and startup wiring."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.routes import api_router
from app.api.v1.routes.metrics import get_metrics
from app.application.container import AppContainer, build_container
from app.core.exceptions import register_exception_handlers
from app.core.logging.middleware import ApiLoggingMiddleware
from app.core.metrics_middleware import PrometheusMetricsMiddleware


def create_application(container: AppContainer | None = None) -> FastAPI:
    """Create and configure the FastAPI application."""

    resolved_container = container or build_container()
    settings = resolved_container.settings

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        resolved_container.logger.info(
            "application_starting",
            extra={"app_name": settings.app_name, "environment": settings.app_env},
        )
        
        # Initialize database tables
        from app.infrastructure.database.models import Base
        Base.metadata.create_all(bind=resolved_container.sqlite_engine)
        
        # Start background folder watcher for dynamic document ingestion
        if settings.app_env != "testing":
            from app.infrastructure.document_processing.watcher import start_folder_watcher
            start_folder_watcher(resolved_container)

        app.state.container = resolved_container
        yield
        resolved_container.logger.info("application_stopping")

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        debug=settings.debug,
        lifespan=lifespan,
    )
    app.state.container = resolved_container
    app.add_middleware(PrometheusMetricsMiddleware)
    app.add_middleware(ApiLoggingMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_api_route("/metrics", get_metrics, tags=["Monitoring"], include_in_schema=False)
    app.include_router(api_router, prefix=settings.api_prefix)
    register_exception_handlers(app, resolved_container.logger)
    return app
