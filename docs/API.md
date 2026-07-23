# API Reference — Enterprise Knowledge Assistant

**Base URL**: `https://localhost/api/v1`  
**Authentication**: JWT Bearer token required on all endpoints except `/auth/login` and `/auth/register`  
**OpenAPI UI**: `https://localhost/api/docs`  
**ReDoc**: `https://localhost/api/redoc`

---

## Authentication

### Register User

```http
POST /auth/register
Content-Type: application/json
```

**Request Body**

```json
{
  "username": "john.smith",
  "password": "secure_password_min8",
  "role": "Engineer"
}
```

| Field | Type | Required | Values |
|-------|------|----------|--------|
| `username` | string | ✅ | 3–128 chars, unique |
| `password` | string | ✅ | Min 8 chars |
| `role` | string | ✅ | `Admin` \| `Engineer` \| `Operator` |

**Response** `201 Created`

```json
{
  "id": 1,
  "username": "john.smith",
  "role": "Engineer",
  "created_at": "2024-01-15T10:30:00Z"
}
```

---

### Login

```http
POST /auth/login
Content-Type: application/json
```

**Request Body**

```json
{
  "username": "john.smith",
  "password": "secure_password_min8"
}
```

**Response** `200 OK`

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "expires_in": 3600
}
```

**Error Responses**

| Status | Description |
|--------|-------------|
| `401` | Invalid credentials |
| `422` | Validation error |

---

## Chat

### Blocking Chat (with all enrichments)

```http
POST /chat
Authorization: Bearer {token}
Content-Type: application/json
```

**Roles**: `Admin`, `Engineer`, `Operator`

**Request Body**

```json
{
  "question": "What is the maximum operating temperature of the MaxDNA controller?",
  "collection": "Engineering",
  "chat_id": "550e8400-e29b-41d4-a716-446655440000",
  "top_k": null,
  "metadata_filter": {
    "document": "MaxDNA_Installation_Manual"
  }
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `question` | string | ✅ | User question (1–10,000 chars) |
| `collection` | string | ❌ | Document collection name (default: `Engineering`) |
| `chat_id` | string \| null | ❌ | UUID for conversation memory |
| `top_k` | int \| null | ❌ | Override retrieval count (1–100, default: adaptive) |
| `metadata_filter` | object \| null | ❌ | Key-value filter for retrieval. Supported keys: `collection`, `document` (or `filename`), `department`, `page_range` (e.g. `"1-10"`), `date`, `version` |

**Response** `200 OK`

```json
{
  "question": "What is the maximum operating temperature...",
  "answer": "The MaxDNA controller operates in temperatures up to 70°C [1]. At higher temperatures, forced air cooling is required [2].",
  "sources": [
    {
      "chunk_id": "abc123",
      "document_id": "42",
      "filename": "MaxDNA_Installation_Manual.pdf",
      "page_number": 23,
      "chunk_index": 7,
      "text": "Operating temperature range: −20°C to 70°C...",
      "relevance_score": 0.912,
      "chunk_preview": "Operating temperature range...",
      "highlight_words": ["temperature", "operating", "70°C"],
      "metadata": {"collection": "Engineering"}
    }
  ],
  "confidence_score": 0.847,
  "response_time_seconds": 6.23,
  "retrieval_time_seconds": 0.18,
  "prompt_build_time_seconds": 0.002,
  "llm_generation_time_seconds": 5.9,
  "total_request_time_seconds": 9.4,
  "is_cached": false,
  "model": "qwen2.5:3b",
  "rewritten_question": "What is the maximum operating temperature specification for the MaxDNA controller?",
  "verification": {
    "score": 0.91,
    "is_faithful": true,
    "issues": []
  },
  "hallucination_report": {
    "risk_level": "none",
    "grounded_ratio": 1.0,
    "ungrounded_claims": [],
    "grounded_claims": ["operates up to 70°C", "forced air cooling required"]
  },
  "followup_questions": [
    "What cooling methods are recommended for temperatures above 70°C?",
    "What is the minimum operating temperature for the MaxDNA controller?",
    "Are there any humidity requirements specified for the MaxDNA controller?"
  ],
  "confidence_explanation": {
    "score": 0.847,
    "label": "High",
    "top_source_relevance": 0.912,
    "avg_source_relevance": 0.834,
    "source_coverage": 1.0,
    "answer_groundedness": 1.0,
    "hallucination_penalty": 0.0,
    "verification_adjustment": 0.061,
    "explanation": "High confidence: top source has strong relevance (0.91) and all claims are grounded in retrieved context."
  },
  "is_multi_doc_synthesis": false,
  "adaptive_top_k": 3
}
```

**Error Responses**

| Status | Description |
|--------|-------------|
| `401` | Unauthorized |
| `403` | Insufficient role |
| `422` | Validation error |
| `503` | Ollama service unavailable |

---

### Streaming Chat (SSE)

```http
POST /chat/stream
Authorization: Bearer {token}
Content-Type: application/json
```

Same request body as blocking `/chat`.

**Response**: `text/event-stream`

SSE events are emitted in this order:

#### Event: `rewrite`
> Emitted only when query was rewritten

```
event: rewrite
data: {"rewritten_question": "What is the maximum operating temperature specification..."}
```

#### Event: `metadata`
> Emitted after retrieval completes

```
event: metadata
data: {
  "sources": [...],
  "retrieval_time_seconds": 0.18,
  "prompt_build_time_seconds": 0.002,
  "model": "qwen2.5:3b",
  "adaptive_top_k": 3,
  "is_multi_doc_synthesis": false
}
```

#### Event: `token`
> Emitted for each generated token

```
event: token
data: {"token": "The "}

event: token
data: {"token": "MaxDNA "}
```

#### Event: `done`
> Emitted when generation completes

```
event: done
data: {
  "answer": "The MaxDNA controller...",
  "confidence_score": 0.847,
  "retrieval_time_seconds": 0.18,
  "llm_generation_time_seconds": 5.9,
  "total_request_time_seconds": 9.4,
  "is_cached": false,
  "rewritten_question": "...",
  "is_multi_doc_synthesis": false,
  "adaptive_top_k": 3
}
```

#### Event: `verification`
> Emitted after done (non-blocking)

```
event: verification
data: {"score": 0.91, "is_faithful": true, "issues": []}
```

#### Event: `hallucination`
> Emitted after done

```
event: hallucination
data: {"risk_level": "none", "grounded_ratio": 1.0, "ungrounded_claims": []}
```

#### Event: `confidence_explanation`
> Emitted after done

```
event: confidence_explanation
data: {
  "score": 0.847,
  "label": "High",
  "explanation": "High confidence: top source has strong relevance...",
  "breakdown": {
    "top_source_relevance": 0.912,
    "avg_source_relevance": 0.834,
    "source_coverage": 1.0,
    "answer_groundedness": 1.0,
    "hallucination_penalty": 0.0,
    "verification_adjustment": 0.061
  }
}
```

#### Event: `followup`
> Emitted last

```
event: followup
data: {"questions": ["What cooling methods...", "What is the minimum...", "Are there humidity..."]}
```

#### Event: `error`
> Emitted on pipeline failure

```
event: error
data: {"detail": "Ollama service is unreachable"}
```

---

## Documents

### List Documents

```http
GET /documents?collection=Engineering
Authorization: Bearer {token}
```

**Roles**: `Admin`, `Engineer`, `Operator`

**Response** `200 OK`

```json
{
  "documents": [
    {
      "id": 1,
      "filename": "MaxDNA_Installation_Manual.pdf",
      "sha256": "a3f2c1...",
      "page_count": 245,
      "chunk_count": 892,
      "indexed_at": "2024-01-15T10:30:00Z",
      "updated_at": "2024-01-15T10:30:00Z",
      "status": "indexed"
    }
  ]
}
```

---

### Ingest PDF Document

```http
POST /ingest
Authorization: Bearer {token}
Content-Type: multipart/form-data
```

**Roles**: `Admin`, `Engineer`

**Request**: `multipart/form-data`

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `file` | file | ✅ | PDF file (max 64 MB) |
| `collection` | string | ❌ | Target collection (default: `Engineering`) |

**Response** `200 OK`

```json
{
  "document": {
    "id": 42,
    "filename": "MyDocument.pdf",
    "sha256": "b4e8d2...",
    "page_count": 145,
    "chunk_count": 521,
    "indexed_at": "2024-01-15T11:00:00Z",
    "updated_at": "2024-01-15T11:00:00Z",
    "status": "indexed"
  }
}
```

---

### Delete Document

```http
DELETE /documents/{document_id}
Authorization: Bearer {token}
```

**Roles**: `Admin` only

**Response** `200 OK`

```json
{
  "id": 42,
  "deleted": true,
  "vector_count": 521,
  "message": "Document deleted"
}
```

---

### PDF Page Preview

```http
GET /documents/{document_id}/page/{page_number}/preview
```

**Auth**: Not required (public endpoint for citation preview)

**Response**: `image/png` — renders the specified PDF page at 110 DPI.

| Parameter | Type | Description |
|-----------|------|-------------|
| `document_id` | int | Document database ID |
| `page_number` | int | 1-indexed page number |

---

### Citation Highlight Bounding Boxes

```http
GET /documents/{document_id}/page/{page_number}/highlight?text={chunk_text}
```

**Auth**: Not required

**Query Parameters**

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `text` | string | ✅ | Text excerpt to locate (3–500 chars) |

**Response** `200 OK`

```json
{
  "document_id": 42,
  "page_number": 23,
  "query_text": "Operating temperature range: −20°C to 70°C",
  "bounding_boxes": [
    {"x0": 72.5, "y0": 234.8, "x1": 412.3, "y1": 248.6, "page": 23}
  ],
  "match_count": 1
}
```

Bounding box coordinates are in **PDF points** (1 point = 1/72 inch).

---

## Health & Monitoring

### Health Check

```http
GET /health
```

**Response** `200 OK`

```json
{"status": "ok"}
```

### Prometheus Metrics

```http
GET /metrics
```

> ⚠️ Access restricted to internal Docker network (RFC 1918 addresses).

Returns Prometheus text format metrics.

---

## Role Permissions Matrix

| Endpoint | Admin | Engineer | Operator |
|----------|-------|----------|---------|
| `POST /auth/register` | ✅ | ✅ | ✅ |
| `POST /auth/login` | ✅ | ✅ | ✅ |
| `POST /chat` | ✅ | ✅ | ✅ |
| `POST /chat/stream` | ✅ | ✅ | ✅ |
| `GET /documents` | ✅ | ✅ | ✅ |
| `POST /ingest` | ✅ | ✅ | ❌ |
| `DELETE /documents/{id}` | ✅ | ❌ | ❌ |
| `GET /metrics` | Internal | Internal | Internal |
