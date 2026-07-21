"""API endpoint exposing Prometheus metrics."""

from __future__ import annotations

from fastapi import APIRouter, Response

from app.core.metrics import CONTENT_TYPE_LATEST, get_prometheus_metrics

router = APIRouter(tags=["Monitoring"])


@router.get(
    "/metrics",
    summary="Get Prometheus Metrics",
    description="Expose production application performance metrics formatted for Prometheus scraping.",
    response_class=Response,
)
def get_metrics() -> Response:
    """Return raw Prometheus metrics string."""
    return Response(
        content=get_prometheus_metrics(),
        media_type=CONTENT_TYPE_LATEST,
    )
