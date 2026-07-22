"""Dependency injection container for backend application services."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property
from typing import Any
from llama_index.embeddings.ollama import OllamaEmbedding
from llama_index.llms.ollama import Ollama
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.logging import configure_logging, get_logger
from app.infrastructure.config import Settings, get_settings
from app.infrastructure.database.sqlite import create_sqlite_engine, create_sqlite_session_factory
from app.infrastructure.database.repositories import SqlAlchemyChunkRepository, SqlAlchemyDocumentRepository
from app.infrastructure.document_processing.chunk_service import ChunkService
from app.infrastructure.document_processing.pdf_reader_service import PDFReaderService
from app.application.services.cache_service import RAGResponseCache
from app.application.services.ingestion_service import DocumentIngestionService
from app.application.services.llm_service import OllamaLLMService
from app.application.services.prompt_builder import Qwen3PromptBuilder
from app.application.services.rag_service import Qwen3RAGService
from app.application.services.retrieval_service import VectorRetrievalService
from app.infrastructure.llm.ollama import create_ollama_embedding_model, create_ollama_llm
from app.infrastructure.vectorstores.chroma_store import create_chroma_vector_store
from app.infrastructure.vectorstores.vector_store import VectorStore


@dataclass
class AppContainer:
    """Owns application-wide singletons and factories."""

    settings: Settings
    logger: Any = field(init=False, repr=False)

    def __post_init__(self) -> None:
        configure_logging(self.settings)
        self.logger = get_logger(app_name=self.settings.app_name, environment=self.settings.app_env)

    @cached_property
    def sqlite_engine(self) -> Engine:
        return create_sqlite_engine(self.settings)

    @cached_property
    def sqlite_session_factory(self) -> sessionmaker[Session]:
        return create_sqlite_session_factory(self.settings)

    @cached_property
    def vector_store(self) -> VectorStore:
        return create_chroma_vector_store(self.settings)

    @cached_property
    def llm(self) -> Ollama:
        return create_ollama_llm(self.settings)

    @cached_property
    def embedding_model(self) -> OllamaEmbedding:
        return create_ollama_embedding_model(self.settings)

    @cached_property
    def pdf_reader_service(self) -> PDFReaderService:
        return PDFReaderService(logger=self.logger)

    @cached_property
    def chunk_service(self) -> ChunkService:
        return ChunkService(settings=self.settings, logger=self.logger)

    @cached_property
    def document_repository(self) -> SqlAlchemyDocumentRepository:
        return SqlAlchemyDocumentRepository(self.sqlite_session_factory)

    @cached_property
    def chunk_repository(self) -> SqlAlchemyChunkRepository:
        return SqlAlchemyChunkRepository(self.sqlite_session_factory)

    @cached_property
    def ingestion_service(self) -> DocumentIngestionService:
        return DocumentIngestionService(
            pdf_reader=self.pdf_reader_service,
            chunk_service=self.chunk_service,
            embedding_model=self.embedding_model,
            vector_store=self.vector_store,
            document_repository=self.document_repository,
            chunk_repository=self.chunk_repository,
            session_factory=self.sqlite_session_factory,
            logger=self.logger,
        )

    @cached_property
    def llm_service(self) -> OllamaLLMService:
        return OllamaLLMService(
            llm=self.llm,
            model_name=self.settings.ollama_llm_model,
            logger=self.logger,
        )

    @cached_property
    def retrieval_service(self) -> VectorRetrievalService:
        return VectorRetrievalService(
            embedding_model=self.embedding_model,
            vector_store=self.vector_store,
            settings=self.settings,
            llm_service=self.llm_service,
            logger=self.logger,
        )

    @cached_property
    def prompt_builder(self) -> Qwen3PromptBuilder:
        return Qwen3PromptBuilder(model_name=self.settings.ollama_llm_model, logger=self.logger)

    @cached_property
    def cache_service(self) -> RAGResponseCache:
        return RAGResponseCache(
            enabled=self.settings.enable_cache,
            ttl_seconds=self.settings.cache_ttl_seconds,
            logger=self.logger,
        )

    @cached_property
    def rag_service(self) -> Qwen3RAGService:
        return Qwen3RAGService(
            retrieval_service=self.retrieval_service,
            prompt_builder=self.prompt_builder,
            llm_service=self.llm_service,
            cache_service=self.cache_service,
            logger=self.logger,
            session_factory=self.sqlite_session_factory,
        )


def build_container(settings: Settings | None = None) -> AppContainer:
    """Build a container using explicit settings or the cached environment settings."""

    resolved_settings = settings or get_settings()
    return AppContainer(settings=resolved_settings)
