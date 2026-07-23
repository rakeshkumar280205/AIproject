"""Unit tests for app.application.services.adaptive_retrieval."""

from __future__ import annotations

from app.application.services.adaptive_retrieval import AdaptiveRetrievalService


def test_adaptive_retrieval_requested_top_k_override():
    service = AdaptiveRetrievalService(base_top_k=3, min_top_k=2, max_top_k=8)
    assert service.select_top_k("simple query", requested_top_k=5) == 5


def test_adaptive_retrieval_simple_query():
    service = AdaptiveRetrievalService(base_top_k=3, min_top_k=2, max_top_k=8)
    # Short query without synthesis keywords should return base or min top-k
    top_k = service.select_top_k("What is Python?")
    assert 2 <= top_k <= 3


def test_adaptive_retrieval_synthesis_query():
    service = AdaptiveRetrievalService(base_top_k=3, min_top_k=2, max_top_k=8)
    # Comparative/synthesis query with technical patterns
    question = "Compare and contrast the differences between MaxDNA version 2.1 and version 3.0 specification requirement steps"
    top_k = service.select_top_k(question)
    assert top_k >= 5


def test_adaptive_retrieval_clamping():
    service = AdaptiveRetrievalService(base_top_k=3, min_top_k=2, max_top_k=8)
    # Very short query
    top_k_min = service.select_top_k("Hi")
    assert top_k_min >= 2

    # Override clamping
    assert service.select_top_k("q", requested_top_k=1) == 2
    assert service.select_top_k("q", requested_top_k=20) == 8


def test_adaptive_retrieval_empty_query():
    service = AdaptiveRetrievalService(base_top_k=3, min_top_k=2, max_top_k=8)
    assert service.select_top_k("   ") == 2
