"""Ingestion endpoint for uploaded PDF documents."""

from __future__ import annotations

import secrets
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool

from app.api.dependencies import get_container
from app.api.schemas import IngestResponseDocumentSchema, IngestResponseSchema
from app.application.container import AppContainer
from app.core.security import require_role
from app.infrastructure.database.models import UserORM

router = APIRouter(tags=["ingest"])


@router.post("/ingest", response_model=IngestResponseSchema, summary="Ingest a PDF document")
async def ingest_pdf(
    file: UploadFile = File(...),
    collection: str = "Engineering",
    current_user: UserORM = Depends(require_role(["Admin", "Engineer"])),
    container: AppContainer = Depends(get_container),
) -> IngestResponseSchema:
    """Upload a PDF, persist it locally, and ingest it into the knowledge base."""

    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")

    if file.content_type not in {"application/pdf", "application/octet-stream", None}:
        raise HTTPException(status_code=400, detail="Invalid PDF content type")

    upload_directory = container.settings.dataset_directory / "uploads"
    upload_directory.mkdir(parents=True, exist_ok=True)
    target_path = upload_directory / f"{secrets.token_hex(16)}_{Path(file.filename).name}"

    try:
        contents = await file.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")

        await run_in_threadpool(target_path.write_bytes, contents)
        document_record = await run_in_threadpool(container.ingestion_service.ingest_pdf, target_path, collection)
    finally:
        await file.close()

    document_id = int(document_record.document_id)
    document_row = await run_in_threadpool(container.document_repository.get_by_id, document_id)
    if document_row is None:
        raise HTTPException(status_code=500, detail="Document was ingested but not found in SQLite")

    from app.core.audit import log_audit_event
    with container.sqlite_session_factory() as session:
        log_audit_event(
            session=session,
            user_id=current_user.id,
            username=current_user.username,
            action="DOC_UPLOAD",
            resource_type="document",
            resource_id=str(document_id),
            details={"filename": file.filename, "collection": collection},
        )

    return IngestResponseSchema(
        document=IngestResponseDocumentSchema.model_validate(document_row),
    )
