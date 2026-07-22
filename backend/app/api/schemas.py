"""Pydantic schemas for API requests and responses."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class RetrievalSourceSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    chunk_id: str
    document_id: str
    filename: str
    page_number: int
    chunk_index: int
    text: str
    relevance_score: float
    chunk_preview: str = ""
    highlight_words: list[str] = Field(default_factory=list)
    metadata: dict[str, str] = Field(default_factory=dict)


class ChatRequestSchema(BaseModel):
    question: str = Field(min_length=1, max_length=10_000)
    top_k: int | None = Field(default=None, ge=1, le=100)
    metadata_filter: dict[str, str] | None = None
    collection: str = Field(default="Engineering", description="Target document collection name")
    chat_id: str | None = Field(default=None, description="Optional UUID chat session identifier for conversation memory")

    @field_validator("question")
    @classmethod
    def _validate_question(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("question cannot be empty")
        return normalized

    @field_validator("metadata_filter")
    @classmethod
    def _validate_metadata_filter(cls, value: dict[str, str] | None) -> dict[str, str] | None:
        if value is None:
            return None
        normalized = {
            str(key).strip(): str(item).strip()
            for key, item in value.items()
            if str(key).strip() and str(item).strip()
        }
        return normalized or None


class ChatResponseSchema(BaseModel):
    question: str
    answer: str
    sources: list[RetrievalSourceSchema]
    confidence_score: float
    response_time_seconds: float
    retrieval_time_seconds: float = 0.0
    prompt_build_time_seconds: float = 0.0
    llm_generation_time_seconds: float = 0.0
    total_request_time_seconds: float = 0.0
    is_cached: bool = False
    model: str


class IngestResponseDocumentSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    sha256: str
    page_count: int
    chunk_count: int
    indexed_at: datetime
    updated_at: datetime
    status: str


class IngestResponseSchema(BaseModel):
    document: IngestResponseDocumentSchema


class DocumentListResponseSchema(BaseModel):
    documents: list[IngestResponseDocumentSchema]


class DeleteDocumentResponseSchema(BaseModel):
    id: int
    deleted: bool
    vector_count: int = 0
    message: str


class HealthResponseSchema(BaseModel):
    status: str
