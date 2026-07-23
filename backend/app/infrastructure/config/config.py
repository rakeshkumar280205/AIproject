"""Validated Pydantic Settings for the backend application."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[4]
VALID_LOG_LEVELS = {"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG", "NOTSET"}


class Settings(BaseSettings):
    """Backend settings loaded from environment variables and `.env`."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    dataset_directory: Path = Path("dataset")
    chroma_persist_directory: Path = Path("chroma_db")
    sqlite_database_path: Path = Path("backend.db")
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_llm_model: str = "qwen2.5:3b"
    ollama_embedding_model: str = "bge-m3"
    ollama_temperature: float = Field(default=0.1, ge=0.0, le=2.0)
    ollama_num_predict: int = Field(default=256, ge=16, le=4096)
    ollama_num_ctx: int = Field(default=4096, ge=512, le=32768)
    ollama_repeat_penalty: float = Field(default=1.1, ge=0.5, le=3.0)
    enable_cache: bool = True
    cache_ttl_seconds: int = Field(default=300, ge=0, le=86400)
    chunk_size: int = Field(default=1024, ge=1, le=8192)
    chunk_overlap: int = Field(default=128, ge=0, le=8191)
    top_k_retrieval: int = Field(default=3, ge=1, le=100)
    log_level: str = "INFO"
    api_host: str = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)
    app_name: str = "Enterprise Knowledge Assistant"
    app_version: str = "0.1.0"
    app_env: str = "development"
    api_prefix: str = "/api/v1"
    debug: bool = False
    allowed_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:3000", "http://127.0.0.1:3000"]
    )
    log_directory: Path = Path("logs")
    reranker_type: str = "local"
    reranker_model: str = ""
    enable_reranker: bool = True
    reranker_candidate_pool: int = Field(default=20, ge=1, le=100)

    # ── Phase 2 Hybrid Retrieval & RRF Settings ─────────────────────────────
    enable_bm25_retrieval: bool = True
    enable_vector_retrieval: bool = True
    rrf_k: int = Field(default=60, ge=1, le=1000)
    rrf_bm25_weight: float = Field(default=1.0, ge=0.0, le=10.0)
    rrf_vector_weight: float = Field(default=1.0, ge=0.0, le=10.0)

    # ── Adaptive Top-K Level Settings ────────────────────────────────────────
    adaptive_top_k_min: int = Field(default=2, ge=1, le=10)
    adaptive_top_k_normal: int = Field(default=3, ge=1, le=20)
    adaptive_top_k_complex: int = Field(default=6, ge=1, le=50)
    adaptive_top_k_synthesis: int = Field(default=8, ge=1, le=100)

    # ── Advanced AI feature flags (can be toggled via env) ────────────────────
    enable_query_rewriting: bool = True
    enable_verification: bool = True
    enable_hallucination_detection: bool = True
    enable_followup_questions: bool = True
    enable_multi_doc_synthesis: bool = True
    enable_adaptive_retrieval: bool = True

    @field_validator(
        "dataset_directory",
        "chroma_persist_directory",
        "sqlite_database_path",
        "log_directory",
        mode="before",
    )
    @classmethod
    def _validate_directory_path(cls, value: object) -> Path:
        if isinstance(value, Path):
            candidate = value
        elif isinstance(value, str):
            candidate = Path(value.strip())
        else:
            raise TypeError("Directory paths must be strings or Path instances")

        if not str(candidate).strip():
            raise ValueError("Directory paths cannot be empty")
        return candidate

    @field_validator("ollama_base_url")
    @classmethod
    def _validate_ollama_base_url(cls, value: str) -> str:
        candidate = value.strip()
        if not candidate:
            raise ValueError("ollama_base_url cannot be empty")

        parsed = urlparse(candidate)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("ollama_base_url must be a valid HTTP or HTTPS URL")
        return candidate.rstrip("/")

    @field_validator("ollama_llm_model", "ollama_embedding_model")
    @classmethod
    def _validate_model_name(cls, value: str) -> str:
        candidate = value.strip()
        if not candidate:
            raise ValueError("Model names cannot be empty")
        return candidate

    @field_validator("log_level")
    @classmethod
    def _validate_log_level(cls, value: str) -> str:
        candidate = value.strip().upper()
        if candidate not in VALID_LOG_LEVELS:
            raise ValueError(f"log_level must be one of {sorted(VALID_LOG_LEVELS)}")
        return candidate

    @field_validator("reranker_type")
    @classmethod
    def _validate_reranker_type(cls, value: str) -> str:
        candidate = value.strip().lower()
        allowed = {"local", "ollama", "none", "cross-encoder"}
        if candidate not in allowed:
            raise ValueError(f"reranker_type must be one of {allowed}")
        return candidate

    @field_validator("api_host")
    @classmethod
    def _validate_api_host(cls, value: str) -> str:
        candidate = value.strip()
        if not candidate:
            raise ValueError("api_host cannot be empty")
        if any(character.isspace() for character in candidate):
            raise ValueError("api_host cannot contain whitespace")
        return candidate

    @field_validator("allowed_origins")
    @classmethod
    def _validate_allowed_origins(cls, value: list[str]) -> list[str]:
        normalized = [origin.strip() for origin in value if origin and origin.strip()]
        if not normalized:
            raise ValueError("allowed_origins must contain at least one origin")
        return normalized

    @model_validator(mode="after")
    def _validate_paths_and_chunking(self) -> "Settings":
        self.dataset_directory = self._resolve_path(self.dataset_directory)
        self.chroma_persist_directory = self._resolve_path(self.chroma_persist_directory)
        self.sqlite_database_path = self._resolve_path(self.sqlite_database_path)
        self.log_directory = self._resolve_path(self.log_directory)

        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunk_overlap must be smaller than chunk_size")

        return self

    @staticmethod
    def _resolve_path(path: Path) -> Path:
        return path if path.is_absolute() else PROJECT_ROOT / path

    @property
    def sqlite_url(self) -> str:
        return f"sqlite:///{self.sqlite_database_path.resolve().as_posix()}"

    @property
    def host(self) -> str:
        return self.api_host

    @property
    def port(self) -> int:
        return self.api_port


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached settings object for dependency injection and app startup."""

    return Settings()
