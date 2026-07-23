# Troubleshooting Guide

## Quick Diagnostic Checklist

Before anything else, run these checks:

```bash
# 1. Check all services are running
docker compose ps

# 2. Check backend health
curl -sk https://localhost/api/v1/health

# 3. Check Ollama is running + models loaded
docker compose exec ollama ollama list

# 4. View recent logs
docker compose logs --tail=50 backend
docker compose logs --tail=50 ollama
```

---

## Common Issues

### 1. `503 Service Unavailable` on `/api/v1/chat`

**Cause**: Ollama service is not running or the model is not loaded.

```bash
# Check Ollama container status
docker compose ps ollama
# Should show "healthy"

# If unhealthy, restart it
docker compose restart ollama

# Verify models are loaded (takes 30–120s on first start)
docker compose exec ollama ollama list
# Should show: qwen2.5:3b  bge-m3:latest

# If models missing, pull them
docker compose exec ollama ollama pull qwen2.5:3b
docker compose exec ollama ollama pull bge-m3:latest
```

---

### 2. Empty `sources` Array in Response

**Cause**: No documents have been indexed into ChromaDB.

```bash
# Check document count
curl -sk -H "Authorization: Bearer YOUR_TOKEN" \
  https://localhost/api/v1/documents

# If empty, ingest a document
curl -sk -X POST https://localhost/api/v1/ingest \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -F "file=@/path/to/document.pdf" \
  -F "collection=Engineering"
```

**Also check**: The `collection` field in your chat request matches the collection the document was indexed into.

---

### 3. `401 Unauthorized`

**Cause**: Missing, expired, or malformed JWT token.

```bash
# Re-login to get a fresh token (expires in 1 hour by default)
curl -sk -X POST https://localhost/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"your_password"}'
# Copy the access_token from the response

# Test with fresh token
curl -sk -H "Authorization: Bearer NEW_TOKEN" \
  https://localhost/api/v1/documents
```

---

### 4. ChromaDB Connection Error at Startup

**Symptoms**: Backend logs show `ChromaDB connection refused` or `Collection not found`.

```bash
# Check ChromaDB container
docker compose ps chromadb
docker compose logs chromadb

# Restart ChromaDB
docker compose restart chromadb

# If corrupted data, reset ChromaDB (⚠️ deletes all vectors!)
docker compose down
docker volume rm aiproject_chroma_data
docker compose up -d
# Then re-ingest all documents
```

---

### 5. Very Slow Responses (>30s)

**Cause A**: CPU-only inference with no GPU. This is expected — qwen2.5:3b generates ~18 tokens/sec on CPU.

**Solutions**:
```bash
# Option 1: Enable GPU (NVIDIA)
# Add to ollama service in docker-compose.yml:
#   deploy:
#     resources:
#       reservations:
#         devices:
#           - driver: nvidia
#             count: all
#             capabilities: [gpu]

# Option 2: Reduce context window (faster generation)
# In .env: OLLAMA_NUM_CTX=2048  (default 4096)

# Option 3: Use a faster model
docker compose exec ollama ollama pull qwen2.5:0.5b
# Then set OLLAMA_LLM_MODEL=qwen2.5:0.5b in .env

# Option 4: Disable expensive enrichments
# In .env:
# ENABLE_VERIFICATION=false
# ENABLE_HALLUCINATION_DETECTION=false
# ENABLE_FOLLOWUP_QUESTIONS=false
```

**Cause B**: Query rewriting adding extra LLM call.

```bash
# Disable query rewriting
# In .env: ENABLE_QUERY_REWRITING=false
docker compose up -d backend  # Restart backend only
```

---

### 6. Frontend Not Loading / Blank Page

```bash
# Check nginx logs
docker compose logs nginx

# Check frontend container
docker compose ps frontend
docker compose logs frontend

# Rebuild frontend
docker compose up -d --build frontend

# Check if API is reachable from browser console
# Expected: https://localhost/api/v1/health → {"status":"ok"}
```

**Certificate warning**: For self-signed certs, you must accept the browser's security warning before the app works. Go to `https://localhost/api/v1/health` first and click "Accept risk".

---

### 7. `400 Bad Request` on `/ingest`

**Cause A**: File is not a valid PDF.

```bash
# Verify the file is a PDF
file your_document.pdf
# Should output: your_document.pdf: PDF document...
```

**Cause B**: File is a duplicate (same SHA-256 hash already indexed).

