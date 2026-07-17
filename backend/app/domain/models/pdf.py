"""Strongly typed PDF reader models."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(slots=True, frozen=True)
class PDFPageText:
    """Text extracted from a single PDF page."""

    page_number: int
    text: str


@dataclass(slots=True, frozen=True)
class PDFMetadata:
    """Typed metadata extracted from a PDF document."""

    format: str | None
    title: str | None
    author: str | None
    subject: str | None
    keywords: str | None
    creator: str | None
    producer: str | None
    creation_date: str | None
    modification_date: str | None
    page_count: int
    is_encrypted: bool
    custom: dict[str, str] = field(default_factory=dict)


@dataclass(slots=True, frozen=True)
class PDFReadResult:
    """Complete result of reading a PDF file."""

    source_path: Path
    metadata: PDFMetadata
    pages: tuple[PDFPageText, ...]

    @property
    def text(self) -> str:
        """Return the full extracted text joined by page."""

        return "\n".join(page.text for page in self.pages)
