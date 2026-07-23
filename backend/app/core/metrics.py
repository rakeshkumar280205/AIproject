"""Prometheus metrics registry and instrumentation definitions."""

from __future__ import annotations

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, Summary, generate_latest

# 1. HTTP Request Metrics
HTTP_REQUESTS_TOTAL = Counter(
    "http_requests_total",
    "Total HTTP requests received",
    ["method", "endpoint", "status_code"],
)

HTTP_REQUESTS_ACTIVE = Gauge(
    "http_requests_active",
    "Currently active in-flight HTTP requests",
)

HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "http_request_duration_seconds",
    "HTTP request execution latency in seconds",
    ["method", "endpoint"],
    buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0],
)

# 2. RAG Pipeline Stage Latency Metrics
RAG_RETRIEVAL_LATENCY_SECONDS = Histogram(
    "rag_retrieval_latency_seconds",
    "Overall document retrieval latency in seconds",
    buckets=[0.001, 0.005, 0.01, 0.05, 0.1, 0.2, 0.35, 0.5, 1.0],
)

RAG_BM25_LATENCY_SECONDS = Histogram(
    "rag_bm25_latency_seconds",
    "BM25 lexical retrieval latency in seconds",
    buckets=[0.001, 0.005, 0.01, 0.025, 0.05, 0.1],
)

RAG_VECTOR_LATENCY_SECONDS = Histogram(
    "rag_vector_latency_seconds",
    "ChromaDB embedding vector search latency in seconds",
    buckets=[0.005, 0.01, 0.025, 0.05, 0.1, 0.2, 0.5],
)

RAG_RRF_LATENCY_SECONDS = Histogram(
    "rag_rrf_latency_seconds",
    "Reciprocal Rank Fusion score blending latency in seconds",
    buckets=[0.0001, 0.0005, 0.001, 0.005, 0.01],
)

RAG_RERANK_LATENCY_SECONDS = Histogram(
    "rag_rerank_latency_seconds",
    "Cross-Encoder re-ranking latency in seconds",
    buckets=[0.001, 0.005, 0.01, 0.05, 0.1, 0.25, 0.5],
)

RAG_PROMPT_BUILD_LATENCY_SECONDS = Histogram(
    "rag_prompt_build_latency_seconds",
    "Prompt construction latency in seconds",
    buckets=[0.001, 0.005, 0.01, 0.025, 0.05, 0.1],
)

RAG_GENERATION_LATENCY_SECONDS = Histogram(
    "rag_generation_latency_seconds",
    "Ollama LLM completion generation latency in seconds",
    buckets=[0.5, 1.0, 2.5, 5.0, 7.5, 10.0, 15.0, 20.0, 30.0],
)

RAG_TOTAL_LATENCY_SECONDS = Histogram(
    "rag_total_latency_seconds",
    "End-to-end RAG request pipeline latency in seconds",
    buckets=[0.01, 0.1, 0.5, 1.0, 2.5, 5.0, 8.0, 10.0, 15.0],
)

RAG_FIRST_TOKEN_LATENCY_SECONDS = Histogram(
    "rag_first_token_latency_seconds",
    "Time to first token (TTFT) for SSE streaming responses in seconds",
    buckets=[0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 3.0, 5.0],
)

# 3. RAG Response Cache Metrics
RAG_CACHE_HITS_TOTAL = Counter(
    "rag_cache_hits_total",
    "Total RAG response TTL cache hits",
)

RAG_CACHE_MISSES_TOTAL = Counter(
    "rag_cache_misses_total",
    "Total RAG response cache misses",
)

# 4. Streaming Session Metrics
RAG_STREAMING_SESSIONS_ACTIVE = Gauge(
    "rag_streaming_sessions_active",
    "Currently active SSE streaming sessions",
)

RAG_STREAMING_SESSIONS_TOTAL = Counter(
    "rag_streaming_sessions_total",
    "Total SSE streaming sessions initiated",
)

# 5. Service Error Metrics
OLLAMA_ERRORS_TOTAL = Counter(
    "ollama_errors_total",
    "Total Ollama LLM service errors",
    ["error_type"],
)

EMBEDDING_ERRORS_TOTAL = Counter(
    "embedding_errors_total",
    "Total Ollama embedding service errors",
    ["error_type"],
)

RETRIEVAL_ERRORS_TOTAL = Counter(
    "retrieval_errors_total",
    "Total document retrieval failures",
    ["error_type"],
)

# 6. Throughput & Sizing Metrics
RAG_TOKENS_GENERATED_TOTAL = Counter(
    "rag_tokens_generated_total",
    "Total completion tokens generated across all requests",
)

RAG_TOKENS_PER_SEC = Summary(
    "rag_tokens_per_sec",
    "Ollama LLM generation throughput in tokens per second",
)

RAG_CONTEXT_SIZE_CHARS = Histogram(
    "rag_context_size_chars",
    "Character size of retrieved context passed to LLM",
    buckets=[200, 500, 1000, 2000, 3500, 5000],
)

RAG_PROMPT_SIZE_CHARS = Histogram(
    "rag_prompt_size_chars",
    "Character size of user question input",
    buckets=[20, 50, 100, 250, 500, 1000],
)


def get_prometheus_metrics() -> bytes:
    """Generate latest Prometheus metrics text payload."""
    return generate_latest()


__all__ = [
    "CONTENT_TYPE_LATEST",
    "EMBEDDING_ERRORS_TOTAL",
    "HTTP_REQUESTS_ACTIVE",
    "HTTP_REQUESTS_TOTAL",
    "HTTP_REQUEST_DURATION_SECONDS",
    "OLLAMA_ERRORS_TOTAL",
    "RAG_BM25_LATENCY_SECONDS",
    "RAG_CACHE_HITS_TOTAL",
    "RAG_CACHE_MISSES_TOTAL",
    "RAG_CONTEXT_SIZE_CHARS",
    "RAG_FIRST_TOKEN_LATENCY_SECONDS",
    "RAG_GENERATION_LATENCY_SECONDS",
    "RAG_PROMPT_BUILD_LATENCY_SECONDS",
    "RAG_PROMPT_SIZE_CHARS",
    "RAG_RERANK_LATENCY_SECONDS",
    "RAG_RETRIEVAL_LATENCY_SECONDS",
    "RAG_RRF_LATENCY_SECONDS",
    "RAG_STREAMING_SESSIONS_ACTIVE",
    "RAG_STREAMING_SESSIONS_TOTAL",
    "RAG_TOKENS_GENERATED_TOTAL",
    "RAG_TOKENS_PER_SEC",
    "RAG_TOTAL_LATENCY_SECONDS",
    "RAG_VECTOR_LATENCY_SECONDS",
    "RETRIEVAL_ERRORS_TOTAL",
    "get_prometheus_metrics",
]
