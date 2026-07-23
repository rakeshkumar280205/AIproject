"""Pydantic schemas for API requests and responses."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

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
    chat_id: str | None = Field(
        default=None,
        description="Optional UUID chat session identifier for conversation memory",
    )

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


# ── Enrichment sub-schemas ─────────────────────────────────────────────────────

class VerificationSchema(BaseModel):
    """Self-evaluation result for the generated answer."""

    score: float
    is_faithful: bool
    issues: list[str] = Field(default_factory=list)


class HallucinationReportSchema(BaseModel):
    """Hallucination detection report."""

    risk_level: str  # "none" | "low" | "medium" | "high"
    grounded_ratio: float
    ungrounded_claims: list[str] = Field(default_factory=list)
    grounded_claims: list[str] = Field(default_factory=list)


class ConfidenceBreakdownSchema(BaseModel):
    """Detailed breakdown of confidence score computation."""

    score: float
    label: str
    top_source_relevance: float
    avg_source_relevance: float
    source_coverage: float
    answer_groundedness: float
    hallucination_penalty: float
    verification_adjustment: float
    explanation: str


# ── Response schemas ───────────────────────────────────────────────────────────

class ChatResponseSchema(BaseModel):
    """Full chat response including all advanced AI enrichments."""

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

    # ── Advanced enrichments (all optional for backward compatibility) ─────────
    rewritten_question: str | None = None
    verification: VerificationSchema | None = None
    hallucination_report: HallucinationReportSchema | None = None
    followup_questions: list[str] = Field(default_factory=list)
    confidence_explanation: ConfidenceBreakdownSchema | None = None
    is_multi_doc_synthesis: bool = False
    adaptive_top_k: int | None = None


# ── Document schemas ───────────────────────────────────────────────────────────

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


class ComponentHealthSchema(BaseModel):
    status: str = "ok"
    response_time_ms: float = 0.0
    details: dict[str, str] = Field(default_factory=dict)


class HealthResponseSchema(BaseModel):
    status: str = "ok"
    timestamp: str = Field(default_factory=lambda: datetime.now(tz=UTC).isoformat())
    components: dict[str, ComponentHealthSchema] = Field(default_factory=dict)


# ── PDF highlight schema ───────────────────────────────────────────────────────

class BoundingBoxSchema(BaseModel):
    """A rectangle bounding box on a PDF page (in points)."""

    x0: float
    y0: float
    x1: float
    y1: float
    page: int


class HighlightResponseSchema(BaseModel):
    """Response from the PDF citation highlight endpoint."""

    document_id: int
    page_number: int
    query_text: str
    bounding_boxes: list[BoundingBoxSchema]
    match_count: int


# ── Phase 4 Enterprise Schemas ──────────────────────────────────────────────────

class RefreshTokenRequestSchema(BaseModel):
    refresh_token: str = Field(min_length=1)


class TokenResponseSchema(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = 3600


class LogoutRequestSchema(BaseModel):
    token: str = Field(min_length=1)


class ChangePasswordRequestSchema(BaseModel):
    old_password: str = Field(min_length=1)
    new_password: str = Field(min_length=8)


class ResetPasswordRequestSchema(BaseModel):
    username: str = Field(min_length=1)


class ResetPasswordConfirmSchema(BaseModel):
    reset_token: str = Field(min_length=1)
    new_password: str = Field(min_length=8)


class ChatRenameRequestSchema(BaseModel):
    title: str = Field(min_length=1, max_length=256)


class ChatListItemSchema(BaseModel):
    id: str
    title: str
    collection_name: str
    is_pinned: bool
    is_archived: bool
    created_at: str
    updated_at: str


class ChatDetailSchema(BaseModel):
    id: str
    title: str
    collection_name: str
    memory_summary: str | None
    is_pinned: bool
    is_archived: bool
    messages: list[dict[str, Any]]
    created_at: str
    updated_at: str


class CollectionStatsSchema(BaseModel):
    collection_name: str
    document_count: int
    chunk_count: int
    vector_count: int
    permissions: list[str]


class CollectionListSchema(BaseModel):
    collections: list[CollectionStatsSchema]


class DocumentVersionSchema(BaseModel):
    version_number: int
    sha256: str
    page_count: int
    chunk_count: int
    created_at: str


class DocumentVersionListSchema(BaseModel):
    document_id: int
    filename: str
    active_version: int
    versions: list[DocumentVersionSchema]


class DocumentRollbackResponseSchema(BaseModel):
    document_id: int
    filename: str
    active_version: int
    message: str


class DocumentCompareResponseSchema(BaseModel):
    document_id: int
    filename: str
    active_version: int
    target_version: int
    changes: dict[str, Any]


class UserAdminSchema(BaseModel):
    id: int
    username: str
    role: str
    email: str | None
    is_active: bool
    created_at: str


class RoleUpdateSchema(BaseModel):
    role: str = Field(description="Role: Admin, Engineer, Operator, or Viewer")


class AuditLogSchema(BaseModel):
    id: int
    username: str
    action: str
    resource_type: str | None
    resource_id: str | None
    details_json: str | None
    ip_address: str | None
    timestamp: str


class AuditLogListSchema(BaseModel):
    total: int
    logs: list[AuditLogSchema]


# ── Phase 5 Intelligent Document Processing Schemas ─────────────────────────────

class TableDetailSchema(BaseModel):
    id: int
    document_id: int
    page_number: int
    bounding_box: list[float] | None = None
    rows_count: int
    cols_count: int
    headers: list[str] = Field(default_factory=list)
    markdown_content: str
    csv_content: str | None = None


class TableListSchema(BaseModel):
    document_id: int
    tables: list[TableDetailSchema]


class FigureDetailSchema(BaseModel):
    id: int
    document_id: int
    page_number: int
    bounding_box: list[float] | None = None
    image_path: str | None = None
    caption: str
    width: int
    height: int


class FigureListSchema(BaseModel):
    document_id: int
    figures: list[FigureDetailSchema]


class EntityDetailSchema(BaseModel):
    id: int
    document_id: int
    entity_type: str
    entity_value: str
    page_number: int
    confidence: float


class EntityListSchema(BaseModel):
    document_id: int
    entities: list[EntityDetailSchema]


class KnowledgeGraphEdgeSchema(BaseModel):
    id: int
    source_name: str
    source_type: str
    target_name: str
    target_type: str
    relation: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class KnowledgeGraphResponseSchema(BaseModel):
    document_id: int | None = None
    edges: list[KnowledgeGraphEdgeSchema]


class BatchIngestRequestSchema(BaseModel):
    folder_path: str = Field(description="Local directory containing PDF files for batch processing")
    collection: str = Field(default="Engineering")


class BatchIngestResponseSchema(BaseModel):
    job_id: str
    status: str
    total_files: int
    message: str


class JobStatusSchema(BaseModel):
    job_id: str
    status: str
    total_files: int
    processed_files: int
    failed_files: int
    progress_pct: float
    error_log: str | None = None
    created_at: str
    updated_at: str


class JobListSchema(BaseModel):
    jobs: list[JobStatusSchema]


class NearDuplicateSchema(BaseModel):
    document_id: int
    similar_document_id: int
    similarity_score: float
    recommendation: str


# ── Phase 6 AI Workflow Automation & Agent Platform Schemas ─────────────────────

class WorkflowSchema(BaseModel):
    id: str
    title: str
    category: str
    description: str | None = None
    steps: list[str] = Field(default_factory=list)
    required_tools: list[str] = Field(default_factory=list)
    is_active: bool = True
    created_at: str


class WorkflowListSchema(BaseModel):
    workflows: list[WorkflowSchema]


class WorkflowExecuteRequestSchema(BaseModel):
    input_goal: str = Field(description="Goal or query prompt for the workflow run")


class WorkflowRunSchema(BaseModel):
    run_id: str
    workflow_id: str
    status: str
    steps_completed: int
    total_steps: int
    tool_calls_count: int
    prompt_tokens: int
    completion_tokens: int
    total_duration_ms: float
    result_markdown: str | None = None
    created_at: str


class WorkflowRunListSchema(BaseModel):
    runs: list[WorkflowRunSchema]


class PromptTemplateSchema(BaseModel):
    id: int
    title: str
    category: str
    template_text: str
    tags: list[str] = Field(default_factory=list)
    version: int
    is_active: bool
    created_at: str


class PromptTemplateListSchema(BaseModel):
    prompts: list[PromptTemplateSchema]


class PromptTemplateCreateSchema(BaseModel):
    title: str
    category: str = "Engineering"
    template_text: str
    tags: list[str] = Field(default_factory=list)


class ReportSchema(BaseModel):
    id: int
    title: str
    report_type: str
    content_markdown: str
    export_format: str
    created_at: str


class ReportListSchema(BaseModel):
    reports: list[ReportSchema]


class ReportCreateRequestSchema(BaseModel):
    title: str
    report_type: str = "Technical"
    content_markdown: str
    export_format: str = "Markdown"


class WorkspaceItemSchema(BaseModel):
    id: int
    item_type: str
    item_name: str
    item_id: str
    is_favorite: bool
    created_at: str


class WorkspaceListSchema(BaseModel):
    items: list[WorkspaceItemSchema]


class WorkspaceAddSchema(BaseModel):
    item_type: str
    item_name: str
    item_id: str
    is_favorite: bool = False


class NotificationSchema(BaseModel):
    id: int
    event_type: str
    message: str
    is_read: bool
    created_at: str


class NotificationListSchema(BaseModel):
    notifications: list[NotificationSchema]


class ApprovalRequestSchema(BaseModel):
    id: int
    workflow_run_id: str
    requester_username: str
    reviewer_username: str | None = None
    status: str
    content_draft: str
    comments: str | None = None
    created_at: str


class ApprovalActionSchema(BaseModel):
    action: str = Field(description="Action: approve, reject, or request_revision")
    comments: str | None = None


class AnalyticsDashboardSchema(BaseModel):
    total_prompt_tokens: int
    total_completion_tokens: int
    total_tokens: int
    total_tool_calls: int
    total_workflow_runs: int
    total_estimated_cost_usd: float
    average_workflow_duration_ms: float
