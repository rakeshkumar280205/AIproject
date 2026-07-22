# syntax=docker/dockerfile:1.7
# ─────────────────────────────────────────────────────────────────────────────
# Stage 1 — builder: install all Python dependencies into an isolated prefix
# ─────────────────────────────────────────────────────────────────────────────
FROM python:3.12-slim AS builder

# System build deps needed for some compiled wheels (chromadb, pymupdf, etc.)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    gcc \
    g++ \
    libffi-dev \
    libssl-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /build

# Copy only dependency manifests first for layer-cache efficiency
COPY requirements.txt pyproject.toml ./

# Install all runtime deps into a prefix directory that we will copy across
RUN pip install --upgrade pip setuptools wheel \
    && pip install --no-cache-dir --prefix=/install -r requirements.txt \
    && pip install --no-cache-dir --prefix=/install .

# ─────────────────────────────────────────────────────────────────────────────
# Stage 2 — runtime: lean image with only what's needed to run
# ─────────────────────────────────────────────────────────────────────────────
FROM python:3.12-slim AS runtime

LABEL org.opencontainers.image.title="Enterprise Knowledge Assistant – Backend"
LABEL org.opencontainers.image.description="FastAPI + LlamaIndex + ChromaDB RAG backend"
LABEL org.opencontainers.image.version="0.1.0"

# Runtime system deps (pymupdf needs libmupdf native libs, chromadb needs sqlite3)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 \
    libgomp1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Non-root security: create app user and group
RUN groupadd --gid 1001 appgroup \
    && useradd --uid 1001 --gid appgroup --no-create-home --shell /bin/false appuser

WORKDIR /app

# Copy installed packages from builder stage
COPY --from=builder /install /usr/local

# Copy application source
COPY app/ ./app/

# Create runtime data directories and set ownership
RUN mkdir -p /data/chroma_db /data/sqlite /data/logs /data/dataset \
    && chown -R appuser:appgroup /app /data

# Switch to non-root user
USER appuser

# Environment defaults (overridden by docker-compose env_file / environment)
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app \
    APP_ENV=production \
    API_HOST=0.0.0.0 \
    API_PORT=8000 \
    CHROMA_PERSIST_DIRECTORY=/data/chroma_db \
    SQLITE_DATABASE_PATH=/data/sqlite/backend.db \
    LOG_DIRECTORY=/data/logs \
    DATASET_DIRECTORY=/data/dataset

EXPOSE 8000

# Health check: poll the /api/v1/health endpoint
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8000/api/v1/health || exit 1

CMD ["python", "-m", "uvicorn", "app.main:app", \
     "--host", "0.0.0.0", \
     "--port", "8000", \
     "--workers", "1", \
     "--log-level", "info"]
