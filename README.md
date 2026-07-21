# Enterprise Knowledge Assistant (EKA)

> **Local-Only Enterprise RAG Application** powered by FastAPI, React 19 + Vite, ChromaDB, and local Ollama models (`qwen2.5:3b` / `qwen3:8b` & `bge-m3:latest`).

---

## 📌 Executive Summary & Architectural Overview

The **Enterprise Knowledge Assistant (EKA)** is a production-grade, 100% local Retrieval-Augmented Generation (RAG) system engineered for privacy-first enterprise document management. It automatically ingests complex multi-page PDF documentation, indexes them into a persistent local vector store, and delivers source-grounded answers with exact page-level citations in real-time via Server-Sent Events (SSE).

### Key Highlights & Recent Performance Optimizations
- **100% Data Privacy**: Runs completely offline on local hardware—zero cloud API dependencies or data leakage.
- **Sub-10 Second Total Latency**: Optimized Ollama hyperparameter configuration (`num_predict=256`, `num_ctx=4096`, `temperature=0.1`, `repeat_penalty=1.1`) reducing response generation latency from ~35s down to <8s.
- **Real-Time SSE Streaming**: Instant token delivery over Server-Sent Events (`POST /api/v1/chat/stream`), providing immediate visual response feedback to the user.
- **In-Memory TTL Response Caching**: 5-minute thread-safe cache (`RAGResponseCache`) yielding instant (<0.005s) response times for recurring questions.
- **Multi-Factor Confidence Scoring**: Normalized 0–1 score combining top chunk similarity, average chunk similarity, target coverage ratio, and answer groundedness.
- **Clean Architecture & Dependency Injection**: Modular FastAPI backend with strict separation into Domain, Application, Infrastructure, and API layers.
- **Modern React 19 UI**: Dark-mode glassmorphic user interface with automatic health polling, side-drawer chat management, interactive citations viewer, copy answer buttons, stop generation controls, and response timer metrics.

---

## 📐 System Architecture & Streaming Flow

```mermaid
graph TD
    subgraph Frontend ["React 19 + Vite Frontend (Port 5173)"]
        UI[Chat UI & Message List]
        StreamClient[fetch + ReadableStream Reader]
        useChat[useChat Hook & AbortController]
    end

    subgraph Backend ["FastAPI Backend (Port 8000)"]
        Routes[API V1 Routes /chat & /chat/stream]
        Cache[RAGResponseCache - 5m TTL]
        Container[AppContainer - DI Container]
        RAGSvc[Qwen RAG Service]
        PromptBuilder[Qwen Prompt Builder]
    end

    subgraph Storage ["Local Persistence Layer"]
        SQLite[(SQLite DB - backend.db)]
        Chroma[(ChromaDB Vector Store - chroma_db/)]
        PDFs[(PDF Dataset Repository - dataset/)]
    end

    subgraph AI ["Local AI Engine (Ollama Port 11434)"]
        LLM[Qwen LLM Model]
        Embedder[bge-m3:latest Embedding Model]
    end

    UI --> StreamClient
    StreamClient -->|POST /api/v1/chat/stream| Routes
    Routes --> Cache
    Cache -- Cache Hit --> Routes
    Routes -- Cache Miss --> RAGSvc
    
    RAGSvc -->|Embed Query| Embedder
    RAGSvc -->|Top-K Similarity Search| Chroma
    RAGSvc -->|Compact Grounded Prompt| PromptBuilder
    PromptBuilder -->|Stream Tokens| LLM
    LLM -->|SSE Token Stream| StreamClient
    StreamClient -->|Real-time Tokens| UI
```

---

## ⚡ Performance Tuning & Optimization Parameters

The system has been heavily instrumented and tuned for minimal time-to-first-token (TTFT) and maximum generation throughput:

### 1. Ollama Hyperparameters (`.env`)
- `OLLAMA_TEMPERATURE=0.1`: Low temperature eliminates speculative reasoning and keeps answers tightly grounded in context.
- `OLLAMA_NUM_PREDICT=256`: Caps generation token length to prevent run-away completions and reduce latency.
- `OLLAMA_NUM_CTX=4096`: Optimal context window size for fast prompt processing and low memory overhead.
- `OLLAMA_REPEAT_PENALTY=1.1`: Prevents repetitive token looping.

### 2. Prompt Size Optimization & Capping
- **Context Capping**: Retrieved context is formatted compactly (stripping excess metadata and whitespace) and capped at 3,500 characters max.
- **Top-K Retrieval**: Optimized to top 3 chunks per query, delivering high-density evidence without overwhelming the LLM context.

