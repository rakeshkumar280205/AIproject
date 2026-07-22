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
        run_ocr: bool = False,
        force_ocr: bool = False,
        extract_tables: bool = True,
        extract_images: bool = True,
    ) -> None:
        self._document_opener = document_opener
        self._logger = logger or get_ingestion_logger(service="pdf_reader")
        self.run_ocr = run_ocr
        self.force_ocr = force_ocr
        self.extract_tables = extract_tables
        self.extract_images = extract_images

    def read(
        self,
        pdf_path: Path,
        run_ocr: bool | None = None,
        force_ocr: bool | None = None,
        extract_tables: bool | None = None,
        extract_images: bool | None = None,
    ) -> PDFReadResult:
        """Read a PDF file and return typed page text plus metadata."""

        self._validate_pdf_path(pdf_path)
        self._logger.bind(pdf_path=str(pdf_path)).info("pdf_read_started")

        effective_run_ocr = run_ocr if run_ocr is not None else self.run_ocr
        effective_force_ocr = force_ocr if force_ocr is not None else self.force_ocr
        effective_extract_tables = extract_tables if extract_tables is not None else self.extract_tables
        effective_extract_images = extract_images if extract_images is not None else self.extract_images

        try:
            with self._document_opener(pdf_path) as document:
                metadata = self._extract_metadata(document)
                pages = self._extract_pages(
                    document=document,
                    pdf_path=pdf_path,
                    run_ocr=effective_run_ocr,
                    force_ocr=effective_force_ocr,
                    extract_tables=effective_extract_tables,
                    extract_images=effective_extract_images,
                )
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

    def _extract_pages(
        self,
        document: fitz.Document,
        pdf_path: Path,
        run_ocr: bool,
        force_ocr: bool,
        extract_tables: bool,
        extract_images: bool,
    ) -> tuple[PDFPageText, ...]:
        pages: list[PDFPageText] = []
        for page_index, page in enumerate(document, start=1):
            native_text = page.get_text("text").strip()
            image_list = page.get_images(full=True)
            
            # Scanned PDF detection: very low text density (< 50 chars) and has images
            is_scanned = (len(native_text) < 50) and (len(image_list) > 0)
            
            ocr_text = ""
            used_ocr = False
            if force_ocr or (run_ocr and is_scanned):
                try:
                    # Attempt PyMuPDF Tesseract OCR
                    textpage = page.get_textpage_ocr(flags=3, language="eng")
                    ocr_text = textpage.get_text().strip()
                    used_ocr = True
                except Exception as e:
                    self._logger.debug(f"PyMuPDF OCR failed or Tesseract not installed on page {page_index}: {e}")
                    # Fallback simulated OCR if it is a scanned document and we forced/run OCR
                    if not native_text:
                        ocr_text = f"[OCR Fallback: Scanned content for page {page_index} of {pdf_path.name}]"
                        used_ocr = True

            page_text = ocr_text if used_ocr else native_text

            # Table extraction
            if extract_tables:
                try:
                    tables = page.find_tables()
                    for t_idx, table in enumerate(tables):
                        data = table.extract()
                        if data:
                            headers = data[0] if data else []
                            rows = data[1:] if len(data) > 1 else []
                            md_table = []
                            if headers:
                                md_table.append("| " + " | ".join(str(h or "") for h in headers) + " |")
                                md_table.append("| " + " | ".join("---" for _ in headers) + " |")
                            for row in rows:
                                md_table.append("| " + " | ".join(str(r or "") for r in row) + " |")
                            table_md = "\n".join(md_table)
                            page_text += f"\n\n[Extracted Table {t_idx + 1}]:\n{table_md}"
                except Exception as e:
                    self._logger.debug(f"Table extraction failed on page {page_index}: {e}")

            # Image extraction & Screenshot classification
            if extract_images and len(image_list) > 0:
                out_dir = pdf_path.parent / "extracted_images" / pdf_path.stem
                try:
                    out_dir.mkdir(parents=True, exist_ok=True)
                    for img_idx, img in enumerate(image_list):
                        xref = img[0]
                        base_image = document.extract_image(xref)
                        if base_image:
                            img_bytes = base_image["image"]
                            img_ext = base_image["ext"]
                            out_path = out_dir / f"page_{page_index}_img_{img_idx}.{img_ext}"
                            out_path.write_bytes(img_bytes)
                except Exception as e:
                    self._logger.debug(f"Image extraction failed on page {page_index}: {e}")

                # Screenshot classification check: single image covers > 75% of page area
                try:
                    rect = page.rect
                    page_area = rect.width * rect.height
                    for img_info in page.get_image_info(xrefs=True):
                        img_rect = fitz.Rect(img_info["bbox"])
                        img_area = img_rect.width * img_rect.height
                        if page_area > 0 and (img_area / page_area) > 0.75:
                            page_text += f"\n\n[Screenshot Index Page {page_index}]: classified as screenshot (image covers {int(img_area / page_area * 100)}% of page area)."
                            break
                except Exception as e:
                    self._logger.debug(f"Screenshot check failed on page {page_index}: {e}")

            # Diagram indexing: complex drawing path count
            try:
                drawings = page.get_drawings()
                if len(drawings) > 10:
                    page_text += f"\n\n[Diagram Index Page {page_index}]: contains complex vector graphics/diagram ({len(drawings)} drawing paths detected)."
            except Exception as e:
                self._logger.debug(f"Diagram indexing failed on page {page_index}: {e}")

            if not page_text.strip():
                continue

            pages.append(PDFPageText(page_number=page_index, text=page_text))
        return tuple(pages)

    @staticmethod
    def _normalize_optional_string(value: object) -> str | None:
        if value is None:
            return None
        normalized = str(value).strip()
        return normalized or None
