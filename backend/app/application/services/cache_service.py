"""In-memory thread-safe TTL response cache for RAG requests."""

from __future__ import annotations

import hashlib
import json

from datetime import UTC, datetime
from threading import Lock
from typing import Any, NamedTuple

from app.core.logging import get_logger
from app.domain.models.rag import RAGResponse


class CacheEntry(NamedTuple):
    response: RAGResponse
    created_at: datetime


class RAGResponseCache:
    """Thread-safe TTL response cache keyed by question and metadata filter."""

    def __init__(self, enabled: bool = True, ttl_seconds: int = 300, logger: Any | None = None) -> None:
        self.enabled = enabled
        self.ttl_seconds = ttl_seconds
        self._cache: dict[str, CacheEntry] = {}
        self._lock = Lock()
        self._logger = logger or get_logger(service="cache")

    def get(self, question: str, metadata_filter: dict[str, str] | None = None) -> RAGResponse | None:
        if not self.enabled or self.ttl_seconds <= 0:
            return None

        key = self._make_key(question, metadata_filter)
        now = datetime.now(tz=UTC)

        with self._lock:
            entry = self._cache.get(key)
            if entry is None:
                return None

            age = (now - entry.created_at).total_seconds()
            if age > self.ttl_seconds:
                del self._cache[key]
                self._logger.debug(f"Cache expired for key {key[:8]}")
                return None

            self._logger.info(f"Cache hit for key {key[:8]} (age: {age:.2f}s)")
            return entry.response

    def set(self, question: str, metadata_filter: dict[str, str] | None, response: RAGResponse) -> None:
        if not self.enabled or self.ttl_seconds <= 0:
            return

        # Do not cache empty or refusal answers if desired, or cache only valid answers
        if not response.answer or not response.answer.strip():
            return

        key = self._make_key(question, metadata_filter)
        now = datetime.now(tz=UTC)

        with self._lock:
            self._cache[key] = CacheEntry(response=response, created_at=now)
            self._logger.debug(f"Cached response for key {key[:8]}")

    def clear(self) -> None:
        with self._lock:
            self._cache.clear()
            self._logger.info("Cache cleared")

    @staticmethod
    def _make_key(question: str, metadata_filter: dict[str, str] | None) -> str:
        normalized_q = question.strip().lower()
        filter_str = json.dumps(metadata_filter or {}, sort_keys=True)
        raw = f"{normalized_q}:{filter_str}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()
