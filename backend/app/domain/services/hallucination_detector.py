"""Domain service protocol for hallucination detection."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from app.domain.models.rag import HallucinationReport
from app.domain.models.retrieval import RetrievalSource


@runtime_checkable
class HallucinationDetector(Protocol):
    """Detect ungrounded claims in a generated answer."""

    def detect(
        self,
        answer: str,
        sources: tuple[RetrievalSource, ...],
    ) -> HallucinationReport:
        """Cross-reference answer claims against retrieved sources."""
        ...
