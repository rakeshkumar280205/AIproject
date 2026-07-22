"""Domain service protocol for answer verification."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from app.domain.models.rag import VerificationResult
from app.domain.models.retrieval import RetrievalSource


@runtime_checkable
class AnswerVerifier(Protocol):
    """Self-evaluate a generated answer for faithfulness and attribution."""

    def verify(
        self,
        question: str,
        answer: str,
        sources: tuple[RetrievalSource, ...],
    ) -> VerificationResult:
        """Return a verification score and list of detected issues."""
        ...
