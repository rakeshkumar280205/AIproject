"""Unit tests for app.infrastructure.document_processing.chunk_service."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.domain.models.pdf import PDFMetadata, PDFPageText, PDFReadResult
from app.infrastructure.config import Settings
from app.infrastructure.document_processing.chunk_service import ChunkService


def _make_metadata(page_count: int = 1) -> PDFMetadata:
    return PDFMetadata(
        format="PDF 1.4",
        title="Sample Title",
        author=None,
        subject=None,
        keywords=None,
        creator=None,
        producer=None,
        creation_date=None,
        modification_date=None,
        page_count=page_count,
        is_encrypted=False,
    )


def test_chunk_service_chunk_pdf(test_settings: Settings):
    chunk_service = ChunkService(settings=test_settings)

    pdf_result = PDFReadResult(
        source_path=Path("sample.pdf"),
        metadata=_make_metadata(page_count=2),
        pages=(
            PDFPageText(page_number=1, text="Page 1 sentence one. Page 1 sentence two."),
            PDFPageText(page_number=2, text="Page 2 sentence one. Page 2 sentence two."),
        ),
    )

    chunks = chunk_service.chunk_pdf(pdf_result, document_id="doc-123")

    assert len(chunks) >= 2
    assert chunks[0].document_id == "doc-123"
    assert chunks[0].filename == "sample.pdf"
    assert chunks[0].page_number == 1
    assert chunks[0].chunk_index == 0
    assert chunks[0].metadata["document_id"] == "doc-123"
    assert chunks[0].metadata["filename"] == "sample.pdf"
    assert chunks[0].metadata["page_number"] == "1"


def test_chunk_service_custom_splitter(test_settings: Settings):
    class CustomSplitter:
        def split_text(self, text: str) -> list[str]:
            return [text[:10], text[10:]]

    chunk_service = ChunkService(settings=test_settings, splitter=CustomSplitter())

    pdf_result = PDFReadResult(
        source_path=Path("custom.pdf"),
        metadata=_make_metadata(page_count=1),
        pages=(PDFPageText(page_number=1, text="1234567890abcdefghij"),),
    )

    chunks = chunk_service.chunk_pdf(pdf_result, document_id="doc-456")
    assert len(chunks) == 2
    assert chunks[0].text == "1234567890"
    assert chunks[1].text == "abcdefghij"


def test_chunk_service_input_validation(test_settings: Settings):
    chunk_service = ChunkService(settings=test_settings)

    pdf_result = PDFReadResult(
        source_path=Path("test.pdf"),
        metadata=_make_metadata(page_count=1),
        pages=(),
    )

    with pytest.raises(TypeError):
        chunk_service.chunk_pdf("not a PDFReadResult", document_id="doc-1")  # type: ignore

    with pytest.raises(ValueError):
        chunk_service.chunk_pdf(pdf_result, document_id="   ")
