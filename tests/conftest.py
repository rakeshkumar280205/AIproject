import sys
from pathlib import Path

# Ensure backend directory is in sys.path for app module imports
backend_dir = Path(__file__).resolve().parent.parent / "backend"
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

import fitz  # PyMuPDF
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.api.dependencies import get_container
from app.application.container import AppContainer
from app.application.services.cache_service import RAGResponseCache
from app.application.services.ingestion_service import DocumentIngestionService
from app.application.services.llm_service import OllamaLLMService
from app.application.services.prompt_builder import Qwen3PromptBuilder
from app.application.services.rag_service import Qwen3RAGService
from app.application.services.retrieval_service import VectorRetrievalService
from app.domain.models.vector_store import VectorMatch, VectorRecord
from app.infrastructure.config import Settings
from app.infrastructure.database.models import Base
from app.infrastructure.database.repositories.chunk_repository import SqlAlchemyChunkRepository
from app.infrastructure.database.repositories.document_repository import SqlAlchemyDocumentRepository
from app.infrastructure.document_processing.chunk_service import ChunkService
from app.infrastructure.document_processing.pdf_reader_service import PDFReaderService
from app.infrastructure.vectorstores.vector_store import VectorStore
from app.application.startup import create_application


# --- Mock Objects ---

@dataclass
class MockOllamaCompletion:
    text: str


@dataclass
class MockOllamaChunk:
    text: str


class DummyOllamaLLM:
    """Mock Ollama LLM implementation for testing."""

    def __init__(self, response_text: str = "This is a mocked answer [1].") -> None:
        self.response_text = response_text
        self.last_prompt: str | None = None
        self.last_kwargs: dict[str, Any] = {}

    def complete(self, prompt: str, **kwargs: object) -> MockOllamaCompletion:
        self.last_prompt = prompt
        self.last_kwargs = dict(kwargs)
        return MockOllamaCompletion(text=self.response_text)

    def stream_complete(self, prompt: str, **kwargs: object) -> list[MockOllamaChunk]:
        self.last_prompt = prompt
        self.last_kwargs = dict(kwargs)
        tokens = self.response_text.split(" ")
        return [MockOllamaChunk(text=f"{token} " if i < len(tokens) - 1 else token) for i, token in enumerate(tokens)]


class DummyEmbeddingModel:
    """Mock Ollama Embedding Model implementation for testing."""

    def __init__(self, dimension: int = 8) -> None:
        self.dimension = dimension

    def get_text_embedding(self, text: str) -> list[float]:
        return [0.1] * self.dimension

    def get_text_embedding_batch(self, texts: list[str], show_progress: bool = False) -> list[list[float]]:
        return [[0.1] * self.dimension for _ in texts]


class InMemoryVectorStore(VectorStore):
    """In-memory thread-safe vector store implementation for unit/integration tests."""

    def __init__(self) -> None:
        self.records: dict[str, VectorRecord] = {}

    def add(self, records: Any, collection: str = "Engineering") -> list[str]:
        added_ids = []
        for record in records:
            self.records[record.id] = record
            added_ids.append(record.id)
        return added_ids

    def search(
        self,
        query_embedding: Any,
        top_k: int,
        metadata_filter: dict[str, str] | None = None,
        collection: str = "Engineering",
    ) -> tuple[VectorMatch, ...]:
        matches = []
        for rec in self.records.values():
            if metadata_filter:
                match = True
                for k, v in metadata_filter.items():
                    if rec.metadata.get(k) != v:
                        match = False
                        break
                if not match:
                    continue
            matches.append(
                VectorMatch(
                    id=rec.id,
                    score=0.92,
                    text=rec.text,
                    metadata=rec.metadata,
                )
            )
        return tuple(matches[:top_k])

    def update(self, records: Any, collection: str = "Engineering") -> None:
        for record in records:
            self.records[record.id] = record

    def delete(
        self,
        ids: Any | None = None,
        metadata_filter: dict[str, str] | None = None,
        collection: str = "Engineering",
    ) -> int:
        deleted = 0
        if ids:
            for rid in list(ids):
                if rid in self.records:
                    del self.records[rid]
                    deleted += 1
        elif metadata_filter:
            to_delete = []
            for rid, rec in self.records.items():
                match = True
                for k, v in metadata_filter.items():
                    if rec.metadata.get(k) != v:
                        match = False
                        break
                if match:
                    to_delete.append(rid)
            for rid in to_delete:
                del self.records[rid]
                deleted += 1
        return deleted

    def get_all(
        self,
        metadata_filter: dict[str, str] | None = None,
        collection: str = "Engineering",
    ) -> list[VectorMatch]:
        matches = []
        for rec in self.records.values():
            if metadata_filter:
                match = True
                for k, v in metadata_filter.items():
                    if rec.metadata.get(k) != v:
                        match = False
                        break
                if not match:
                    continue
            matches.append(
                VectorMatch(
                    id=rec.id,
                    score=0.0,
                    text=rec.text,
                    metadata=rec.metadata,
                )
            )
        return matches