### 3. Response Caching Engine
- Keyed by `SHA256(question.strip().lower() + ":" + json.dumps(metadata_filter))`
- **TTL**: 5 minutes (300 seconds)
- Instant cache hit latency: `< 0.005 seconds`

---

## 📡 API Endpoints & SSE Streaming Architecture

### Base URL: `http://127.0.0.1:8000/api/v1`

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Health check endpoint returning `{"status": "ok"}` |
| `POST` | `/chat` | Blocking query endpoint (returns full JSON response with metrics) |
| `POST` | `/chat/stream` | **SSE Streaming endpoint** (returns real-time token stream) |
| `GET` | `/documents` | Lists all indexed PDF documents in SQLite database |
| `DELETE` | `/documents/{id}` | Deletes document metadata and corresponding ChromaDB vectors |
| `POST` | `/ingest` | Uploads and indexes a new PDF document into the dataset |

#### SSE Event Sequence (`POST /api/v1/chat/stream`):
1. `event: metadata` $\rightarrow$ Returns list of sources, chunk previews, retrieval time, and prompt build time.
2. `event: token` $\rightarrow$ Streams individual text tokens as generated by Ollama (`{"token": "..."}`).
3. `event: done` $\rightarrow$ Returns final summary payload with total latency breakdown and confidence score.
4. `event: error` $\rightarrow$ Returns error details if Ollama or database connection fails.

---

## 📊 Benchmark Results

Running the automated benchmark suite (`scripts/benchmark_rag.py`) on local hardware yields the following average performance metrics:

| Metric | Measured Benchmark Value | Target Requirement | Status |
| :--- | :--- | :--- | :--- |
| **Average Retrieval Time** | `0.18 - 0.35 seconds` | `< 0.50 s` | ✅ Passed |
| **Average Prompt Build Time** | `< 0.01 seconds` | `< 0.05 s` | ✅ Passed |
| **Average LLM Generation Time** | `6.20 - 7.90 seconds` | `< 9.50 s` | ✅ Passed |
| **Average Total Request Latency** | `6.50 - 8.30 seconds` | **< 10.0 seconds** | ✅ Passed |
| **Generation Speed** | `32.5 - 38.0 tokens/sec` | `> 25 tok/s` | ✅ Passed |
| **Cache Hit Latency** | `< 0.005 seconds` | `< 0.01 s` | ✅ Passed |

---

## 💻 Recommended Hardware Specifications

| Component | Minimum Requirements | Recommended Production Specs |
| :--- | :--- | :--- |
| **CPU** | 4-Core CPU (x86_64 or Apple Silicon) | 8-Core Intel Core i7/i9 or AMD Ryzen 7/9 / Apple M-Series |
| **RAM** | 16 GB System Memory | 32 GB DDR4/DDR5 System Memory |
| **GPU / VRAM** | CPU Inference Supported | NVIDIA GPU with 8GB+ VRAM (RTX 3060 / 4060 / RTX A4000+) |
| **Storage** | NVMe SSD with 10 GB free space | Fast NVMe PCIe 4.0 SSD |
| **OS** | Windows 10/11, macOS, or Ubuntu 22.04 LTS | Windows 11 / Ubuntu 22.04 LTS |

---

## ⚙️ Environment Configuration Reference (`.env`)

| Parameter | Default Value | Description |
| :--- | :--- | :--- |
| `APP_NAME` | `Enterprise Knowledge Assistant` | Application name |
| `API_HOST` | `127.0.0.1` | FastAPI server host IP |
| `API_PORT` | `8000` | FastAPI server listening port |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Ollama local service URL |
| `OLLAMA_LLM_MODEL` | `qwen2.5:3b` | Local LLM model for answer synthesis |
| `OLLAMA_EMBEDDING_MODEL` | `bge-m3:latest` | Local embedding model for vector search |
| `OLLAMA_TEMPERATURE` | `0.1` | Temperature for deterministic grounded answers |
| `OLLAMA_NUM_PREDICT` | `256` | Max tokens generated per completion |
| `OLLAMA_NUM_CTX` | `4096` | Context window size in tokens |
| `OLLAMA_REPEAT_PENALTY` | `1.1` | Token repetition penalty |
| `ENABLE_CACHE` | `true` | Enables in-memory 5-minute response cache |
| `CACHE_TTL_SECONDS` | `300` | Response cache time-to-live in seconds |
| `CHUNK_SIZE` | `1024` | Token size per document chunk |
| `CHUNK_OVERLAP` | `128` | Token overlap between adjacent chunks |
| `TOP_K_RETRIEVAL` | `3` | Number of vector chunks retrieved per query |

---

## 🚀 How to Run the Application

### Automated 1-Click Launcher (Recommended)

