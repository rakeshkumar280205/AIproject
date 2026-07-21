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
    retrieval_time_seconds: float = 0.0
    prompt_build_time_seconds: float = 0.0
    llm_generation_time_seconds: float = 0.0
    total_request_time_seconds: float = 0.0
    is_cached: bool = False
    metadata_filter: dict[str, str] = field(default_factory=dict)
    model: str = "qwen2.5:3b"
