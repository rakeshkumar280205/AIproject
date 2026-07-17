"""Repository contract for storing and retrieving documents."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Protocol

from app.domain.models.document import DocumentRecord


class DocumentRepository(Protocol):
    """Persistence contract for document records."""

    def save(self, document: DocumentRecord) -> None:
        """Persist a document record."""

    def get_by_id(self, document_id: str) -> DocumentRecord | None:
        """Return a document record by identifier."""

    def list_all(self) -> Sequence[DocumentRecord]:
        """Return all stored document records."""

    def save_many(self, documents: Iterable[DocumentRecord]) -> None:
        """Persist multiple document records."""
