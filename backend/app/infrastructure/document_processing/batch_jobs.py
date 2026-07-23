"""Background job queue runner for batch document ingestion."""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from sqlalchemy import select


@dataclass
class IngestionTask:
    job_id: str
    folder_path: Path
    collection: str


class BackgroundJobWorker:
    """Manages non-blocking background batch ingestion jobs."""

    def __init__(self, container: Any, max_workers: int = 4) -> None:
        self.container = container
        self.executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="idp_job")

    def create_batch_job(self, folder_path: Path, collection: str = "Engineering") -> str:
        """Initialize a new batch ingestion job record."""
        job_id = f"job_{uuid4().hex[:12]}"
        from app.infrastructure.database.models import IngestionJobORM

        pdf_files = list(folder_path.glob("*.pdf")) if folder_path.exists() else []

        with self.container.sqlite_session_factory() as session:
            job_row = IngestionJobORM(
                id=job_id,
                status="pending",
                total_files=len(pdf_files),
                processed_files=0,
                failed_files=0,
                progress_pct=0.0,
            )
            session.add(job_row)
            session.commit()

        # Submit to background executor
        self.executor.submit(self._process_batch, job_id, pdf_files, collection)
        return job_id

    def _process_batch(self, job_id: str, pdf_files: list[Path], collection: str) -> None:
        """Process batch of files in background thread."""
        from app.infrastructure.database.models import IngestionJobORM

        with self.container.sqlite_session_factory() as session:
            job = session.scalars(select(IngestionJobORM).where(IngestionJobORM.id == job_id)).first()
            if not job:
                return

            job.status = "processing"
            session.commit()

            processed = 0
            failed = 0

            for pdf_file in pdf_files:
                try:
                    self.container.ingestion_service.ingest_pdf(pdf_file, collection=collection)
                    processed += 1
                except Exception as exc:
                    failed += 1
                    error_msg = f"Failed {pdf_file.name}: {exc}"
                    job.error_log = (job.error_log or "") + f"\n{error_msg}"

                total = len(pdf_files)
                job.processed_files = processed
                job.failed_files = failed
                job.progress_pct = round(((processed + failed) / max(1, total)) * 100.0, 2)
                session.commit()

            job.status = "completed" if failed == 0 else "completed_with_errors"
            job.progress_pct = 100.0
            session.commit()
