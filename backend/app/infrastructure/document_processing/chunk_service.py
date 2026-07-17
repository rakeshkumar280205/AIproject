"""Chunking service built on LlamaIndex's recommended sentence-aware splitter."""

from __future__ import annotations

from typing import Any, Protocol
from uuid import uuid4

from llama_index.core.node_parser import SentenceSplitter

from app.core.logging import get_ingestion_logger
from app.domain.models.chunk import Chunk
from app.domain.models.pdf import PDFPageText, PDFReadResult
from app.infrastructure.config import Settings


class TextSplitter(Protocol):
    """Minimal splitter interface used for dependency injection in tests."""

    def split_text(self, text: str) -> list[str]:
        """Split text into ordered chunk strings."""


class ChunkService:
    """Split PDF page text into strongly typed chunks.

    SentenceSplitter is the LlamaIndex-recommended general-purpose splitter because it keeps
    sentence boundaries intact while enforcing chunk size and overlap limits, which produces more
    coherent retrieval units than naive fixed-length splitting.
    """

    def __init__(
        self,
        settings: Settings,
        splitter: TextSplitter | None = None,
        logger: Any | None = None,
    ) -> None:
        self._settings = settings
        self._splitter = splitter or SentenceSplitter(
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
        )
        self._logger = logger or get_ingestion_logger(service="chunk_service")

    def chunk_pdf(self, pdf_result: PDFReadResult, document_id: str) -> tuple[Chunk, ...]:
        """Chunk extracted PDF page text and preserve filename, page number, and document ID."""

        self._validate_inputs(pdf_result, document_id)
        filename = pdf_result.source_path.name
        logger = self._logger.bind(document_id=document_id, filename=filename)
        logger.info("chunking_started", page_count=len(pdf_result.pages))

        chunks: list[Chunk] = []
        chunk_index = 0

        for page in pdf_result.pages:
            page_chunks = self._split_page(page)
            logger.bind(page_number=page.page_number, chunk_count=len(page_chunks)).debug(
                "page_chunked"
            )
            for chunk_text in page_chunks:
                chunk_id = uuid4()
                metadata = {
                    "document_id": document_id,
                    "filename": filename,
                    "page_number": str(page.page_number),
                }
                chunks.append(
                    Chunk(
                        chunk_id=chunk_id,
                        document_id=document_id,
                        filename=filename,
                        page_number=page.page_number,
                        chunk_index=chunk_index,
                        text=chunk_text,
                        text_length=len(chunk_text),
                        metadata=metadata,
                    )
                )
                chunk_index += 1

        logger.bind(total_chunks=len(chunks)).info("chunking_completed")
        return tuple(chunks)

    def _split_page(self, page: PDFPageText) -> tuple[str, ...]:
        raw_chunks = self._splitter.split_text(page.text)
        return tuple(chunk.strip() for chunk in raw_chunks if chunk and chunk.strip())

    @staticmethod
    def _validate_inputs(pdf_result: PDFReadResult, document_id: str) -> None:
        if not isinstance(pdf_result, PDFReadResult):
            raise TypeError("pdf_result must be a PDFReadResult instance")
        if not isinstance(document_id, str) or not document_id.strip():
            raise ValueError("document_id must be a non-empty string")
