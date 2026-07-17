"""Vector store abstraction used by the application layer."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from app.domain.models.vector_store import VectorMatch, VectorRecord


class VectorStore(Protocol):
    """Business-facing vector store contract.

    The application layer depends on this protocol, so ChromaDB can be replaced with Qdrant or
    another backend without changing business logic.
    """

    def add(self, records: Sequence[VectorRecord]) -> Sequence[str]:
        """Add vector records and return their stored identifiers."""

    def search(
        self,
        query_embedding: Sequence[float],
        top_k: int,
        metadata_filter: dict[str, str] | None = None,
    ) -> Sequence[VectorMatch]:
        """Search by embedding and return ranked matches, optionally filtered by metadata."""

    def update(self, records: Sequence[VectorRecord]) -> None:
        """Update existing records in place."""

    def delete(
        self,
        ids: Sequence[str] | None = None,
        metadata_filter: dict[str, str] | None = None,
    ) -> int:
        """Delete records by identifier or metadata filter and return the deleted count."""