```bash
# Check existing documents
curl -sk -H "Authorization: Bearer TOKEN" https://localhost/api/v1/documents
# Delete the existing document first, then re-ingest
```

**Cause C**: File is a scanned PDF with no extractable text and OCR is not enabled.

```bash
# The system will still index it but chunk_count may be 0
# OCR support requires tesseract-ocr to be installed in the backend container
```

---

### 8. `422 Validation Error`

The request body failed Pydantic validation. Check the response detail:

```json
{
  "detail": [
    {
      "loc": ["body", "question"],
      "msg": "ensure this value has at least 1 characters",
      "type": "value_error.any_str.min_length"
    }
  ]
}
```

Common causes:
- Empty `question` field
- Invalid `top_k` value (must be 1–100 or null)
- Malformed `metadata_filter` (must be `{string: string}`)

---

### 9. Metrics Endpoint Returns `403 Forbidden`

**Cause**: Nginx restricts `/metrics` to RFC 1918 (private) IP addresses.

```bash
# Access from within the Docker network
docker compose exec backend curl http://localhost:8000/metrics

# OR: Access from localhost (should work if your IP is 127.0.0.1)
curl http://localhost/metrics

# If you need external access, add your IP to nginx.conf:
# allow YOUR_MONITORING_SERVER_IP;
```

---

### 10. Memory Error / OOM Killed

**Cause**: Insufficient RAM for the LLM model.

| Model | Min RAM | Recommended |
|-------|---------|-------------|
| qwen2.5:0.5b | 2 GB | 4 GB |
| qwen2.5:3b | 4 GB | 8 GB |
| qwen2.5:7b | 8 GB | 16 GB |

```bash
# Check Docker memory usage
docker stats

# Limit Ollama memory in docker-compose.yml
#   deploy:
#     resources:
#       limits:
#         memory: 6G

# Use a smaller model
docker compose exec ollama ollama pull qwen2.5:0.5b
```

---

### 11. Conversation Memory Not Working

**Cause**: `chat_id` not provided in requests, or SQLite database issue.

```bash
# Verify chat_id is included in your request:
curl -sk -X POST https://localhost/api/v1/chat \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"question":"...", "chat_id":"550e8400-e29b-41d4-a716-446655440000"}'

# Check SQLite database
docker compose exec backend ls -la /app/backend.db

# If database is missing/corrupt, delete and restart
docker compose down
docker volume rm aiproject_sqlite_data
docker compose up -d
```

---

## Log Locations

| Service | Log Command | Key File |
|---------|-------------|---------|
| Backend | `docker compose logs backend` | Application errors, RAG pipeline |
| Ollama | `docker compose logs ollama` | Model loading, inference errors |
| ChromaDB | `docker compose logs chromadb` | Vector store errors |
| Nginx | `docker compose logs nginx` | HTTP errors, TLS issues |
| All | `docker compose logs -f` | Real-time all services |

### Backend Log Levels

```bash
# Change log level in .env
LOG_LEVEL=DEBUG  # Shows retrieval scores, prompt sizes, timings

# Log format (structured JSON via loguru)
{"timestamp":"2024-01-15T10:30:00Z","level":"INFO","service":"rag","message":"rag_started","question":"...","collection":"Engineering"}
```

---

## Diagnostic Scripts

### Check Full Stack Health

```bash
#!/bin/bash
echo "=== Docker Services ==="
docker compose ps

echo -e "\n=== API Health ==="
curl -sk https://localhost/api/v1/health | python -m json.tool

echo -e "\n=== Ollama Models ==="
docker compose exec ollama ollama list

echo -e "\n=== ChromaDB Status ==="
docker compose exec chromadb curl -s http://localhost:8001/api/v2/heartbeat

echo -e "\n=== Document Count ==="
# Replace TOKEN with your actual token
curl -sk -H "Authorization: Bearer TOKEN" \
  https://localhost/api/v1/documents | python -m json.tool
```

### Test RAG Pipeline

```bash
#!/bin/bash
TOKEN=$(curl -sk -X POST https://localhost/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"YOUR_PASSWORD"}' \
  | python -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

curl -sk -X POST https://localhost/api/v1/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"question":"hello"}' \
  | python -m json.tool
```

---

## Getting Help

1. **Check logs first**: `docker compose logs -f backend`
2. **Enable debug logging**: Set `LOG_LEVEL=DEBUG` in `.env`
3. **Verify models**: `docker compose exec ollama ollama list`
4. **Review the FAQ**: Common issues covered above
5. **Open an issue**: Include logs, Docker version, and OS details
