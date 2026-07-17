"""Domain model for a source document and its extracted content."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(slots=True, frozen=True)
class DocumentRecord:
    """Normalized representation of a document available to the assistant."""

    document_id: str
    source_path: Path
    title: str
    content: str
    metadata: dict[str, str] = field(default_factory=dict)
