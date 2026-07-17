"""PDF text extraction helpers built on PyMuPDF."""

from __future__ import annotations

from pathlib import Path

import fitz


def extract_text_from_pdf(pdf_path: Path) -> str:
    """Extract plain text from a PDF file."""

    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF file not found: {pdf_path}")

    text_parts: list[str] = []
    with fitz.open(pdf_path) as document:
        for page in document:
            text_parts.append(page.get_text("text"))
    return "\n".join(text_parts).strip()
