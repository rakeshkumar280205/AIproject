"""Unit tests for RAG confidence score calculation."""

from __future__ import annotations

from unittest.mock import MagicMock

from app.application.services.prompt_builder import NO_ANSWER_RESPONSE
from app.application.services.rag_service import Qwen3RAGService
from app.domain.models.retrieval import RetrievalSource


def _make_source(score: float) -> RetrievalSource:
    return RetrievalSource(
        chunk_id="c1",
        document_id="d1",
        filename="test.pdf",
        page_number=1,
        chunk_index=0,
        text="Sample text",
        relevance_score=score,
        chunk_preview="Sample...",
        highlight_words=(),
        metadata={},
    )


def test_confidence_score_refusal():
    rag_service = Qwen3RAGService(
        retrieval_service=MagicMock(),
        prompt_builder=MagicMock(),
        llm_service=MagicMock(),
    )
    sources = (_make_source(0.9), _make_source(0.8))

    score = rag_service._calculate_confidence(
        sources=sources,
        answer=NO_ANSWER_RESPONSE,
        target_top_k=3,
    )
    assert score == 0.0


def test_confidence_score_empty_sources():
    rag_service = Qwen3RAGService(
        retrieval_service=MagicMock(),
        prompt_builder=MagicMock(),
        llm_service=MagicMock(),
    )
    score = rag_service._calculate_confidence(
        sources=(),
        answer="Some answer [1].",
        target_top_k=3,
    )
    assert score == 0.0


def test_confidence_score_with_citations():
    rag_service = Qwen3RAGService(
        retrieval_service=MagicMock(),
        prompt_builder=MagicMock(),
        llm_service=MagicMock(),
    )
    # top=0.9, avg=0.8, coverage=2/3 (~0.6667), grounded=1.0
    # expected: (0.40 * 0.9) + (0.30 * 0.8) + (0.15 * (2/3)) + (0.15 * 1.0)
    # = 0.36 + 0.24 + 0.10 + 0.15 = 0.85
    sources = (_make_source(0.9), _make_source(0.7))
    score = rag_service._calculate_confidence(
        sources=sources,
        answer="The python RAG system operates offline [1].",
        target_top_k=3,
    )
    assert 0.84 <= score <= 0.86


def test_confidence_score_without_citations():
    rag_service = Qwen3RAGService(
        retrieval_service=MagicMock(),
        prompt_builder=MagicMock(),
        llm_service=MagicMock(),
    )
    # top=0.9, avg=0.8, coverage=2/3 (~0.6667), grounded=0.8
    # expected: 0.36 + 0.24 + 0.10 + 0.12 = 0.82
    sources = (_make_source(0.9), _make_source(0.7))
    score = rag_service._calculate_confidence(
        sources=sources,
        answer="The python RAG system operates offline without citation brackets.",
        target_top_k=3,
    )
    assert 0.81 <= score <= 0.83


def test_confidence_score_clamping():
    rag_service = Qwen3RAGService(
        retrieval_service=MagicMock(),
        prompt_builder=MagicMock(),
        llm_service=MagicMock(),
    )
    # Extremely high scores clamped to 1.0 max
    sources = (_make_source(1.5), _make_source(2.0))
    score = rag_service._calculate_confidence(
        sources=sources,
        answer="Perfect answer [1].",
        target_top_k=1,
    )
    assert score == 1.0

    # Negative scores clamped to 0.0 min
    sources_neg = (_make_source(-1.0),)
    score_neg = rag_service._calculate_confidence(
        sources=sources_neg,
        answer=NO_ANSWER_RESPONSE,
        target_top_k=1,
    )
    assert score_neg == 0.0
