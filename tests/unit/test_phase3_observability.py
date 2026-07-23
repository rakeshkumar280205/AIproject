"""Unit tests for Phase 3 Observability, Rate Limiting, and Health Checks."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.metrics import get_prometheus_metrics


def test_metrics_endpoint_returns_prometheus_format(test_client: TestClient):
    """Verify GET /metrics returns valid Prometheus metrics text format."""
    response = test_client.get("/metrics")
    assert response.status_code == 200
    assert "text/plain" in response.headers["content-type"]
    text = response.text

    assert "http_requests_total" in text
    assert "rag_retrieval_latency_seconds" in text
    assert "rag_bm25_latency_seconds" in text
    assert "rag_vector_latency_seconds" in text
    assert "rag_rrf_latency_seconds" in text
    assert "rag_rerank_latency_seconds" in text
    assert "rag_tokens_generated_total" in text


def test_health_check_returns_component_latencies(test_client: TestClient):
    """Verify GET /health returns multi-component status and response times."""
    response = test_client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()

    assert data["status"] in ("ok", "degraded")
    assert "timestamp" in data
    assert "components" in data

    components = data["components"]
    assert "api" in components
    assert "sqlite" in components
    assert "chromadb" in components
    assert "ollama" in components
    assert "bm25_index" in components
    assert "cache" in components
    assert "models" in components

    assert "response_time_ms" in components["sqlite"]
    assert components["sqlite"]["status"] == "ok"


def test_rate_limiter_allows_requests_below_limit(test_client: TestClient):
    """Verify rate limiter allows requests under the threshold."""
    for _ in range(5):
        resp = test_client.get("/api/v1/health")
        assert resp.status_code == 200
