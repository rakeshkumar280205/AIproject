"""Integration tests for POST /api/v1/chat endpoint."""

from __future__ import annotations

from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.domain.models.vector_store import VectorRecord


def test_post_chat_greeting(test_client: TestClient):
    response = test_client.post(
        "/api/v1/chat",
        json={"question": "Hello"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["question"] == "Hello"
    assert "Enterprise Knowledge Assistant" in data["answer"]
    assert data["confidence_score"] == 1.0
    assert data["is_cached"] is False
    assert len(data["sources"]) == 0


def test_post_chat_workflow_and_caching(test_client: TestClient, mock_container):
    # Pre-populate vector store with a record
    mock_container.vector_store.add([
        VectorRecord(
            id="vec-1",
            embedding=[0.1] * 8,
            text="Python is a popular programming language.",
            metadata={"document_id": "1", "filename": "python.pdf", "page_number": "5", "chunk_index": "0"},
        )
    ])

    payload = {"question": "What is Python?", "top_k": 2}

    # 1. First Request - Not Cached
    resp_1 = test_client.post("/api/v1/chat", json=payload)
    assert resp_1.status_code == 200
    data_1 = resp_1.json()
    assert data_1["question"] == "What is Python?"
    assert "mocked answer" in data_1["answer"]
    assert data_1["is_cached"] is False
    assert len(data_1["sources"]) == 1
    assert data_1["sources"][0]["filename"] == "python.pdf"
    assert data_1["sources"][0]["page_number"] == 5
    assert data_1["confidence_score"] > 0.0

    # 2. Second Request - Cached
    resp_2 = test_client.post("/api/v1/chat", json=payload)
    assert resp_2.status_code == 200
    data_2 = resp_2.json()
    assert data_2["is_cached"] is True
    assert data_2["answer"] == data_1["answer"]


def test_post_chat_connection_error(test_client: TestClient, mock_container, monkeypatch):
    def mock_answer_error(*args, **kwargs):
        raise ConnectionError("Ollama unreachable")

    monkeypatch.setattr(mock_container.rag_service, "answer", mock_answer_error)

    response = test_client.post("/api/v1/chat", json={"question": "Failing query"})
    assert response.status_code == 503
    assert "Ollama local LLM service is offline or unreachable" in response.json()["detail"]


def test_post_chat_unexpected_error(test_client: TestClient, mock_container, monkeypatch):
    def mock_answer_error(*args, **kwargs):
        raise RuntimeError("Unexpected internal crash")

    monkeypatch.setattr(mock_container.rag_service, "answer", mock_answer_error)

    response = test_client.post("/api/v1/chat", json={"question": "Failing query"})
    assert response.status_code == 500
    assert "An unexpected error occurred" in response.json()["detail"]
