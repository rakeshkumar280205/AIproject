"""Contract for document ingestion orchestration."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from app.domain.models.document import DocumentRecord


class IngestionService(Protocol):
    """Coordinates document parsing, persistence, and indexing."""

    def ingest_pdf(self, pdf_path: Path) -> DocumentRecord:
        """Ingest a single PDF into the knowledge base."""
