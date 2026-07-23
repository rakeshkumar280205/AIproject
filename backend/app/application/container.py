"""Dependency injection container for backend application services."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property
from typing import Any

from llama_index.embeddings.ollama import OllamaEmbedding
from llama_index.llms.ollama import Ollama
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.application.services.adaptive_retrieval import AdaptiveRetrievalService
from app.application.services.answer_verifier import LLMAnswerVerifier
from app.application.services.cache_service import RAGResponseCache
from app.application.services.confidence_explainer import ConfidenceExplainer
from app.application.services.followup_generator import LLMFollowupGenerator
from app.application.services.hallucination_detector import LLMHallucinationDetector
from app.application.services.ingestion_service import DocumentIngestionService
from app.application.services.llm_service import OllamaLLMService
from app.application.services.multi_doc_synthesizer import MultiDocSynthesizer
from app.application.services.prompt_builder import Qwen3PromptBuilder
from app.application.services.query_rewriter import LLMQueryRewriter
from app.application.services.rag_service import Qwen3RAGService
from app.application.services.retrieval_service import VectorRetrievalService
from app.core.logging import configure_logging, get_logger
from app.infrastructure.config import Settings, get_settings
from app.infrastructure.database.repositories import (
    SqlAlchemyChunkRepository,
    SqlAlchemyDocumentRepository,
)
from app.infrastructure.database.sqlite import (
    create_sqlite_engine,
    create_sqlite_session_factory,
)
from app.infrastructure.document_processing.chunk_service import ChunkService
from app.infrastructure.document_processing.pdf_reader_service import PDFReaderService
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

    # ── Infrastructure ────────────────────────────────────────────────────────

    @cached_property
    def sqlite_engine(self) -> Engine:
        return create_sqlite_engine(self.settings)

    @cached_property
    def sqlite_session_factory(self) -> sessionmaker[Session]:
        return create_sqlite_session_factory(self.settings, engine=self.sqlite_engine)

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
    def ocr_engine(self) -> Any:
        from app.infrastructure.document_processing.ocr_engine import OCREngine
        return OCREngine()

    @cached_property
    def table_extractor(self) -> Any:
        from app.infrastructure.document_processing.table_extractor import TableExtractor
        return TableExtractor()

    @cached_property
    def figure_extractor(self) -> Any:
        from app.infrastructure.document_processing.figure_extractor import FigureExtractor
        return FigureExtractor(output_dir=self.settings.dataset_directory / "figures")

    @cached_property
    def entity_extractor(self) -> Any:
        from app.infrastructure.document_processing.entity_extractor import EntityExtractor
        return EntityExtractor()

    @cached_property
    def knowledge_graph_builder(self) -> Any:
        from app.infrastructure.document_processing.knowledge_graph import KnowledgeGraphBuilder
        return KnowledgeGraphBuilder()

    @cached_property
    def semantic_chunker(self) -> Any:
        from app.infrastructure.document_processing.semantic_chunker import SemanticChunker
        return SemanticChunker()

    @cached_property
    def near_duplicate_detector(self) -> Any:
        from app.infrastructure.document_processing.near_duplicate import NearDuplicateDetector
        return NearDuplicateDetector()

    @cached_property
    def background_job_worker(self) -> Any:
        from app.infrastructure.document_processing.batch_jobs import BackgroundJobWorker
        return BackgroundJobWorker(container=self)

    @cached_property
    def workflow_engine(self) -> Any:
        from app.application.agents.workflow_engine import WorkflowEngine
        return WorkflowEngine(container=self)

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

    # ── Core RAG services ─────────────────────────────────────────────────────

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

    # ── Advanced AI enrichment services (feature-flag guarded) ───────────────

    @cached_property
    def query_rewriter(self) -> LLMQueryRewriter | None:
        if not self.settings.enable_query_rewriting:
            return None
        return LLMQueryRewriter(llm_service=self.llm_service, logger=self.logger)

    @cached_property
    def answer_verifier(self) -> LLMAnswerVerifier | None:
        if not self.settings.enable_verification:
            return None
        return LLMAnswerVerifier(llm_service=self.llm_service, logger=self.logger)

    @cached_property
    def hallucination_detector(self) -> LLMHallucinationDetector | None:
        if not self.settings.enable_hallucination_detection:
            return None
        return LLMHallucinationDetector(llm_service=self.llm_service, logger=self.logger)

    @cached_property
    def followup_generator(self) -> LLMFollowupGenerator | None:
        if not self.settings.enable_followup_questions:
            return None
        return LLMFollowupGenerator(llm_service=self.llm_service, logger=self.logger)

    @cached_property
    def multi_doc_synthesizer(self) -> MultiDocSynthesizer | None:
        if not self.settings.enable_multi_doc_synthesis:
            return None
        return MultiDocSynthesizer(llm_service=self.llm_service, logger=self.logger)

    @cached_property
    def confidence_explainer(self) -> ConfidenceExplainer:
        return ConfidenceExplainer(logger=self.logger)

    @cached_property
    def adaptive_retrieval(self) -> AdaptiveRetrievalService | None:
        if not self.settings.enable_adaptive_retrieval:
            return None
        return AdaptiveRetrievalService(
            base_top_k=self.settings.top_k_retrieval,
            logger=self.logger,
        )

    # ── RAG orchestrator ──────────────────────────────────────────────────────

    @cached_property
    def rag_service(self) -> Qwen3RAGService:
        return Qwen3RAGService(
            retrieval_service=self.retrieval_service,
            prompt_builder=self.prompt_builder,
            llm_service=self.llm_service,
            cache_service=self.cache_service,
            query_rewriter=self.query_rewriter,
            answer_verifier=self.answer_verifier,
            hallucination_detector=self.hallucination_detector,
            followup_generator=self.followup_generator,
            multi_doc_synthesizer=self.multi_doc_synthesizer,
            confidence_explainer=self.confidence_explainer,
            adaptive_retrieval=self.adaptive_retrieval,
            logger=self.logger,
            session_factory=self.sqlite_session_factory,
        )


def build_container(settings: Settings | None = None) -> AppContainer:
    """Build a container using explicit settings or the cached environment settings."""
    resolved_settings = settings or get_settings()
    return AppContainer(settings=resolved_settings)
