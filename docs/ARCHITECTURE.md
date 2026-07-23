# System & Architecture Documentation

## 1. System Architecture Diagram

```mermaid
graph TB
    subgraph CLIENT["🌐 Client Layer"]
        Browser["User Browser"]
    end

    subgraph PROXY["🔒 Nginx Reverse Proxy :80/:443"]
        NX["TLS Termination · SSE Buffering Off · Security Headers"]
    end

    subgraph FRONTEND["⚛️ Frontend — React 19 + Vite (nginx:alpine)"]
        LP["Login Page"]
        CP["Chat Page"]
        SB["Sidebar — Conversation Search & Pin"]
        CM["Chat Message — Markdown + Code Highlight"]
        CIT["Citation Panel — PDF Preview + Highlight"]
        COMP["Composer — Drag & Drop Upload + Shortcuts"]
    end

    subgraph BACKEND["🐍 FastAPI Backend :8000"]
        AUTH["auth.py — JWT Register/Login"]
        CHAT["chat.py — POST /chat + /chat/stream (SSE)"]
        DOCS["documents.py — List/Delete/Preview"]
        INGEST["ingest.py — PDF Upload + Index"]
        HIGHLIGHT["pdf_highlight.py — Citation BBox"]
        HEALTH["health.py"]
        METRICS["metrics.py — Prometheus Scrape"]
    end

    subgraph PIPELINE["🧠 RAG Pipeline — Qwen3RAGService"]
        AR["AdaptiveRetrievalService\n(dynamic top-k 2–8)"]
        QR["LLMQueryRewriter\n(LLM rephrase + HyDE)"]
        RET["VectorRetrievalService\n(BM25 + Embedding + RRF + CrossEncoder)"]
        MDS["MultiDocSynthesizer\n(cross-doc answer)"]
        PB["Qwen3PromptBuilder\n(relevance-ranked context)"]
        LLM_SVC["OllamaLLMService\n(generate / stream_tokens)"]
        ENRICH["Parallel Enrichments\n(ThreadPoolExecutor x3)"]
        AV["LLMAnswerVerifier\n(faithfulness 0–1)"]
        HD["LLMHallucinationDetector\n(claim cross-reference)"]
        FG["LLMFollowupGenerator\n(3 next questions)"]
        CE["ConfidenceExplainer\n(6-factor breakdown)"]
        CACHE["RAGResponseCache\n(5-min TTL in-memory)"]
    end

    subgraph STORAGE["💾 Persistence Layer"]
        SQLITE[("SQLite\nusers · revoked_tokens · password_resets\nchats · messages · documents\ndocument_versions · chunks · audit_logs")]
    end

---

## Role-Based Access Control (RBAC) Matrix

| Endpoint Group | Required Roles | Admin | Engineer | Operator | Viewer |
|----------------|----------------|:-----:|:--------:|:--------:|:------:|
| Authentication (`/auth/*`) | Public / Authenticated | ✅ | ✅ | ✅ | ✅ |
| Chat & Memory (`/chat`, `/chats/*`) | Operator+ | ✅ | ✅ | ✅ | ❌ |
| Ingestion & Versioning (`/ingest`, `/documents/*/rollback`) | Engineer+ | ✅ | ✅ | ❌ | ❌ |
| Document View & Preview (`/documents`, `/documents/*/page/*`) | Operator+ | ✅ | ✅ | ✅ | ❌ |
| Collections Overview (`/collections`) | All Roles | ✅ | ✅ | ✅ | ✅ |
| Administration & Audit Trail (`/admin/*`, `DELETE /documents/*`) | Admin Only | ✅ | ❌ | ❌ | ❌ |

---
    CHROMA[("ChromaDB\nVector Store\n(bge-m3 embeddings)")]
        FS[("File System\nPDF dataset/")]
    end

    subgraph AI["🤖 Local AI Engine"]
        OLLAMA["Ollama Server :11434"]
        QWEN["qwen2.5:3b\nLanguage Model"]
        BGE["bge-m3:latest\nEmbedding Model"]
    end

    Browser -->|HTTPS| PROXY
    PROXY -->|/api/*| BACKEND
    PROXY -->|/* SPA| FRONTEND
    BACKEND --> PIPELINE
    PIPELINE --> STORAGE
    PIPELINE --> AI
    OLLAMA --> QWEN
    OLLAMA --> BGE
    AR --> QR --> RET --> MDS --> PB --> LLM_SVC
    LLM_SVC --> ENRICH
    ENRICH --> AV & HD & FG
    ENRICH --> CE
```

---

## 2. Clean Architecture Diagram

```mermaid
graph TB
    subgraph API["API Layer — HTTP Adapters"]
        ROUTES["Routes\nauth.py · chat.py · documents.py\ningest.py · pdf_highlight.py"]
        SCHEMAS["Schemas\nChatRequestSchema\nChatResponseSchema\nVerificationSchema\nHallucinationReportSchema\nConfidenceBreakdownSchema"]
        DEPS["Dependencies\nget_container()\nrequire_role()"]
    end

    subgraph APP["Application Layer — Use Cases & Orchestration"]
        RAG_SVC["Qwen3RAGService\n(pipeline orchestrator)"]
        SERVICES["Services\nQueryRewriter · AnswerVerifier\nHallucinationDetector · FollowupGenerator\nMultiDocSynthesizer · ConfidenceExplainer\nAdaptiveRetrieval · PromptBuilder\nIngestionService · CacheService"]
        CONTAINER["AppContainer\n(DI: @cached_property)"]
    end

    subgraph DOMAIN["Domain Layer — Pure Business Logic"]
        MODELS["Models\nRAGResponse · VerificationResult\nHallucinationReport · ConfidenceBreakdown\nRetrievalSource · RetrievalResponse\nPromptBundle"]
        PROTOCOLS["Protocols (ABC)\nRAGService · QueryRewriter\nAnswerVerifier · FollowupGenerator\nHallucinationDetector · RetrievalService\nPromptBuilder · IngestionService"]
    end

    subgraph INFRA["Infrastructure Layer — External Integrations"]
        CONFIG["config/config.py\n(Pydantic Settings)"]
        DB["database/\nSQLAlchemy ORM\nUserORM · ChatORM · MessageORM\nDocumentORM · ChunkORM"]
        VECTOR["vectorstores/\nChromaVectorStore\n(ChromaDB adapter)"]
        LLM_INFRA["llm/ollama.py\nOllama factory functions"]
        DOC_PROC["document_processing/\nPDFReaderService\nChunkService · Watcher"]
    end

    API -->|"calls"| APP
    APP -->|"implements"| DOMAIN
    APP -->|"uses"| INFRA
    DOMAIN -.->|"no dependencies"| INFRA

    style DOMAIN fill:#e8f5e9,stroke:#388e3c
    style APP fill:#e3f2fd,stroke:#1565c0
    style API fill:#fce4ec,stroke:#c62828
    style INFRA fill:#fff3e0,stroke:#e65100
```

---

## 3. RAG Pipeline Sequence Diagram

```mermaid
sequenceDiagram
    actor User
    participant FE as React Frontend
    participant API as FastAPI /chat/stream
    participant RW as QueryRewriter
    participant AR as AdaptiveRetrieval
    participant RET as VectorRetrieval
    participant PB as PromptBuilder
    participant LLM as OllamaLLMService
    participant ENRICH as Parallel Enrichments
    participant CE as ConfidenceExplainer
    participant DB as SQLite

    User->>FE: Type question + Send
    FE->>API: POST /api/v1/chat/stream {question, collection, chat_id}
    API->>API: Validate JWT token + check role

    API->>AR: select_top_k(question)
    AR-->>API: adaptive_k (2–8 based on complexity)

    API->>RW: rewrite(question)
    RW->>LLM: Generate optimized query
    LLM-->>RW: rewritten_question
    RW-->>API: rewritten_question
    API->>FE: event: rewrite {rewritten_question}

    API->>RET: retrieve(rewritten_q, top_k=adaptive_k)
    Note over RET: BM25 search (lexical)<br/>+ Embedding search (semantic)<br/>→ Reciprocal Rank Fusion<br/>→ Cross-Encoder re-ranking
    RET-->>API: RetrievalResponse (top-k sources)
    API->>FE: event: metadata {sources, timing}

    API->>DB: load_memory(chat_id)
    DB-->>API: memory_summary (rolling summary)

    API->>PB: build(retrieval) [relevance-ranked]
    PB-->>API: PromptBundle {system_prompt, user_prompt}

    API->>LLM: stream_tokens(prompt, system_prompt+memory)
    loop Token streaming
        LLM-->>API: token
        API->>FE: event: token {token}
    end

    API->>ENRICH: run_parallel(question, answer, sources)
    par Thread 1
        ENRICH->>LLM: verify(answer, sources)
        LLM-->>ENRICH: VerificationResult {score, is_faithful}
    and Thread 2
        ENRICH->>LLM: detect_hallucinations(answer, sources)
        LLM-->>ENRICH: HallucinationReport {risk_level, ungrounded}
    and Thread 3
        ENRICH->>LLM: generate_followups(q, answer, sources)
        LLM-->>ENRICH: followup_questions [q1, q2, q3]
    end

    API->>CE: explain(sources, answer, verification, hallucination)
    CE-->>API: ConfidenceBreakdown {score, label, explanation}

    API->>FE: event: done {answer, confidence_score, timing}
    API->>FE: event: verification {score, is_faithful, issues}
    API->>FE: event: hallucination {risk_level, grounded_ratio}
    API->>FE: event: confidence_explanation {breakdown}
    API->>FE: event: followup {questions}

    API->>DB: save_messages_and_summarize(chat_id, q, answer)
    DB-->>API: OK (conversation memory updated)

    FE-->>User: Render answer + citations + enrichments
```

---

## 4. Document Ingestion Sequence

```mermaid
sequenceDiagram
    actor User
    participant FE as Frontend
    participant API as POST /ingest
    participant PDF as PDFReaderService
    participant CHUNK as ChunkService
    participant EMB as OllamaEmbedding
    participant VEC as ChromaDB
    participant DB as SQLite

    User->>FE: Drag & Drop PDF file
    FE->>API: POST /api/v1/ingest {file, collection}
    API->>API: Validate JWT + Admin/Engineer role

    API->>PDF: read(file_path)
    Note over PDF: PyMuPDF extract text<br/>OCR for scanned pages<br/>Extract tables + images
    PDF-->>API: pages [text, metadata]

    API->>CHUNK: chunk(pages, size=1024, overlap=128)
    CHUNK-->>API: chunks [text, page_num, chunk_index]

    loop For each chunk
        API->>EMB: get_text_embedding(chunk.text)
        EMB->>EMB: bge-m3 embedding (768-dim)
        EMB-->>API: vector [float * 768]
        API->>VEC: add(chunk, vector, metadata, collection)
    end

    API->>DB: INSERT document (sha256, page_count, chunk_count)
    API->>DB: INSERT chunks (document_id, page, chunk_index)
    DB-->>API: document_id

    API-->>FE: {document_id, chunk_count, status: "indexed"}
    FE-->>User: ✅ Document indexed successfully
```

---

## 5. Entity Relationship Diagram

```mermaid
erDiagram
    USERS {
        int id PK
        varchar username UK
        varchar hashed_password
        varchar role
        datetime created_at
    }

    CHATS {
        varchar id PK
        int user_id FK
        varchar collection_name
        varchar memory_summary
        datetime created_at
    }

    MESSAGES {
        int id PK
        varchar chat_id FK
        varchar role
        text content
        text sources_json
        float confidence_score
        float latency_seconds
        datetime created_at
    }

    DOCUMENTS {
        int id PK
        varchar filename
        varchar sha256 UK
        int page_count
        int chunk_count
        varchar collection
        varchar status
        datetime indexed_at
        datetime updated_at
    }

    CHUNKS {
        int id PK
        int document_id FK
        int page
        int chunk_index
        int text_length
    }

    USERS ||--o{ CHATS : "owns"
    CHATS ||--o{ MESSAGES : "contains"
    DOCUMENTS ||--o{ CHUNKS : "split into"
```

> **Note**: The ChromaDB vector store (not shown) stores embeddings keyed by `chunk_id` with metadata matching the SQLite `CHUNKS` table for cross-reference.

---

## 6. Hybrid Retrieval Pipeline

```mermaid
flowchart TD
    Q["User Question"] --> MF["Multi-Field Metadata Filter\n(collection, document, dept, page_range, date, version)"]
    MF --> QR["Query Rewriter\n(LLM-based rephrase + HyDE)"]

    QR --> BM25["BM25 Lexical Search\n(enable_bm25_retrieval=True, top-20)"]
    QR --> VEC["Embedding Dense Search\n(enable_vector_retrieval=True, bge-m3, top-20)"]

    BM25 --> RRF["Weighted Reciprocal Rank Fusion (RRF)\nscore = w_bm25/(k + rank) + w_vec/(k + rank)\n(default: k=60, w_bm25=1.0, w_vec=1.0)"]
    VEC --> RRF

    RRF --> POOL["Candidate Pool\n(reranker_candidate_pool=20)"]

    POOL --> CE["Cross-Encoder Re-ranking\n(enable_reranker=True, local/ollama/none)"]
    CE --> TOPK["Adaptive Top-K Results\n(simple=2, normal=3, complex=6, synthesis=8)"]

    TOPK --> PB["Prompt Builder\n(sort by relevance, per-source budget)"]
    PB --> LLM["Ollama LLM\n(qwen2.5:3b)"]

    style RRF fill:#bbdefb
    style CE fill:#c8e6c9
    style LLM fill:#ffe0b2
    style MF fill:#e1bee7
```

---

## 7. Confidence Score Composition

```mermaid
flowchart LR
    S1["Top Source Relevance\n(weight: 35%)"]
    S2["Avg Source Relevance\n(weight: 25%)"]
    S3["Source Coverage\n(weight: 15%)"]
    S4["Answer Groundedness\n(citation markers: 15%)"]
    S5["Verification Adjustment\n(±15% based on LLM eval)"]
    S6["Hallucination Penalty\n(−3% to −18%)"]

    S1 --> COMP["Composite Score\n[0.0 – 1.0]"]
    S2 --> COMP
    S3 --> COMP
    S4 --> COMP
    S5 --> COMP
    S6 --> COMP

    COMP --> LABEL{Score}
    LABEL -->|"≥ 0.85"| VH["🟢 Very High"]
    LABEL -->|"0.70–0.84"| HI["🟡 High"]
    LABEL -->|"0.55–0.69"| MD["🟠 Medium"]
    LABEL -->|"0.35–0.54"| LO["🔴 Low"]
    LABEL -->|"< 0.35"| VL["🔴 Very Low"]
```
