"""Integration test suite for GET /metrics Prometheus observability endpoint."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


def test_metrics_endpoint_returns_prometheus_format(test_client: TestClient) -> None:
    """Verify GET /metrics returns HTTP 200 with text/plain Prometheus formatted metrics."""
    response = test_client.get("/metrics")
    assert response.status_code == 200
    assert "text/plain" in response.headers["content-type"]

    content = response.text
    # Verify core required Prometheus metrics instruments exist in output
    assert "http_requests_total" in content
    assert "http_requests_active" in content
    assert "rag_retrieval_latency_seconds" in content
    assert "rag_prompt_build_latency_seconds" in content
    assert "rag_generation_latency_seconds" in content
    assert "rag_total_latency_seconds" in content
    assert "rag_first_token_latency_seconds" in content
    assert "rag_cache_hits_total" in content
    assert "rag_cache_misses_total" in content
    assert "rag_streaming_sessions_active" in content
    assert "ollama_errors_total" in content
    assert "embedding_errors_total" in content
    assert "rag_tokens_per_sec" in content
    assert "rag_context_size_chars" in content
    assert "rag_prompt_size_chars" in content


def test_api_v1_metrics_alias_returns_200(test_client: TestClient) -> None:
    """Verify GET /api/v1/metrics alias route returns HTTP 200."""
    response = test_client.get("/api/v1/metrics")
    assert response.status_code == 200
    assert "http_requests_total" in response.text