# --- Pytest Fixtures ---

@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    """Settings fixture using temporary directories."""
    return Settings(
        dataset_directory=tmp_path / "dataset",
        chroma_persist_directory=tmp_path / "chroma_db",
        sqlite_database_path=tmp_path / "test_backend.db",
        log_directory=tmp_path / "logs",
        enable_cache=True,
        cache_ttl_seconds=300,
        chunk_size=512,
        chunk_overlap=64,
        top_k_retrieval=3,
        app_env="testing",
        debug=True,
    )


from sqlalchemy.pool import StaticPool

@pytest.fixture
def sqlite_engine():
    """In-memory SQLite engine for testing."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def sqlite_session_factory(sqlite_engine):
    """Session factory for the in-memory SQLite database."""
    return sessionmaker(bind=sqlite_engine, autoflush=False, autocommit=False, expire_on_commit=False)


@pytest.fixture
def sqlite_session(sqlite_session_factory) -> Generator[Session, None, None]:
    """Single SQLite session for unit test usage."""
    session = sqlite_session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def mock_ollama_llm() -> DummyOllamaLLM:
    return DummyOllamaLLM()


@pytest.fixture
def mock_embedding_model() -> DummyEmbeddingModel:
    return DummyEmbeddingModel()


@pytest.fixture
def in_memory_vector_store() -> InMemoryVectorStore:
    return InMemoryVectorStore()


@pytest.fixture
def mock_container(
    test_settings: Settings,
    sqlite_session_factory,
    mock_ollama_llm: DummyOllamaLLM,
    mock_embedding_model: DummyEmbeddingModel,
    in_memory_vector_store: InMemoryVectorStore,
) -> AppContainer:
    """Fully configured AppContainer fixture with mocked components."""
    pdf_reader = PDFReaderService()
    chunk_service = ChunkService(settings=test_settings)
    doc_repo = SqlAlchemyDocumentRepository(session_factory=sqlite_session_factory)
    chunk_repo = SqlAlchemyChunkRepository(session_factory=sqlite_session_factory)

    ingestion_service = DocumentIngestionService(
        pdf_reader=pdf_reader,
        chunk_service=chunk_service,
        embedding_model=mock_embedding_model,
        vector_store=in_memory_vector_store,
        document_repository=doc_repo,
        chunk_repository=chunk_repo,
        session_factory=sqlite_session_factory,
    )

    retrieval_service = VectorRetrievalService(
        embedding_model=mock_embedding_model,
        vector_store=in_memory_vector_store,
        settings=test_settings,
    )

    prompt_builder = Qwen3PromptBuilder(model_name="qwen3")
    llm_service = OllamaLLMService(llm=mock_ollama_llm, model_name=test_settings.ollama_llm_model)
    cache_service = RAGResponseCache(enabled=test_settings.enable_cache, ttl_seconds=test_settings.cache_ttl_seconds)

    rag_service = Qwen3RAGService(
        retrieval_service=retrieval_service,
        prompt_builder=prompt_builder,
        llm_service=llm_service,
        cache_service=cache_service,
        session_factory=sqlite_session_factory,
    )

    container = AppContainer(settings=test_settings)
    container.__dict__["sqlite_engine"] = sqlite_engine
    container.__dict__["sqlite_session_factory"] = sqlite_session_factory
    container.__dict__["pdf_reader_service"] = pdf_reader
    container.__dict__["chunk_service"] = chunk_service
    container.__dict__["document_repository"] = doc_repo
    container.__dict__["chunk_repository"] = chunk_repo
    container.__dict__["vector_store"] = in_memory_vector_store
    container.__dict__["embedding_model"] = mock_embedding_model
    container.__dict__["ingestion_service"] = ingestion_service
    container.__dict__["retrieval_service"] = retrieval_service
    container.__dict__["prompt_builder"] = prompt_builder
    container.__dict__["llm_service"] = llm_service
    container.__dict__["cache_service"] = cache_service
    container.__dict__["rag_service"] = rag_service
    return container


@pytest.fixture
def test_client(mock_container: AppContainer) -> TestClient:
    """FastAPI TestClient with overridden container dependency."""
    app = create_application(mock_container)
    app.state.container = mock_container
    app.dependency_overrides[get_container] = lambda: mock_container
    return TestClient(app)


@pytest.fixture
def create_sample_pdf(tmp_path: Path):
    """Helper fixture to create a valid sample PDF file for testing."""
    def _create(filename: str = "sample_test.pdf", page_text: str = "This is a test document content for RAG pipeline testing.") -> Path:
        pdf_path = tmp_path / filename
        doc = fitz.open()
        page = doc.new_page()
        page.insert_text((50, 50), page_text)
        doc.save(str(pdf_path))
        doc.close()
        return pdf_path

    return _create