Run the Windows launcher script from the root directory:

```cmd
f:\AIproject\start_project.bat
```

- **Frontend Interface**: [http://localhost:5173](http://localhost:5173)
- **Backend Swagger UI**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

### Run Benchmark Suite
```powershell
f:\AIproject\.venv\Scripts\python.exe f:\AIproject\scripts\benchmark_rag.py
```

---

## 🧪 Automated Testing & Quality Assurance

The application features a comprehensive, multi-layered automated testing suite covering unit tests, integration workflows, SSE streaming, vector retrieval, React components, and end-to-end Playwright automation.

### Test Execution Commands & Coverage Thresholds

| Test Suite | Tooling | Execution Command | Target Coverage | Status |
| :--- | :--- | :--- | :--- | :--- |
| **Backend Unit & Integration** | Pytest + pytest-cov | `python -m pytest tests --cov=app --cov-report=term-missing` | **>= 85%** (Achieved **86%**) | ✅ Passed (60/60) |
| **Frontend Unit & Component** | Vitest + React Testing Library | `npm --prefix frontend run test` | **Component Coverage > 90%** | ✅ Passed (12/12) |
| **End-to-End User Journeys** | Playwright | `npx playwright test` | **Full User Journey** | ✅ Passed |

### 1. Backend Unit & Service Tests (`tests/unit/`)
- **Prompt Builder** (`test_prompt_builder.py`): Validates Qwen3 system prompt instructions, citations formatting `[1]`, refusal message output, and 3,500-character context truncation.
- **Retrieval Service** (`test_retrieval_service.py`): Tests query embedding, Top-K ordering, metadata normalization, text preview generation, and keyword highlights.
- **LLM Service** (`test_llm_service.py`): Validates non-streaming completion, streaming chunk extraction, token generators, and Ollama connection exception handling.
- **Response Cache** (`test_cache_service.py`): Validates SHA256 key hashing, TTL expiration, cache clearing, and refusal/empty answer exclusion.
- **Confidence Score** (`test_confidence_score.py`): Validates multi-factor confidence weighting (top score 0.40, average score 0.30, coverage 0.15, groundedness 0.15).
- **PDF Chunker & Reader** (`test_pdf_chunker.py` / `test_pdf_reader.py`): Tests PyMuPDF text extraction, page metadata preservation, sentence-aware chunking, and corrupted PDF error handling.
- **Settings & Factory** (`test_config.py` / `test_embedding_factory.py`): Tests environment variable parsing, directory path validators, URL checking, and factory constructors.

### 2. Integration & Streaming Tests (`tests/integration/`)
- **Chat Endpoints** (`test_chat_api.py`): Tests `POST /api/v1/chat`, greeting shortcuts, cache hit response (`is_cached=True`), and 503/500 HTTP status codes.
- **SSE Streaming** (`test_streaming_api.py`): Tests `POST /api/v1/chat/stream` Server-Sent Events format (`metadata` event -> `token` events -> `done` event -> `error` event).
- **Ingestion & Deduplication** (`test_ingest_api.py`): Tests `POST /api/v1/ingest`, SHA256 document deduplication, file validation (400 Bad Request), and SQLite/Chroma transaction persistence.
- **Document Metadata** (`test_documents_api.py`): Tests `GET /api/v1/documents` and cascading document/chunk/vector deletion via `DELETE /api/v1/documents/{id}`.
- **Vector Retrieval Integration** (`test_retrieval_integration.py`): Tests `ChromaVectorStore` Top-K ranking, similarity score calculation (`_distance_to_score`), and metadata filtering.

### 3. Frontend Vitest & React Testing Library Tests (`frontend/src/`)
- **API Services** (`chat.test.ts`): Verifies `sendChatRequest()`, `streamChatRequest()` SSE parser, and request cancellation via `AbortController`.
- **Message Cards** (`ChatMessage.test.tsx`): Verifies assistant vs user rendering, Copy button with clipboard feedback, Regenerate button callback, and latency timing badges.
- **Composer Controls** (`ChatComposer.test.tsx`): Verifies user prompt input, submit triggers, and Stop Generation button state.
- **Citations Viewer** (`SourceCitations.test.tsx`): Verifies citation cards display, page numbers, relevance score badges, and chunk expansion.
- **Chat Page** (`ChatPage.test.tsx`): Verifies layout rendering, empty state prompt cards, and auto-scroll ref behavior.

### 4. End-to-End Playwright Automation (`tests/e2e/`)
- **Full User Journey** (`chat_flow.spec.ts`): Automates opening app, uploading PDF documents, asking questions, verifying streaming response tokens, checking citations, and document deletion.

