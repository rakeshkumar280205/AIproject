"""Strongly typed RAG response models."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from app.domain.models.retrieval import RetrievalSource


@dataclass(slots=True, frozen=True)
class ConfidenceBreakdown:
    """Human-readable breakdown of how confidence score was computed."""

    score: float
    label: str  # "Very Low" | "Low" | "Medium" | "High" | "Very High"
    top_source_relevance: float
    avg_source_relevance: float
    source_coverage: float
    answer_groundedness: float
    hallucination_penalty: float
    verification_adjustment: float
    explanation: str


@dataclass(slots=True, frozen=True)
class HallucinationReport:
    """Result of claim cross-referencing against retrieved sources."""

    risk_level: str  # "none" | "low" | "medium" | "high"
    grounded_ratio: float  # fraction of claims that are grounded [0, 1]
    ungrounded_claims: tuple[str, ...]
    grounded_claims: tuple[str, ...]


@dataclass(slots=True, frozen=True)
class VerificationResult:
    """Self-evaluation result for the generated answer."""

    score: float  # [0, 1]
    is_faithful: bool
    issues: tuple[str, ...]


@dataclass(slots=True, frozen=True)
class RAGResponse:
    """Structured end-to-end RAG response — extended with advanced AI enrichments."""

    question: str
    answer: str
    sources: tuple[RetrievalSource, ...]
    confidence_score: float
    response_time_seconds: float
    created_at: datetime

    # Timing
    retrieval_time_seconds: float = 0.0
    prompt_build_time_seconds: float = 0.0
    llm_generation_time_seconds: float = 0.0
    total_request_time_seconds: float = 0.0

    # Cache
    is_cached: bool = False
    metadata_filter: dict[str, str] = field(default_factory=dict)
    model: str = "qwen2.5:3b"

    # ── Advanced enrichments ───────────────────────────────────────────────────
    rewritten_question: str | None = None
    verification: VerificationResult | None = None
    hallucination_report: HallucinationReport | None = None
    followup_questions: tuple[str, ...] = field(default_factory=tuple)
    confidence_explanation: ConfidenceBreakdown | None = None
    is_multi_doc_synthesis: bool = False
    adaptive_top_k: int | None = None
