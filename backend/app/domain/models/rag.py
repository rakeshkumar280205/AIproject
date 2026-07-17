"""Strongly typed RAG response models."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from app.domain.models.retrieval import RetrievalSource


@dataclass(slots=True, frozen=True)
class RAGResponse:
    """Structured end-to-end RAG response."""

    question: str
    answer: str
    sources: tuple[RetrievalSource, ...]
    confidence_score: float
    response_time_seconds: float
    created_at: datetime
    metadata_filter: dict[str, str] = field(default_factory=dict)
    model: str = "qwen3"
