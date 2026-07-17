"""PyMuPDF-based PDF reader service with structured logging."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any
from typing import Protocol

import fitz

from app.core.logging import get_ingestion_logger
from app.domain.models.pdf import PDFMetadata, PDFPageText, PDFReadResult


class PDFReaderError(RuntimeError):
    """Raised when a PDF cannot be read safely."""


class PDFDocumentContext(Protocol):
    """Context manager interface for an opened PyMuPDF document."""

    def __enter__(self) -> fitz.Document: ...

    def __exit__(self, exc_type, exc, tb) -> None: ...


DocumentOpener = Callable[[Path], PDFDocumentContext]


class PDFReaderService:
    """Read PDF text, page numbers, and metadata using PyMuPDF."""

    def __init__(
        self,
        document_opener: DocumentOpener = fitz.open,
        logger: Any | None = None,
    ) -> None:
        self._document_opener = document_opener
        self._logger = logger or get_ingestion_logger(service="pdf_reader")

    def read(self, pdf_path: Path) -> PDFReadResult:
        """Read a PDF file and return typed page text plus metadata."""

        self._validate_pdf_path(pdf_path)
        self._logger.bind(pdf_path=str(pdf_path)).info("pdf_read_started")

        try:
            with self._document_opener(pdf_path) as document:
                metadata = self._extract_metadata(document)
                pages = self._extract_pages(document)
        except (fitz.FileDataError, fitz.FileNotFoundError, OSError, RuntimeError, ValueError) as exc:
            self._logger.bind(pdf_path=str(pdf_path)).exception("pdf_read_failed")
            raise PDFReaderError(f"Failed to read PDF: {pdf_path}") from exc

        result = PDFReadResult(source_path=pdf_path, metadata=metadata, pages=pages)
        self._logger.bind(pdf_path=str(pdf_path), page_count=metadata.page_count, extracted_pages=len(pages)).info(
            "pdf_read_completed"
        )
        return result

    @staticmethod
    def _validate_pdf_path(pdf_path: Path) -> None:
        if not isinstance(pdf_path, Path):
            raise TypeError("pdf_path must be a Path instance")
        if not pdf_path.exists():
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")
        if pdf_path.suffix.lower() != ".pdf":
            raise ValueError(f"Expected a PDF file: {pdf_path}")

    @staticmethod
    def _extract_metadata(document: fitz.Document) -> PDFMetadata:
        raw_metadata = document.metadata or {}
        return PDFMetadata(
            format=PDFReaderService._normalize_optional_string(raw_metadata.get("format")),
            title=PDFReaderService._normalize_optional_string(raw_metadata.get("title")),
            author=PDFReaderService._normalize_optional_string(raw_metadata.get("author")),
            subject=PDFReaderService._normalize_optional_string(raw_metadata.get("subject")),
            keywords=PDFReaderService._normalize_optional_string(raw_metadata.get("keywords")),
            creator=PDFReaderService._normalize_optional_string(raw_metadata.get("creator")),
            producer=PDFReaderService._normalize_optional_string(raw_metadata.get("producer")),
            creation_date=PDFReaderService._normalize_optional_string(raw_metadata.get("creationDate")),
            modification_date=PDFReaderService._normalize_optional_string(raw_metadata.get("modDate")),
            page_count=document.page_count,
            is_encrypted=bool(getattr(document, "is_encrypted", False)),
            custom={
                key: str(value)
                for key, value in raw_metadata.items()
                if key
                not in {
                    "format",
                    "title",
                    "author",
                    "subject",
                    "keywords",
                    "creator",
                    "producer",
                    "creationDate",
                    "modDate",
                }
                and value not in (None, "")
            },
        )

    @staticmethod
    def _extract_pages(document: fitz.Document) -> tuple[PDFPageText, ...]:
        pages: list[PDFPageText] = []
        for page_index, page in enumerate(document, start=1):
            text = page.get_text("text").strip()
            if not text:
                continue
            pages.append(PDFPageText(page_number=page_index, text=text))
        return tuple(pages)

    @staticmethod
    def _normalize_optional_string(value: object) -> str | None:
        if value is None:
            return None
        normalized = str(value).strip()
        return normalized or None
