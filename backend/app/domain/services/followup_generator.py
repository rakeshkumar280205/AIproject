"""Domain service protocol for follow-up question generation."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from app.domain.models.retrieval import RetrievalSource


@runtime_checkable
class FollowupGenerator(Protocol):
    """Generate contextually relevant follow-up questions."""

    def generate(
        self,
        question: str,
        answer: str,
        sources: tuple[RetrievalSource, ...],
        count: int = 3,
    ) -> tuple[str, ...]:
        """Return a tuple of suggested follow-up questions."""
        ...
