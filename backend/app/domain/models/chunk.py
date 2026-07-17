"""Strongly typed chunk model returned by the chunk service."""

from __future__ import annotations

from dataclasses import dataclass, field
from uuid import UUID


@dataclass(slots=True, frozen=True)
class Chunk:
    """A single chunk of extracted PDF text with preserved metadata."""

    chunk_id: UUID
    document_id: str
    filename: str
    page_number: int
    chunk_index: int
    text: str
    text_length: int
    metadata: dict[str, str] = field(default_factory=dict)
