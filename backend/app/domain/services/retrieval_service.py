"""Retrieval service contract for question answering source lookup."""

from __future__ import annotations

from typing import Protocol

from app.domain.models.retrieval import RetrievalResponse


class RetrievalService(Protocol):
    """Contract for embedding a question and retrieving ranked sources.

    This contract intentionally stops at source retrieval and does not generate answers.
    """

    def retrieve(
        self,
        question: str,
        top_k: int | None = None,
        metadata_filter: dict[str, str] | None = None,
        collection: str = "Engineering",
    ) -> RetrievalResponse:
        """Return structured ranked sources for a question."""
