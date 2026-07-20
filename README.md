# Enterprise Knowledge Assistant (EKA)

> **Local-Only Enterprise RAG Application** powered by FastAPI, React, ChromaDB, and local Ollama models (`qwen3:8b` & `bge-m3:latest`).

---

## 📌 Project Overview

The **Enterprise Knowledge Assistant** is a privacy-first, 100% local Retrieval-Augmented Generation (RAG) system designed to index enterprise PDF documentation and deliver accurate, source-grounded answers with page-level citations.

All components (LLM, Embeddings, Vector Store, Relational DB, Backend, and Frontend) run completely offline on local hardware—ensuring zero data leakage to cloud APIs.

---

## 🏗️ Technology Stack

### **Frontend**
- **Framework**: React 19 + Vite (TypeScript)
- **Styling**: Tailwind CSS (Dark Mode, Glassmorphism design aesthetics)
- **Icons & UI**: Lucide React, Markdown rendering with GitHub Flavored Markdown (`react-markdown`, `remark-gfm`)
- **HTTP Client**: Axios (configured with base URL fallback and request timeout management)
- **State Management**: Local storage persistence for chat history, custom hooks (`useChat`) for streaming typing animation and health status polling.

### **Backend**
- **Framework**: FastAPI (Python 3.12) with Uvicorn ASGI server
- **Architecture**: Clean Architecture / Dependency Injection pattern (`AppContainer`)
- **Logging**: Loguru structured logging with request correlation IDs and file sinks
- **Configuration**: Pydantic Settings (`pydantic-settings`) loading environment variables from `.env`
- **Database**: SQLite (SQLAlchemy ORM) for document and chunk metadata storage
- **Vector Store**: ChromaDB (Persistent local vector collection)
- **RAG Orchestration**: LlamaIndex Core (`llama-index-core`, `llama-index-llms-ollama`, `llama-index-embeddings-ollama`)

### **AI / Local Models (Ollama)**
- **LLM**: `qwen3:8b` (Qwen3 8-Billion parameter local model)
- **Embedding Model**: `bge-m3:latest` (BAAI BGE-M3 multi-lingual embeddings)
- **Ollama Endpoint**: `http://127.0.0.1:11434`

---

## 📂 Project Directory Structure

```
AIproject/
├── .env                         # Root environment configuration
├── start_project.bat            # One-click Windows startup & launcher script
├── README.md                    # Project overview & work log (this file)
│
├── dataset/                     # Local PDF document repository for ingestion
│   ├── InstallationManual_SEPM12.1_ForMaxDNA.pdf
│   └── Symantec Endpoint_14_RU1_MP1_maxDNA_User Guide.pdf
│
├── scripts/                     # Helper & testing scripts
│   ├── ingest_dataset.py        # Bulk PDF dataset ingestion script (SHA256 duplicate checking)
│   └── test_rag.py              # CLI test for RAG pipeline (retrieval + Qwen3 generation)
│
├── backend/                     # Python FastAPI Backend
│   ├── pyproject.toml           # Python tool configurations (Ruff, Black, Pytest)
│   ├── requirements.txt         # Backend Python dependencies
│   ├── backend.db               # SQLite database (auto-generated)
│   ├── chroma_db/               # Persistent ChromaDB vector database (auto-generated)
│   ├── logs/                    # Application log files
│   └── app/
│       ├── main.py              # FastAPI application entrypoint
│       ├── api/
│       │   ├── schemas.py       # Pydantic request/response schemas
│       │   ├── dependencies.py  # Container dependency injection helpers
│       │   └── v1/routes/       # API endpoints (health, chat, documents, ingest)
│       ├── application/
│       │   ├── container.py     # Dependency Injection Container (AppContainer)
│       │   ├── startup.py       # FastAPI application factory & CORS setup
│       │   └── services/        # Application services (RAGService, IngestionService, LLMService)
│       ├── domain/              # Domain models and protocol contracts
│       ├── infrastructure/      # Database models, ChromaDB store, Ollama wrappers, PDF processing
│       └── core/                # Centralized Loguru logger and exception handling
│
└── frontend/                    # React 19 + Vite Frontend
    ├── package.json             # NPM dependencies & scripts
    ├── vite.config.ts           # Vite build config with /api proxy to http://127.0.0.1:8000
    ├── tsconfig.json            # TypeScript master config
    ├── tsconfig.app.json        # Frontend application TS config (Bundler resolution)
    ├── tsconfig.node.json       # Node environment TS config
    ├── .env                     # Frontend environment (VITE_API_BASE_URL=/api/v1)
    └── src/
        ├── App.tsx              # Root React component
        ├── main.tsx             # Entrypoint
        ├── components/          # UI components (ChatComposer, ChatMessage, ChatSidebar, SourceCitations)
        ├── hooks/               # Custom hooks (useChat with health polling and auto-retry)
        ├── pages/               # Page components (ChatPage)
        ├── services/            # Axios API instances (api.ts, chat.ts)
        ├── styles/              # Global CSS & Tailwind utilities
        └── types/               # TypeScript interfaces for Chat, Sources, and API responses
```

