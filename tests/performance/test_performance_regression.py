"""Performance regression test suite for RAG pipeline SLAs."""

from __future__ import annotations

import time
from datetime import UTC, datetime
import pytest

from app.domain.models.rag import RAGResponse
from app.domain.models.retrieval import RetrievalResponse, RetrievalSource
from app.domain.models.vector_store import VectorRecord


def _make_source(idx: int = 1) -> RetrievalSource:
    return RetrievalSource(
        chunk_id=f"c{idx}",
        document_id="d1",
        filename="perf.pdf",
        page_number=idx,
        chunk_index=idx - 1,
        text="Sample chunk text for performance SLA testing.",
        relevance_score=0.9,
        chunk_preview="...",
        highlight_words=(),
        metadata={},
    )


def test_performance_retrieval_latency_sla(mock_container):
    """Verify vector retrieval latency is under 200ms for 100 candidate records."""
    records = [
        VectorRecord(
            id=f"rec-{i}",
            embedding=[0.1] * 8,
            text=f"Sample chunk text number {i} for performance testing.",
            metadata={"filename": "perf.pdf", "page_number": str(i % 10 + 1)},
        )
        for i in range(100)
    ]
    mock_container.vector_store.add(records)

    t0 = time.perf_counter()
    response = mock_container.retrieval_service.retrieve("performance chunk text")
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    assert elapsed_ms < 200.0, f"Retrieval latency too high: {elapsed_ms:.2f}ms"
    assert len(response.sources) > 0


def test_performance_prompt_builder_latency_sla(mock_container):
    """Verify prompt builder latency is under 20ms."""
    sources = (_make_source(1), _make_source(2), _make_source(3))
    retrieval = RetrievalResponse(
        question="performance chunk text",
        top_k=3,
        created_at=datetime.now(tz=UTC),
        sources=sources,
        metadata_filter={},
    )

    t0 = time.perf_counter()
    bundle = mock_container.prompt_builder.build(retrieval)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    assert elapsed_ms < 20.0, f"Prompt build latency too high: {elapsed_ms:.2f}ms"
    assert bundle.sources_count == 3


def test_performance_cache_hit_latency_sla(mock_container):
    """Verify cache hit retrieval latency is under 5ms."""
    mock_container.cache_service.clear()

    q = "What is the performance SLA?"
    dummy_rag_resp = RAGResponse(
        question=q,
        answer="SLA is < 5ms for cache hit [1].",
        sources=(_make_source(1),),
        confidence_score=0.9,
        response_time_seconds=0.01,
        retrieval_time_seconds=0.002,
        prompt_build_time_seconds=0.001,
        llm_generation_time_seconds=0.007,
        total_request_time_seconds=0.01,
        is_cached=False,
        created_at=datetime.now(tz=UTC),
        metadata_filter={},
        model="qwen3",
    )
    mock_container.cache_service.set(q, None, dummy_rag_resp)

    t0 = time.perf_counter()
    cached = mock_container.cache_service.get(q)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    assert cached is not None
    assert elapsed_ms < 5.0, f"Cache hit latency too high: {elapsed_ms:.2f}ms"
