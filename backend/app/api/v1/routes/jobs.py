"""Background jobs and batch ingestion API endpoints."""

from __future__ import annotations

from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from app.api.dependencies import get_container
from app.api.schemas import BatchIngestRequestSchema, BatchIngestResponseSchema, JobListSchema, JobStatusSchema
from app.application.container import AppContainer
from app.core.audit import log_audit_event
from app.core.security import require_role
from app.infrastructure.database.models import IngestionJobORM, UserORM

router = APIRouter(tags=["jobs"])


@router.post("/documents/batch-ingest", response_model=BatchIngestResponseSchema, summary="Start asynchronous folder batch ingestion")
def start_batch_ingest(
    data: BatchIngestRequestSchema,
    current_user: UserORM = Depends(require_role(["Admin", "Engineer"])),
    container: AppContainer = Depends(get_container),
) -> BatchIngestResponseSchema:
    """Submit a local directory for background PDF batch ingestion and vector indexing."""
    folder_path = Path(data.folder_path)
    if not folder_path.exists() or not folder_path.is_dir():
        raise HTTPException(status_code=400, detail=f"Folder path '{data.folder_path}' does not exist or is not a directory")

    job_id = container.background_job_worker.create_batch_job(folder_path=folder_path, collection=data.collection)

    with container.sqlite_session_factory() as session:
        log_audit_event(
            session=session,
            user_id=current_user.id,
            username=current_user.username,
            action="BATCH_INGEST_START",
            resource_type="job",
            resource_id=job_id,
            details={"folder_path": data.folder_path, "collection": data.collection},
        )

    return BatchIngestResponseSchema(
        job_id=job_id,
        status="pending",
        total_files=len(list(folder_path.glob("*.pdf"))),
        message=f"Batch ingestion job {job_id} launched in background",
    )


@router.get("/jobs", response_model=JobListSchema, summary="List all background ingestion jobs")
def list_background_jobs(
    current_user: UserORM = Depends(require_role(["Admin", "Engineer"])),
    container: AppContainer = Depends(get_container),
) -> JobListSchema:
    """List all background processing jobs and progress."""
    with container.sqlite_session_factory() as session:
        jobs = session.scalars(select(IngestionJobORM).order_by(IngestionJobORM.created_at.desc())).all()
        return JobListSchema(
            jobs=[
                JobStatusSchema(
                    job_id=j.id,
                    status=j.status,
                    total_files=j.total_files,
                    processed_files=j.processed_files,
                    failed_files=j.failed_files,
                    progress_pct=j.progress_pct,
                    error_log=j.error_log,
                    created_at=j.created_at.isoformat(),
                    updated_at=j.updated_at.isoformat(),
                )
                for j in jobs
            ]
        )


@router.get("/jobs/{job_id}", response_model=JobStatusSchema, summary="Get background job status")
def get_job_status(
    job_id: str,
    current_user: UserORM = Depends(require_role(["Admin", "Engineer"])),
    container: AppContainer = Depends(get_container),
) -> JobStatusSchema:
    """Retrieve status, progress percentage, and error log for a specific job."""
    with container.sqlite_session_factory() as session:
        j = session.scalars(select(IngestionJobORM).where(IngestionJobORM.id == job_id)).first()
        if not j:
            raise HTTPException(status_code=404, detail="Job not found")

        return JobStatusSchema(
            job_id=j.id,
            status=j.status,
            total_files=j.total_files,
            processed_files=j.processed_files,
            failed_files=j.failed_files,
            progress_pct=j.progress_pct,
            error_log=j.error_log,
            created_at=j.created_at.isoformat(),
            updated_at=j.updated_at.isoformat(),
        )


@router.delete("/jobs/{job_id}", summary="Cancel or remove background job")
def cancel_job(
    job_id: str,
    current_user: UserORM = Depends(require_role(["Admin"])),
    container: AppContainer = Depends(get_container),
):
    """Cancel or delete a background job."""
    with container.sqlite_session_factory() as session:
        j = session.scalars(select(IngestionJobORM).where(IngestionJobORM.id == job_id)).first()
        if not j:
            raise HTTPException(status_code=404, detail="Job not found")

        j.status = "cancelled"
        session.commit()

        return {"message": f"Job {job_id} cancelled"}
