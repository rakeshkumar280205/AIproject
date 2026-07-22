"""RAG service contract for answer generation from retrieved sources."""

from __future__ import annotations

from typing import Protocol

from app.domain.models.rag import RAGResponse


class RAGService(Protocol):
    """Contract for question -> retrieval -> prompt -> answer workflows."""

    def answer(
        self,
        question: str,
        metadata_filter: dict[str, str] | None = None,
        top_k: int | None = None,
        collection: str = "Engineering",
        chat_id: str | None = None,
    ) -> RAGResponse:
        """Generate an answer and return the supporting sources."""
