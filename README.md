# Enterprise Knowledge Assistant (EKA)
# — Professional Portfolio Documentation —

> **A production-grade, 100% local Retrieval-Augmented Generation (RAG) system built for privacy-first enterprise document intelligence.**

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat&logo=python)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?style=flat&logo=fastapi)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-19-61DAFB?style=flat&logo=react)](https://react.dev)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.9-3178C6?style=flat&logo=typescript)](https://typescriptlang.org)
[![Ollama](https://img.shields.io/badge/Ollama-Local_LLM-black?style=flat)](https://ollama.ai)
[![ChromaDB](https://img.shields.io/badge/ChromaDB-Vector_Store-orange?style=flat)](https://chromadb.com)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=flat&logo=docker)](https://docker.com)
[![License](https://img.shields.io/badge/License-MIT-green?style=flat)](LICENSE)

---

## 📋 Table of Contents

1. [Executive Summary](#executive-summary)
2. [Technology Stack](#technology-stack)
3. [Architecture Overview](#architecture-overview)
4. [Project Structure](#project-structure)
5. [Features](#features)
6. [Quick Start](#quick-start)
7. [API Reference](#api-reference)
8. [Configuration](#configuration)
9. [Monitoring & Observability](#monitoring--observability)
10. [Docker Deployment](#docker-deployment)
11. [CI/CD Pipeline](#cicd-pipeline)
12. [Performance](#performance)
13. [Roadmap](#roadmap)
14. [Troubleshooting](#troubleshooting)
15. [Contributing](#contributing)

---

## Executive Summary

The **Enterprise Knowledge Assistant (EKA)** transforms static PDF document libraries into an interactive, source-grounded question-answering system — entirely on-premise. Zero cloud dependencies. Zero data leakage.

### What it does

| Capability | Description |
|-----------|-------------|
| 🤖 **AI Workflows & Agents** | Multi-agent framework (Planner, Executor, Verifier, Summarizer, Reporter) |
| 🛠️ **Tool Calling Registry** | 14 unified enterprise tools for document, table, graph, and metadata search |
| 📋 **Prompt Library & Workspace** | Reusable templates, categories, tags, personal workspace, and favorites |
| 👥 **Human-in-the-Loop Approvals**| Content draft review queue with approval, rejection, and revision history |
| 📊 **Token & Cost Analytics** | Real-time token tracking, execution duration, and USD cost dashboard |
| 📄 **Intelligent Ingestion** | OCR scanned PDF detection, table parsing, figure extraction, and Knowledge Graph |
| 🔍 **Hybrid Retrieval** | BM25 + vector search with Cross-Encoder re-ranking |
| 🤖 **Local LLM Generation** | Powered by Qwen 2.5 via Ollama — no API keys needed |
| 📡 **Real-time Streaming** | Server-Sent Events deliver token-by-token responses |
| 📊 **Confidence Scoring** | 6-factor composite confidence with human-readable explanation |
| 🔎 **Hallucination Detection** | Atomic claim cross-referencing against retrieved sources |
| ✅ **Answer Verification** | LLM self-evaluation for faithfulness scoring |
| 📚 **Multi-doc Synthesis** | Cross-document comparison and synthesis |
| 💬 **Conversation Memory** | Rolling summarization persisted per chat session |
| 🔒 **RBAC Security** | JWT authentication with Admin/Engineer/Operator roles |
| 📈 **Prometheus Monitoring** | 22 production-grade metrics |
| 🐳 **Full Containerization** | Docker Compose with HTTPS, health checks, and volumes |

### Why This Project Matters

> Most enterprise AI projects send sensitive documents to OpenAI or other cloud providers. EKA proves that **enterprise-grade RAG can be fully local, accurate, and production-ready** — making it viable for regulated industries (finance, healthcare, defence, legal) where cloud AI is prohibited.

---

## Technology Stack

### Backend

| Technology | Version | Purpose |
|-----------|---------|---------|
| **Python** | 3.12 | Runtime |
| **FastAPI** | 0.115 | Async REST API + SSE streaming |
| **LlamaIndex** | 0.12 | RAG orchestration framework |
| **Ollama** | Latest | Local LLM inference server |
| **Qwen 2.5:3b** | 3B params | Primary language model |
| **bge-m3** | — | Multilingual embedding model |
| **ChromaDB** | 0.6 | Persistent vector store |
| **SQLAlchemy** | 2.0 | ORM for SQLite |
| **SQLite** | — | Metadata & conversation store |
| **PyMuPDF** | 1.25 | PDF parsing, OCR, page rendering |
| **Prometheus Client** | — | Metrics instrumentation |
| **Loguru** | 0.7 | Structured logging |
| **Pydantic Settings** | 2.8 | Environment-driven configuration |
| **python-jose** | — | JWT token creation/validation |
| **passlib** | — | Password hashing (bcrypt) |

### Frontend

| Technology | Version | Purpose |
|-----------|---------|---------|
| **React** | 19 | UI framework |
| **TypeScript** | 5.9 | Type safety |
| **Vite** | 7.1 | Build tooling + dev server |
| **Tailwind CSS** | 3.4 | Utility-first styling |
| **react-markdown** | 10.1 | Markdown rendering |
| **remark-gfm** | 4.0 | GitHub Flavoured Markdown |
| **Axios** | 1.11 | HTTP client |
| **Lucide React** | 0.542 | Icon library |

### Infrastructure

| Technology | Version | Purpose |
|-----------|---------|---------|
| **Docker** | 24.x | Containerisation |
| **Docker Compose** | v2 | Multi-service orchestration |
| **Nginx** | 1.27 | Reverse proxy + TLS termination |
| **GitHub Actions** | — | CI/CD pipeline |
| **Pytest** | 8.3 | Backend testing |
| **Vitest** | 3.2 | Frontend testing |
| **Ruff** | 0.9 | Python linting |
| **Codecov** | — | Coverage reporting |

---

## Architecture Overview

> See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for full diagrams.

### System Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        User Browser                                  │
└───────────────────────────┬─────────────────────────────────────────┘
                            │ HTTPS :443
┌───────────────────────────▼─────────────────────────────────────────┐
│                     Nginx Reverse Proxy                              │
│              (TLS termination · SSE buffering off)                  │
└──────────┬──────────────────────────────────┬────────────────────────┘
           │ /api/*                           │ /*
┌──────────▼────────────┐       ┌─────────────▼────────────────────────┐
│   FastAPI Backend      │       │   React SPA (Nginx static)           │
│   :8000               │       │   :80                                │
│                       │       └──────────────────────────────────────┘
│  ┌─────────────────┐  │
│  │   RAG Pipeline  │  │
│  │  Query Rewrite  │  │
│  │  Adaptive TopK  │  │
│  │  Hybrid Retrieve│──┼──► ChromaDB :8001
│  │  Multi-Doc Synth│  │
│  │  LLM Generate   │──┼──► Ollama :11434
│  │  Verify+Halluc  │  │
│  │  Follow-up Gen  │  │
│  └─────────────────┘  │
│         │             │
│  ┌──────▼──────────┐  │
│  │  SQLite DB      │  │
│  │  (Users·Chats·  │  │
│  │   Docs·Chunks)  │  │
│  └─────────────────┘  │
└───────────────────────┘
```

### Clean Architecture Layers

```
┌─────────────────────────────────────────────────────────────┐
│  API LAYER          routes/ schemas/ dependencies/          │
│  (HTTP adapters, request validation, SSE events)            │
├─────────────────────────────────────────────────────────────┤
│  APPLICATION LAYER  services/ container/                    │
│  (RAG orchestration, enrichments, caching, DI container)    │
├─────────────────────────────────────────────────────────────┤
│  DOMAIN LAYER       models/ services/ (protocols)           │
│  (Pure business logic, no framework dependencies)           │
├─────────────────────────────────────────────────────────────┤
│  INFRASTRUCTURE     llm/ vectorstores/ database/ config/    │
│  (Ollama, ChromaDB, SQLite, PDF processing)                 │
└─────────────────────────────────────────────────────────────┘
```

---

## Project Structure

```
AIproject/
├── backend/                        # FastAPI backend
│   ├── app/
│   │   ├── api/                    # API layer
│   │   │   ├── v1/routes/          # Endpoint handlers
│   │   │   │   ├── auth.py         # JWT login/register
│   │   │   │   ├── chat.py         # RAG chat + streaming
│   │   │   │   ├── documents.py    # Document CRUD + preview
│   │   │   │   ├── pdf_highlight.py# Citation bounding boxes
│   │   │   │   ├── ingest.py       # PDF upload + indexing
│   │   │   │   ├── health.py       # Liveness probe
│   │   │   │   └── metrics.py      # Prometheus scrape
│   │   │   └── schemas.py          # Pydantic request/response models
│   │   ├── application/
│   │   │   ├── services/           # Core business implementations
│   │   │   │   ├── rag_service.py  # Main RAG pipeline orchestrator
│   │   │   │   ├── retrieval_service.py  # BM25 + vector hybrid
│   │   │   │   ├── prompt_builder.py     # Relevance-ranked prompts
│   │   │   │   ├── llm_service.py        # Ollama wrapper
│   │   │   │   ├── query_rewriter.py     # LLM query optimization
│   │   │   │   ├── answer_verifier.py    # Faithfulness self-eval
│   │   │   │   ├── hallucination_detector.py # Claim cross-reference
│   │   │   │   ├── followup_generator.py # Next-question suggestions
│   │   │   │   ├── multi_doc_synthesizer.py  # Cross-doc synthesis
│   │   │   │   ├── confidence_explainer.py   # Score breakdown
│   │   │   │   ├── adaptive_retrieval.py     # Dynamic top-k
│   │   │   │   ├── cache_service.py      # In-memory TTL cache
│   │   │   │   └── ingestion_service.py  # PDF → chunks → vectors
│   │   │   └── container.py        # Dependency injection container
│   │   ├── domain/
│   │   │   ├── models/             # Pure data models
│   │   │   │   ├── rag.py          # RAGResponse + enrichments
│   │   │   │   ├── retrieval.py    # RetrievalSource/Response
│   │   │   │   └── prompt.py       # PromptBundle
│   │   │   └── services/           # Abstract protocols
│   │   ├── infrastructure/
│   │   │   ├── config/config.py    # Pydantic settings
│   │   │   ├── database/           # SQLAlchemy models + repos
│   │   │   ├── llm/ollama.py       # Ollama LLM factory
│   │   │   ├── vectorstores/       # ChromaDB integration
│   │   │   └── document_processing/# PDF reader, chunker, OCR, watcher
│   │   └── core/
│   │       ├── metrics.py          # 22 Prometheus metrics
│   │       ├── security.py         # JWT + RBAC
│   │       └── logging/            # Structured loguru config
│   ├── requirements.txt
│   └── pyproject.toml
├── frontend/                       # React 19 SPA
│   ├── src/
│   │   ├── components/
│   │   │   ├── ChatMessage.tsx     # Markdown rendering + citations
│   │   │   ├── ChatSidebar.tsx     # Conversation list + search + pin
│   │   │   ├── ChatComposer.tsx    # Input + controls
│   │   │   ├── CitationPanel.tsx   # PDF preview + highlight search
│   │   │   ├── SourceCitations.tsx # Citation cards
│   │   │   └── Login.tsx           # Auth form
│   │   ├── pages/ChatPage.tsx      # Main app shell
│   │   ├── hooks/useChat.ts        # All chat state + actions
│   │   ├── services/api.ts         # Axios API client
│   │   └── types/chat.ts           # TypeScript interfaces
│   ├── Dockerfile
│   └── package.json
├── tests/                          # Test suites
│   ├── unit/                       # 85%+ backend coverage
│   └── integration/                # End-to-end API tests
├── nginx/
│   ├── nginx.conf                  # Reverse proxy config
│   └── generate-certs.sh           # Self-signed TLS
├── scripts/
│   ├── benchmark_quality.py        # Before/after quality comparison
│   └── run_evaluation.py           # 100-question eval framework
├── docker-compose.yml              # Production stack
├── docker-compose.override.yml     # Dev hot-reload overrides
├── .env.docker                     # Container environment
├── .github/workflows/ci.yml        # 7-job CI/CD pipeline
└── docs/                           # Extended documentation
    ├── ARCHITECTURE.md
    ├── API.md
    ├── DEPLOYMENT.md
    └── PERFORMANCE.md
```

---

## Features

### 🔍 Advanced Retrieval Pipeline

| Stage | Technology | Details |
|-------|-----------|---------|
| Query Rewriting | Qwen 2.5 LLM | Rephrases ambiguous questions into retrieval-optimized queries |
| Adaptive Top-K | Rule-based complexity scorer | Simple=2, Standard=3, Multi-concept=6, Synthesis=8 chunks |
| BM25 Retrieval | Pure Python BM25 | Keyword-based lexical recall |
| Vector Search | ChromaDB + bge-m3 | Semantic dense retrieval |
| Score Fusion | Reciprocal Rank Fusion | Merges BM25 and vector rankings |
| Re-ranking | Cross-Encoder | Final neural re-ranking of top-20 candidates |

### 🤖 Advanced AI Enrichments

| Feature | What it does |
|---------|-------------|
| **Query Rewriting** | Makes ambiguous queries retrieval-ready |
| **Multi-doc Synthesis** | Unifies answers from multiple documents |
| **Answer Verification** | LLM self-evaluation: faithfulness score 0–1 |
| **Hallucination Detection** | Claims → source cross-reference → risk level |
| **Follow-up Questions** | Suggests 3 contextual next questions |
| **Confidence Explanation** | 6-factor breakdown with English narrative |
| **Conversation Memory** | Rolling summarization every 4 turns |
| **Adaptive Retrieval** | Query-complexity-based top-k selection |

### 📡 SSE Event Protocol

```
event: rewrite       → {rewritten_question}           (before retrieval)
event: metadata      → {sources, timing, model}       (after retrieval)
event: token         → {token}                         (streaming tokens)
event: done          → {answer, confidence, timing}   (generation complete)
event: verification  → {score, is_faithful, issues}   (post-generation)
event: hallucination → {risk_level, grounded_ratio}   (post-generation)
event: confidence_explanation → {score, label, breakdown}
event: followup      → {questions: [q1, q2, q3]}
```

---

## Quick Start

### Prerequisites

```bash
# Required
docker --version        # 24.x+
docker compose version  # v2.x+

# For development only
python --version        # 3.12
node --version          # 22.x
```

### 1. Clone and Configure

```bash
git clone https://github.com/yourname/enterprise-knowledge-assistant.git
cd enterprise-knowledge-assistant
cp .env.docker .env.local   # Edit SECRET_KEY and model names
```

### 2. Generate TLS Certificates

```bash
# Linux/macOS
chmod +x nginx/generate-certs.sh && ./nginx/generate-certs.sh

# Windows (Git Bash or WSL2)
bash nginx/generate-certs.sh
```

### 3. Start All Services

```bash
docker compose --env-file .env.docker up -d --build
```

### 4. Pull Ollama Models (first time only)

```bash
docker compose exec ollama ollama pull qwen2.5:3b
docker compose exec ollama ollama pull bge-m3:latest
```

### 5. Create Admin User

```bash
curl -X POST https://localhost/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -k \
  -d '{"username":"admin","password":"secure_password","role":"Admin"}'
```

### 6. Open the Application

Navigate to **https://localhost** and log in with your admin credentials.

> **Note**: Accept the self-signed certificate warning in your browser.

---

## API Reference

> Full OpenAPI docs available at `https://localhost/api/docs` when running.

### Authentication

```http
POST /api/v1/auth/register
POST /api/v1/auth/login
```

### Chat

```http
POST /api/v1/chat           → Blocking answer with all enrichments
POST /api/v1/chat/stream    → SSE streaming with real-time tokens
```

### Documents

```http
GET    /api/v1/documents                              → List documents
POST   /api/v1/ingest                                 → Upload + index PDF
DELETE /api/v1/documents/{id}                         → Delete document
GET    /api/v1/documents/{id}/page/{n}/preview        → PDF page image
GET    /api/v1/documents/{id}/page/{n}/highlight      → Citation bounding boxes
```

### Monitoring

```http
GET /api/v1/health    → Liveness check
GET /metrics          → Prometheus metrics (internal only)
```

---

## Configuration

All settings are read from environment variables or `.env` file:

| Variable | Default | Description |
|----------|---------|-------------|
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Ollama server URL |
| `OLLAMA_LLM_MODEL` | `qwen2.5:3b` | Primary generation model |
| `OLLAMA_EMBEDDING_MODEL` | `bge-m3:latest` | Embedding model |
| `CHROMA_PERSIST_DIRECTORY` | `chroma_db` | Vector store path |
| `SQLITE_DATABASE_PATH` | `backend.db` | Metadata database |
| `ENABLE_CACHE` | `true` | Response caching |
| `CACHE_TTL_SECONDS` | `300` | Cache TTL (5 min) |
| `ENABLE_QUERY_REWRITING` | `true` | LLM query rewriting |
| `ENABLE_VERIFICATION` | `true` | Answer faithfulness check |
| `ENABLE_HALLUCINATION_DETECTION` | `true` | Claim cross-referencing |
| `ENABLE_FOLLOWUP_QUESTIONS` | `true` | Follow-up generation |
| `ENABLE_MULTI_DOC_SYNTHESIS` | `true` | Cross-document synthesis |
| `ENABLE_ADAPTIVE_RETRIEVAL` | `true` | Dynamic top-k selection |
| `SECRET_KEY` | *(required)* | JWT signing secret |
| `TOP_K_RETRIEVAL` | `3` | Base retrieval count |

---

## Monitoring & Observability

Access Prometheus metrics at `/metrics` (restricted to internal networks).

| Metric | Type | Description |
|--------|------|-------------|
| `http_requests_total` | Counter | By method, endpoint, status |
| `http_requests_active` | Gauge | Currently active in-flight requests |
| `http_request_duration_seconds` | Histogram | Request latency |
| `rag_retrieval_latency_seconds` | Histogram | Overall document retrieval time |
| `rag_bm25_latency_seconds` | Histogram | BM25 lexical search time |
| `rag_vector_latency_seconds` | Histogram | ChromaDB vector search time |
| `rag_rrf_latency_seconds` | Histogram | Reciprocal Rank Fusion blending time |
| `rag_rerank_latency_seconds` | Histogram | Cross-Encoder re-ranking time |
| `rag_generation_latency_seconds` | Histogram | LLM generation time |
| `rag_total_latency_seconds` | Histogram | End-to-end pipeline |
| `rag_first_token_latency_seconds` | Histogram | Time to first token (TTFT) |
| `rag_cache_hits_total` | Counter | Cache hit count |
| `rag_cache_misses_total` | Counter | Cache miss count |
| `rag_streaming_sessions_active` | Gauge | Live SSE connections |
| `rag_tokens_generated_total` | Counter | Total completion tokens generated |
| `rag_tokens_per_sec` | Summary | Generation throughput |
| `ollama_errors_total` | Counter | LLM error count by type |
| `embedding_errors_total` | Counter | Embedding service error count |
| `retrieval_errors_total` | Counter | Document retrieval failure count |

### Production Observability Files

- **Grafana Dashboard**: `monitoring/grafana_dashboard.json`
- **Prometheus Alert Rules**: `monitoring/prometheus_alerts.yml`
- **Locust Load Test Script**: `scripts/locustfile.py`
- **Automated Load Benchmark**: `scripts/run_load_test.py`

---

## Roadmap

See [docs/ROADMAP.md](docs/ROADMAP.md) for the detailed future roadmap.

### v0.2 (Next)
- [ ] Grafana dashboard for Prometheus metrics
- [ ] Multi-tenancy with organization-level document isolation
- [ ] PDF table and image extraction with vision models
- [ ] Batch ingestion API for bulk document processing
- [ ] API rate limiting per user/role

### v0.3
- [ ] Agent mode with tool use (web search, calculator, code execution)
- [ ] Streaming export (PDF, DOCX answer export)
- [ ] Webhook notifications on document ingestion completion
- [ ] Audit logging for compliance (who asked what, when)

### v1.0
- [ ] Multi-language support (query and documents)
- [ ] Fine-tuning pipeline for domain adaptation
- [ ] High-availability mode (multiple backend replicas)

---

## Troubleshooting

See [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) for the complete guide.

### Common Issues

| Symptom | Likely Cause | Fix |
|---------|-------------|-----|
| `503 Service Unavailable` on `/chat` | Ollama not running | `docker compose restart ollama` |
| Empty sources in response | No documents indexed | POST to `/api/v1/ingest` |
| Slow responses (>15s) | CPU-only inference | Enable GPU or reduce `OLLAMA_NUM_CTX` |
| `401 Unauthorized` | Missing/expired JWT | Re-login to get a fresh token |
| ChromaDB error on startup | Corrupted vector store | `docker compose down -v && up` |

---

## Testing & Quality Assurance Guide

### 1. Running Unit & Integration Tests

```bash
# Run all unit and integration tests
.venv\Scripts\python.exe -m pytest tests/unit tests/integration --tb=short -v

# Run specific test file
.venv\Scripts\python.exe -m pytest tests/unit/test_prompt_builder.py -v
```

### 2. Generating Code Coverage Reports

```bash
# Run tests with coverage and enforce ≥ 85% threshold
.venv\Scripts\python.exe -m pytest tests/unit tests/integration --cov=app --cov-report=term-missing --cov-fail-under=85

# Generate HTML coverage report
.venv\Scripts\python.exe -m pytest tests/unit tests/integration --cov=app --cov-report=html
# View htmlcov/index.html in your browser
```

### 3. Executing the 100-Question Regression Evaluation

```bash
# 1. Generate/verify the 100-question regression dataset
.venv\Scripts\python.exe scripts/generate_regression_dataset.py

# 2. Run automated evaluation against running API
.venv\Scripts\python.exe scripts/run_evaluation.py --api-url http://localhost:8000 --token YOUR_JWT_TOKEN

# Expected Outputs:
#   - evaluation_results.json  (detailed per-question results)
#   - evaluation_summary.csv   (CSV table format)
#   - evaluation_report.md     (formatted markdown metrics report)
```

### 4. Running Performance Regression Tests

```bash
# Measure retrieval, prompt building, and cache hit SLAs
.venv\Scripts\python.exe -m pytest tests/performance/ -v
```

### 5. Frontend & E2E Tests

```bash
# Run Vitest frontend component tests
cd frontend && npm run test

# Run Playwright End-to-End browser tests (requires app running)
npx playwright test tests/e2e/
```

### 6. Expected Test Outputs & Troubleshooting

| Test Suite | Expected Result | Troubleshooting |
|------------|-----------------|-----------------|
| Backend Unit & Integration | 100+ tests passing, 0 failures | Check python venv path and tmp directory permissions |
| Backend Coverage | ≥ 85% overall coverage | Run with `--cov-report=term-missing` to inspect uncovered lines |
| Regression Dataset Eval | Answer Correctness ≥ 4.0/5.0 | Ensure Ollama model `qwen2.5:3b` is loaded and responsive |
| Performance SLAs | Retrieval < 200ms, Cache hit < 5ms | Close memory-heavy background processes |

---

## Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feat/my-feature`
3. Run tests: `.venv/Scripts/python.exe -m pytest tests/unit tests/integration --v`
4. Ensure coverage ≥ 85%: `pytest --cov=app --cov-fail-under=85`
5. Run linting: `ruff check backend/app/ && black --check backend/app/`
6. Open a Pull Request — CI will run all checks automatically

---

*Built with ❤️ for privacy-first enterprise AI. All computation happens locally — your data never leaves your infrastructure.*
