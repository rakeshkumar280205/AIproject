"""Integration tests for POST /api/v1/chat/stream SSE endpoint."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.domain.models.vector_store import VectorRecord


def test_post_chat_stream_greeting(test_client: TestClient):
    response = test_client.post("/api/v1/chat/stream", json={"question": "hi"})
    assert response.status_code == 200
    assert "text/event-stream" in response.headers["content-type"]

    content = response.text
    assert "event: metadata" in content
    assert "event: token" in content
    assert "event: done" in content
    assert "Enterprise Knowledge Assistant" in content


def test_post_chat_stream_full_workflow(test_client: TestClient, mock_container):
    mock_container.vector_store.add([
        VectorRecord(
            id="vec-stream-1",
            embedding=[0.1] * 8,
            text="Streaming test context chunk.",
            metadata={"document_id": "1", "filename": "stream_doc.pdf", "page_number": "1", "chunk_index": "0"},
        )
    ])

    response = test_client.post("/api/v1/chat/stream", json={"question": "Explain streaming workflow"})
    assert response.status_code == 200
    assert "text/event-stream" in response.headers["content-type"]

    body = response.text
    lines = body.split("\n")

    events = [line.replace("event: ", "").strip() for line in lines if line.startswith("event:")]
    assert "metadata" in events
    assert "token" in events
    assert "done" in events

    assert "stream_doc.pdf" in body
    assert "confidence_score" in body


def test_post_chat_stream_error_handling(test_client: TestClient, mock_container, monkeypatch):
    def mock_answer_stream_error(*args, **kwargs):
        raise RuntimeError("Vector Store connection failure during stream")

    monkeypatch.setattr(mock_container.rag_service, "answer_stream", mock_answer_stream_error)

    response = test_client.post("/api/v1/chat/stream", json={"question": "Streaming error query"})
    assert response.status_code == 200
    body = response.text
    assert "event: error" in body
    assert "Vector Store connection failure during stream" in body
