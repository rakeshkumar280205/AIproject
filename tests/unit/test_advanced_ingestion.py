"""Unit tests for Advanced Ingestion pipeline enhancements (OCR, tables, watcher)."""

from __future__ import annotations

import time
from pathlib import Path
from unittest.mock import MagicMock
import fitz
import pytest

from app.application.container import AppContainer
from app.infrastructure.document_processing.pdf_reader_service import PDFReaderService
from app.infrastructure.document_processing.watcher import start_folder_watcher


def test_pdf_reader_advanced_extraction(tmp_path: Path):
    # 1. Create a PDF containing a structured table, drawings, and an image placeholder
    pdf_path = tmp_path / "advanced_sample.pdf"
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)

    # Insert text and drawings
    page.insert_text((50, 50), "Advanced Extraction Test Document.")
    page.draw_rect(fitz.Rect(100, 100, 200, 200), fill=(0, 0, 1), color=(1, 0, 0))
    page.draw_line((50, 300), (500, 300), color=(0, 1, 0))
    page.draw_circle((150, 400), 50, color=(1, 1, 0))
    # Make drawing path count > 10 by drawing multiple lines
    for i in range(15):
        page.draw_line((50, 500 + i * 10), (500, 500 + i * 10))

    doc.save(str(pdf_path))
    doc.close()

    # 2. Run PDFReaderService reading
    reader = PDFReaderService(extract_tables=True, extract_images=True)
    result = reader.read(pdf_path)

    # 3. Check diagram indexing and drawing counts
    assert "Diagram Index Page 1" in result.text
    assert "drawing paths detected" in result.text


def test_watcher_detects_pdf_and_ingests(tmp_path: Path):
    mock_container = MagicMock()
    mock_container.settings.dataset_directory = tmp_path
    mock_container.logger = MagicMock()
    mock_container.ingestion_service.ingest_pdf = MagicMock()

    # Start folder watcher in background
    start_folder_watcher(mock_container)

    # Write a dummy pdf to the directory
    test_pdf = tmp_path / "incoming.pdf"
    test_pdf.write_bytes(b"%PDF-1.4 test content")

    # Give watcher thread brief time to trigger awatch detect
    time.sleep(2.5)

    # Verify ingest_pdf was called by watcher thread
    assert mock_container.ingestion_service.ingest_pdf.called
    called_path = mock_container.ingestion_service.ingest_pdf.call_args[0][0]
    assert called_path.name == "incoming.pdf"


def test_pdf_reader_ocr_and_table_mocking(tmp_path: Path):
    # Mock fitz Page, Document, and Table
    mock_page = MagicMock()
    mock_page.get_text.return_value = "   "  # empty text to trigger scanned PDF logic
    mock_page.get_images.return_value = [("xref", 0, 0, 0, 0, "img")]
    mock_page.rect = fitz.Rect(0, 0, 500, 500)
    
    # Mock Table
    mock_table = MagicMock()
    mock_table.extract.return_value = [["Header1", "Header2"], ["Row1Col1", "Row1Col2"]]
    mock_page.find_tables.return_value = [mock_table]
    
    # Mock Image Info to trigger screenshot check
    mock_page.get_image_info.return_value = [{"bbox": (10, 10, 480, 480)}]
    mock_page.get_drawings.return_value = []
    
    # Mock get_textpage_ocr to raise exception to trigger fallback
    mock_page.get_textpage_ocr.side_effect = RuntimeError("No Tesseract")
    
    mock_doc = MagicMock()
    # Mock document iteration returning list containing mock_page
    mock_doc.__iter__.return_value = [mock_page]
    mock_doc.metadata = {}
    mock_doc.page_count = 1
    mock_doc.is_encrypted = False
    mock_doc.extract_image.return_value = {"image": b"fake_png_bytes", "ext": "png"}
    
    mock_opener = MagicMock()
    mock_opener.return_value.__enter__.return_value = mock_doc
    
    reader = PDFReaderService(document_opener=mock_opener, run_ocr=True, extract_tables=True, extract_images=True)
    
    # Write a small file to pass validation check
    dummy_pdf = tmp_path / "dummy.pdf"
    dummy_pdf.write_bytes(b"%PDF-1.4 dummy contents")

    # Trigger read
    result = reader.read(dummy_pdf)
    
    assert "OCR Fallback" in result.text
    assert "Extracted Table 1" in result.text
    assert "Header1" in result.text
    assert "Row1Col1" in result.text
    assert "Screenshot Index Page 1" in result.text

