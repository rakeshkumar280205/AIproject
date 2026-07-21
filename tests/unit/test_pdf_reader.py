"""Unit tests for app.infrastructure.document_processing.pdf_reader_service."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.infrastructure.document_processing.pdf_reader_service import PDFReaderError, PDFReaderService


def test_pdf_reader_service_read_valid_pdf(create_sample_pdf):
    pdf_path = create_sample_pdf("valid_sample.pdf", "Hello PyMuPDF testing world.")
    reader = PDFReaderService()

    result = reader.read(pdf_path)
    assert result.source_path == pdf_path
    assert result.metadata.page_count == 1
    assert "Hello PyMuPDF testing world." in result.text
    assert len(result.pages) == 1
    assert result.pages[0].page_number == 1


def test_pdf_reader_service_validation(tmp_path: Path):
    reader = PDFReaderService()

    with pytest.raises(TypeError):
        reader.read("not a path instance")  # type: ignore

    with pytest.raises(FileNotFoundError):
        reader.read(tmp_path / "non_existent.pdf")

    non_pdf_path = tmp_path / "text.txt"
    non_pdf_path.write_text("Not a pdf")
    with pytest.raises(ValueError):
        reader.read(non_pdf_path)


def test_pdf_reader_service_corrupted_file(tmp_path: Path):
    corrupted_pdf = tmp_path / "corrupted.pdf"
    corrupted_pdf.write_bytes(b"Invalid PDF header content")

    reader = PDFReaderService()
    with pytest.raises(PDFReaderError) as exc:
        reader.read(corrupted_pdf)
    assert "Failed to read PDF:" in str(exc.value)