---

## 🚀 Key Completed Work & Features

### 1. **Document Ingestion & Chunking Pipeline**
- Automated PDF text extraction using PyMuPDF (`pymupdf`).
- SHA256 checksum calculation for duplicate detection to skip re-indexing existing PDFs.
- Semantic chunking (Chunk Size: 1024 tokens, Overlap: 128 tokens).
- Vector embeddings generated using `bge-m3:latest` via Ollama and stored in ChromaDB.
- Metadata persistence (filename, page numbers, chunk index, document status) in SQLite database.

### 2. **Source-Grounded RAG Pipeline**
- Semantic vector search returning top-K relevant chunks (`top_k=5`).
- Custom prompt builder (`Qwen3PromptBuilder`) enforcing strict document-grounded responses.
- LLM completion via local `qwen3:8b` model.
- Confidence score calculation based on source relevance scores.
- Page-level citations mapped directly to source PDF documents in the UI.

### 3. **Frontend UI & User Experience**
- Modern dark mode ChatGPT-style UI layout with glassmorphic cards and micro-animations.
- Interactive side-drawer for switching between conversations and starting new chats.
- Simulated streaming response text rendering with smooth typing animation.
- Citation cards showing document name, page number, and chunk relevance score.
- Dynamic status indicator ("Backend Online" / "Backend Offline") with automatic health polling every 5 seconds.

### 4. **Frontend-Backend Integration & Network Fixes**
- Configured Vite Proxy in `vite.config.ts` (`/api` -> `http://127.0.0.1:8000`).
- Configured CORS middleware in FastAPI to allow `http://localhost:5173`, `http://127.0.0.1:5173`, `http://localhost:3000`, and `http://127.0.0.1:3000`.
- Handled React 19 / `react-markdown` v10 compatibility in `ChatMessage.tsx`.
- Resolved TypeScript build settings (`@types/node` installed, `moduleResolution: "Bundler"` in TS configs).

### 5. **One-Click Automated Launcher (`start_project.bat`)**
- Verifies system prerequisites (Python, Node.js, npm, Ollama CLI).
- Auto-creates Python `.venv` and installs `requirements.txt` backend dependencies.
- Auto-installs Node.js `node_modules` for the frontend.
- Validates Ollama models (`qwen3:8b` and `bge-m3:latest`) and launches Ollama service if offline.
- Executes dataset bulk ingestion to index any un-indexed PDFs in `dataset/`.
- Concurrently launches FastAPI Backend (`127.0.0.1:8000`) and React Frontend (`localhost:5173`).
- Automatically opens browser tabs for the React UI and FastAPI Swagger documentation (`/docs`).

---

## 📡 API Endpoints Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/health` | Health check endpoint returning `{"status": "ok"}` |
| `POST` | `/api/v1/chat` | Main RAG query endpoint (accepts question, returns answer, citations, confidence score, timing) |
| `GET` | `/api/v1/documents` | Lists all indexed documents in the database |
| `DELETE` | `/api/v1/documents/{id}` | Deletes a document, its database metadata, and its stored ChromaDB vectors |
| `POST` | `/api/v1/ingest` | Uploads and indexes a new PDF document asynchronously |

---

## 🧪 Testing & Verification

1. **RAG Pipeline Test**:
   ```powershell
   f:\AIproject\backend\.venv\Scripts\python.exe f:\AIproject\scripts\test_rag.py
   ```
2. **Frontend Production Build Test**:
   ```powershell
   cd f:\AIproject\frontend
   npm run build
   ```
3. **Backend Container Load Test**:
   ```powershell
   f:\AIproject\backend\.venv\Scripts\python.exe -c "from app.application.container import build_container; container = build_container(); print(container.rag_service.answer('hi'))"
   ```

---

## 🚦 How to Run the Application

Simply execute the automated launcher script from the project root:

```cmd
f:\AIproject\start_project.bat
```

- **Frontend Interface**: [http://localhost:5173](http://localhost:5173)
- **Backend Swagger UI**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
