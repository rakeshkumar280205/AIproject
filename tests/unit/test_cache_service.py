"""Unit tests for app.application.services.cache_service."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock

import pytest

from app.application.services.cache_service import RAGResponseCache
from app.application.services.prompt_builder import NO_ANSWER_RESPONSE
from app.domain.models.rag import RAGResponse


def _make_rag_response(answer: str = "Test answer") -> RAGResponse:
    return RAGResponse(
        question="What is test?",
        answer=answer,
        sources=(),
        confidence_score=0.9,
        response_time_seconds=0.1,
        retrieval_time_seconds=0.02,
        prompt_build_time_seconds=0.01,
        llm_generation_time_seconds=0.07,
        total_request_time_seconds=0.1,
        is_cached=False,
        created_at=datetime.now(tz=UTC),
        metadata_filter={},
        model="qwen3",
    )


def test_cache_set_and_get():
    cache = RAGResponseCache(enabled=True, ttl_seconds=300)
    response = _make_rag_response()

    assert cache.get("What is test?") is None

    cache.set("What is test?", None, response)

    cached = cache.get("What is test?")
    assert cached is not None
    assert cached.answer == "Test answer"

    # Case insensitive question matching
    cached_upper = cache.get("  WHAT IS TEST?  ")
    assert cached_upper is not None


def test_cache_key_generation_with_metadata_filter():
    cache = RAGResponseCache()
    key1 = cache._make_key("question", {"b": "2", "a": "1"})
    key2 = cache._make_key("question", {"a": "1", "b": "2"})
    assert key1 == key2  # Sorted keys ensure identical hash


def test_cache_ttl_expiration(monkeypatch):
    cache = RAGResponseCache(enabled=True, ttl_seconds=5)
    response = _make_rag_response()

    start_time = datetime.now(tz=UTC)
    cache.set("Expiring question", None, response)

    # Fast-forward time beyond TTL (6 seconds later)
    future_time = start_time + timedelta(seconds=6)
    
    # We patch datetime.now inside cache_service
    class MockDatetime:
        @classmethod
        def now(cls, tz=None):
            return future_time

    monkeypatch.setattr("app.application.services.cache_service.datetime", MockDatetime)

    assert cache.get("Expiring question") is None


def test_cache_clear():
    cache = RAGResponseCache()
    response = _make_rag_response()
    cache.set("Clear me", None, response)
    assert cache.get("Clear me") is not None

    cache.clear()
    assert cache.get("Clear me") is None


def test_cache_disabled_or_zero_ttl():
    disabled_cache = RAGResponseCache(enabled=False)
    response = _make_rag_response()
    disabled_cache.set("Disabled", None, response)
    assert disabled_cache.get("Disabled") is None

    zero_ttl_cache = RAGResponseCache(enabled=True, ttl_seconds=0)
    zero_ttl_cache.set("Zero TTL", None, response)
    assert zero_ttl_cache.get("Zero TTL") is None


def test_cache_skips_empty_answers():
    cache = RAGResponseCache()
    empty_resp = _make_rag_response(answer="   ")
    cache.set("Empty answer", None, empty_resp)
    assert cache.get("Empty answer") is None
