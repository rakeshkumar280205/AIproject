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

    def add(self, records: Sequence[VectorRecord], collection: str = "Engineering") -> Sequence[str]:
        """Add vector records to a collection and return their stored identifiers."""

    def search(
        self,
        query_embedding: Sequence[float],
        top_k: int,
        metadata_filter: dict[str, str] | None = None,
        collection: str = "Engineering",
    ) -> Sequence[VectorMatch]:
        """Search by embedding inside a collection and return ranked matches."""

    def update(self, records: Sequence[VectorRecord], collection: str = "Engineering") -> None:
        """Update existing records in a collection."""

    def delete(
        self,
        ids: Sequence[str] | None = None,
        metadata_filter: dict[str, str] | None = None,
        collection: str = "Engineering",
    ) -> int:
        """Delete records from a collection and return the deleted count."""

    def get_all(
        self,
        metadata_filter: dict[str, str] | None = None,
        collection: str = "Engineering",
    ) -> Sequence[VectorMatch]:
        """Retrieve all matching records from a collection."""
