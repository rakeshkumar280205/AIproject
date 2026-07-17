# Backend Project

This backend is structured as a local-only FastAPI service for the Enterprise Knowledge Assistant.

## Virtual Environment

Create and activate a Python 3.12 virtual environment in `backend/` before installing dependencies.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
```

## Dependencies Added

Runtime dependencies:

- `fastapi` - API framework used for the HTTP layer.
- `uvicorn[standard]` - ASGI server for running the FastAPI application locally.
- `python-multipart` - Required for async file upload endpoints such as `/ingest`.
- `pydantic-settings` - Typed configuration loading from `.env` and environment variables.
- `sqlalchemy` - Database abstraction for SQLite persistence.
- `chromadb` - Local vector store persistence for embeddings and retrieval.
- `loguru` - Centralized structured logging with reusable sinks and bound context.
- `llama-index-core` - Core LlamaIndex orchestration primitives for RAG.
- `llama-index-llms-ollama` - Ollama integration for the Qwen3 LLM.
- `llama-index-embeddings-ollama` - Ollama integration for the bge-m3 embedding model.
- `pymupdf` - PDF text extraction for document ingestion.

Development dependencies:

- `black` - Opinionated formatter for Python source.
- `ruff` - Linter and import sorter.
- `pytest` - Test runner for backend tests.
- `httpx` - HTTP client used by API tests and FastAPI test utilities.

## Created Files

- `.gitignore` - Ignores the local virtual environment and generated runtime artifacts.
- `pyproject.toml` - Project metadata and tool configuration for Ruff and Black.
- `requirements.txt` - Install list for runtime and development dependencies.
- `.env.example` - Local environment variable template.
- `app/__init__.py` - Marks the backend application package.
- `app/main.py` - FastAPI application entrypoint.
- `app/application/__init__.py` - Marks the application orchestration package.
- `app/application/container.py` - Dependency injection container.
- `app/application/startup.py` - Application factory and startup wiring.
- `app/core/__init__.py` - Marks the core utilities package.
- `app/core/logging/__init__.py` - Marks the logging subpackage.
- `app/core/logging/config.py` - Centralized Loguru sink configuration and stdlib interception.
- `app/core/logging/logger.py` - Reusable structured logger helper functions.
- `app/core/logging/middleware.py` - FastAPI middleware for API request logging.
- `app/infrastructure/__init__.py` - Marks the infrastructure package.
- `app/infrastructure/config/__init__.py` - Exports typed settings helpers.
- `app/infrastructure/config/config.py` - Typed configuration model, validation, and `.env` loader.
- `app/infrastructure/database/__init__.py` - Exports SQLite helpers.
- `app/infrastructure/database/sqlite.py` - SQLite engine and session factory helpers.
- `app/infrastructure/vectorstores/__init__.py` - Exports ChromaDB helpers.
- `app/infrastructure/vectorstores/chroma_store.py` - ChromaDB client factory.
- `app/infrastructure/llm/__init__.py` - Exports Ollama helpers.
- `app/infrastructure/llm/ollama.py` - Ollama LLM and embedding factories.
- `app/infrastructure/document_processing/__init__.py` - Exports PDF processing helpers.
- `app/infrastructure/document_processing/pdf.py` - PDF text extraction helper.
- `app/domain/__init__.py` - Marks the domain package.
- `app/domain/models/__init__.py` - Exports domain models.
- `app/domain/models/document.py` - Document domain model.
- `app/domain/repositories/__init__.py` - Exports repository contracts.
- `app/domain/repositories/document_repository.py` - Repository contract for document persistence.
- `app/domain/services/__init__.py` - Exports domain services.
- `app/domain/services/ingestion_service.py` - Ingestion service contract.
- `app/utils/__init__.py` - Marks the utilities package.
- `app/utils/paths.py` - Filesystem helper utilities.
- `app/api/v1/routes/health.py` - Health-check route.

The remaining package folders are kept as Python packages so the backend can grow into clean architecture layers without reorganizing the tree later.