"""Strongly typed retrieval response models."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(slots=True, frozen=True)
class RetrievalSource:
    """A ranked source returned from retrieval."""

    chunk_id: str
    document_id: str
    filename: str
    page_number: int
    chunk_index: int
    text: str
    relevance_score: float
    chunk_preview: str = ""
    highlight_words: tuple[str, ...] = ()
    metadata: dict[str, str] = field(default_factory=dict)


@dataclass(slots=True, frozen=True)
class RetrievalResponse:
    """Structured retrieval result for a user question."""

    question: str
    top_k: int
    created_at: datetime
    sources: tuple[RetrievalSource, ...]
    metadata_filter: dict[str, str] = field(default_factory=dict)
