# Project Structure

This repository is organized as a local-only monorepo for an Enterprise Knowledge Assistant MVP.

## Root Layout

- `backend/` - FastAPI service, LlamaIndex orchestration, Ollama integration, ChromaDB access, SQLite metadata, and backend application layers.
- `frontend/` - React + TypeScript + TailwindCSS UI for chat, document discovery, and answer review.
- `dataset/` - Source PDFs and other confidential input documents for ingestion.
- `chroma_db/` - Local ChromaDB persistence directory.
- `logs/` - Structured application logs and runtime diagnostics.
- `scripts/` - Local utility scripts for ingest, reset, and maintenance tasks.
- `docs/` - Architecture notes and project documentation.
- `tests/` - End-to-end, integration, and unit tests.

## Backend Tree

- `backend/README.md` - Backend-specific setup notes and dependency explanations.
- `backend/pyproject.toml` - Project metadata plus Ruff, Black, and test configuration.
- `backend/requirements.txt` - Runtime and development dependency list.
- `backend/.env.example` - Local environment variable template.
- `backend/app/main.py` - FastAPI entrypoint and ASGI application export.
- `backend/app/application/container.py` - Dependency injection container and factory wiring.
- `backend/app/application/startup.py` - Application factory, lifespan hooks, and middleware setup.
- `backend/app/core/logging/config.py` - Structured JSON logging configuration.
- `backend/app/infrastructure/config/config.py` - Typed settings, validation, and `.env` loading.
- `backend/app/api/v1/routes/health.py` - Health-check endpoint.
- `backend/app/domain/models/document.py` - Document domain model.
- `backend/app/domain/repositories/document_repository.py` - Repository contract for document persistence.
- `backend/app/domain/services/ingestion_service.py` - Ingestion service contract.
- `backend/app/infrastructure/database/sqlite.py` - SQLite engine and session factory helpers.
- `backend/app/infrastructure/vectorstores/chroma_store.py` - ChromaDB client factory.
- `backend/app/infrastructure/llm/ollama.py` - Ollama LLM and embedding factories.
- `backend/app/infrastructure/document_processing/pdf.py` - PDF extraction helper built on PyMuPDF.
- `backend/app/utils/paths.py` - Filesystem helper utilities.

## Frontend Tree

- `frontend/public/` - Static public assets served by Vite.
- `frontend/src/assets/` - Frontend assets such as icons and images.
- `frontend/src/components/` - Reusable UI components.
- `frontend/src/features/` - Feature-oriented UI slices.
- `frontend/src/hooks/` - Shared React hooks.
- `frontend/src/pages/` - Page-level UI compositions.
- `frontend/src/services/` - Frontend data access and API client modules.
- `frontend/src/styles/` - Tailwind entry points and shared styling assets.
- `frontend/src/types/` - Frontend TypeScript types and interfaces.

## Placeholder Files

The following placeholder files exist only to preserve empty folders until implementation is added:

- `frontend/public/.gitkeep`
- `frontend/src/assets/.gitkeep`
- `frontend/src/components/.gitkeep`
- `frontend/src/features/.gitkeep`
- `frontend/src/hooks/.gitkeep`
- `frontend/src/pages/.gitkeep`
- `frontend/src/services/.gitkeep`
- `frontend/src/styles/.gitkeep`
- `frontend/src/types/.gitkeep`
- `dataset/.gitkeep`
- `chroma_db/.gitkeep`
- `logs/.gitkeep`
- `scripts/.gitkeep`
- `tests/.gitkeep`

## Notes

The backend scaffold is now generated and ready for the next implementation slice.
