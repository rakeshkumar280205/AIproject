"""PDF ingestion use case with transactional SQLite persistence and vector storage."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from sqlalchemy.orm import Session, sessionmaker

from app.core.logging import get_ingestion_logger
from app.domain.models.chunk import Chunk
from app.domain.models.document import DocumentRecord
from app.domain.models.pdf import PDFReadResult
from app.domain.models.vector_store import VectorRecord
from app.domain.services.ingestion_service import IngestionService as IngestionServiceProtocol
from app.infrastructure.database.models import ChunkORM, DocumentORM
from app.infrastructure.database.repositories.chunk_repository import SqlAlchemyChunkRepository
from app.infrastructure.database.repositories.document_repository import SqlAlchemyDocumentRepository
from app.infrastructure.document_processing.chunk_service import ChunkService
from app.infrastructure.document_processing.pdf_reader_service import PDFReaderError, PDFReaderService
from app.infrastructure.vectorstores.vector_store import VectorStore


class EmbeddingModel(Protocol):
    """Minimal embedding interface used for dependency injection and testing."""

    def get_text_embedding(self, text: str) -> list[float]:
        """Return a single embedding vector for text."""

    def get_text_embedding_batch(self, texts: list[str], show_progress: bool = False) -> list[list[float]]:
        """Return embedding vectors for a batch of texts."""


class IngestionError(RuntimeError):
    """Raised when ingestion fails after logging and compensation."""


@dataclass(slots=True)
class DocumentIngestionService(IngestionServiceProtocol):
    """Orchestrates the PDF -> chunks -> embeddings -> vector store -> SQLite workflow."""

    pdf_reader: PDFReaderService
    chunk_service: ChunkService
    embedding_model: EmbeddingModel
    vector_store: VectorStore
    document_repository: SqlAlchemyDocumentRepository
    chunk_repository: SqlAlchemyChunkRepository
    session_factory: sessionmaker[Session]
    logger: Any | None = None

    def __post_init__(self) -> None:
        self._logger = self.logger or get_ingestion_logger(service="ingestion_service")

    def ingest_pdf(self, pdf_path: Path, collection: str = "Engineering") -> DocumentRecord:
        """Ingest a PDF and return a strongly typed document summary."""

        self._validate_input(pdf_path)
        ingest_logger = self._logger.bind(pdf_path=str(pdf_path), filename=pdf_path.name, collection=collection)
        ingest_logger.info("ingestion_started")

        pdf_bytes_hash = self._sha256(pdf_path)
        stored_vector_ids: list[str] = []

        try:
            pdf_result = self.pdf_reader.read(pdf_path)
            with self.session_factory() as session:
                with session.begin():
                    document_row = DocumentORM(
                        filename=pdf_path.name,
                        sha256=pdf_bytes_hash,
                        page_count=pdf_result.metadata.page_count,
                        chunk_count=0,
                        status="processing",
                        collection=collection,
                    )
                    self.document_repository.add(document_row, session=session, commit=False)

                    chunks = self.chunk_service.chunk_pdf(pdf_result, document_id=str(document_row.id))
                    chunk_count = len(chunks)
                    ingest_logger = ingest_logger.bind(document_id=document_row.id)

                    embeddings = self._generate_embeddings([chunk.text for chunk in chunks])
                    vector_records = self._build_vector_records(chunks, embeddings)
                    stored_vector_ids = list(self.vector_store.add(vector_records, collection=collection))

                    chunk_rows = [
                        ChunkORM(
                            document_id=document_row.id,
                            page=chunk.page_number,
                            chunk_index=chunk.chunk_index,
                            text_length=chunk.text_length,
                        )
                        for chunk in chunks
                    ]
                    self.chunk_repository.add_many(chunk_rows, session=session, commit=False)

                    document_row.chunk_count = chunk_count
                    document_row.status = "indexed"
                    session.flush()

                    ingest_logger.info(
                        "ingestion_staged",
                        page_count=pdf_result.metadata.page_count,
                        chunk_count=chunk_count,
                        vector_count=len(stored_vector_ids),
                    )

                session.refresh(document_row)

        except PDFReaderError as exc:
            ingest_logger.exception("ingestion_failed_pdf_read")
            raise IngestionError(f"Failed to ingest PDF: {pdf_path}") from exc
        except Exception as exc:
            if stored_vector_ids:
                try:
                    self.vector_store.delete(stored_vector_ids, collection=collection)
                    ingest_logger.bind(vector_count=len(stored_vector_ids)).warning(
                        "vector_store_compensation_applied"
                    )
                except Exception:
                    ingest_logger.exception("vector_store_compensation_failed")
            ingest_logger.exception("ingestion_failed")
            raise IngestionError(f"Failed to ingest PDF: {pdf_path}") from exc

        summary = self._build_document_record(
            pdf_path=pdf_path,
            pdf_result=pdf_result,
            document_id=str(document_row.id),
            sha256=pdf_bytes_hash,
            chunk_count=document_row.chunk_count,
        )
        ingest_logger.bind(document_id=document_row.id, chunk_count=document_row.chunk_count).info(
            "ingestion_completed"
        )
        return summary

    def _generate_embeddings(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if hasattr(self.embedding_model, "get_text_embedding_batch"):
            batch_embeddings = self.embedding_model.get_text_embedding_batch(texts, show_progress=False)
            return [list(embedding) for embedding in batch_embeddings]
        return [list(self.embedding_model.get_text_embedding(text)) for text in texts]

    @staticmethod
    def _build_vector_records(chunks: tuple[Chunk, ...], embeddings: list[list[float]]) -> list[VectorRecord]:
        records: list[VectorRecord] = []
        for chunk, embedding in zip(chunks, embeddings, strict=True):
            records.append(
                VectorRecord(
                    id=str(chunk.chunk_id),
                    embedding=embedding,
                    text=chunk.text,
                    metadata={
                        "document_id": chunk.document_id,
                        "filename": chunk.filename,
                        "page_number": str(chunk.page_number),
                        "chunk_index": str(chunk.chunk_index),
                        "text_length": str(chunk.text_length),
                    },
                )
            )
        return records

    @staticmethod
    def _build_document_record(
        pdf_path: Path,
        pdf_result: PDFReadResult,
        document_id: str,
        sha256: str,
        chunk_count: int,
    ) -> DocumentRecord:
        metadata = {
            "document_id": document_id,
            "filename": pdf_path.name,
            "sha256": sha256,
            "page_count": str(pdf_result.metadata.page_count),
            "chunk_count": str(chunk_count),
            "status": "indexed",
        }
        return DocumentRecord(
            document_id=document_id,
            source_path=pdf_path,
            title=pdf_result.metadata.title or pdf_path.stem,
            content=pdf_result.text,
            metadata=metadata,
        )

    @staticmethod
    def _sha256(pdf_path: Path) -> str:
        digest = hashlib.sha256()
        with pdf_path.open("rb") as pdf_file:
            for block in iter(lambda: pdf_file.read(1024 * 1024), b""):
                digest.update(block)
        return digest.hexdigest()

    @staticmethod
    def _validate_input(pdf_path: Path) -> None:
        if not isinstance(pdf_path, Path):
            raise TypeError("pdf_path must be a Path instance")
        if not pdf_path.exists():
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")
        if pdf_path.suffix.lower() != ".pdf":
            raise ValueError(f"Expected a PDF file: {pdf_path}")
