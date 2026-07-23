"""API endpoints for document versioning, rollback, and metadata comparison."""

from __future__ import annotations

import json
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from app.api.dependencies import get_container
from app.api.schemas import (
    DocumentCompareResponseSchema,
    DocumentRollbackResponseSchema,
    DocumentVersionListSchema,
    DocumentVersionSchema,
)
from app.application.container import AppContainer
from app.core.audit import log_audit_event
from app.core.security import get_current_user, require_role
from app.infrastructure.database.models import DocumentORM, DocumentVersionORM, UserORM

router = APIRouter(prefix="/documents", tags=["document-versions"])


@router.get("/{document_id}/versions", response_model=DocumentVersionListSchema)
def get_document_versions(
    document_id: int,
    current_user: UserORM = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> DocumentVersionListSchema:
    """Retrieve version history for a specific document."""
    with container.sqlite_session_factory() as session:
        doc = session.scalars(select(DocumentORM).where(DocumentORM.id == document_id)).first()
        if not doc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

        versions = session.scalars(
            select(DocumentVersionORM)
            .where(DocumentVersionORM.document_id == document_id)
            .order_by(DocumentVersionORM.version_number.desc())
        ).all()

        # If no version rows exist yet, create initial version 1 entry
        if not versions:
            initial_v = DocumentVersionORM(
                document_id=doc.id,
                version_number=1,
                sha256=doc.sha256,
                page_count=doc.page_count,
                chunk_count=doc.chunk_count,
                metadata_json=json.dumps({"collection": doc.collection, "filename": doc.filename}),
            )
            session.add(initial_v)
            session.commit()
            versions = [initial_v]

        version_schemas = [
            DocumentVersionSchema(
                version_number=v.version_number,
                sha256=v.sha256,
                page_count=v.page_count,
                chunk_count=v.chunk_count,
                created_at=v.created_at.isoformat(),
            )
            for v in versions
        ]

        return DocumentVersionListSchema(
            document_id=doc.id,
            filename=doc.filename,
            active_version=doc.active_version,
            versions=version_schemas,
        )


@router.post("/{document_id}/rollback/{target_version}")
def rollback_document_version(
    document_id: int,
    target_version: int,
    current_user: UserORM = Depends(require_role(["Admin", "Engineer"])),
    container: AppContainer = Depends(get_container),
):
    """Rollback active document to a previous historical version."""
    with container.sqlite_session_factory() as session:
        doc = session.scalars(select(DocumentORM).where(DocumentORM.id == document_id)).first()
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found")

        version_row = session.scalars(
            select(DocumentVersionORM).where(
                DocumentVersionORM.document_id == document_id,
                DocumentVersionORM.version_number == target_version,
            )
        ).first()

        if not version_row:
            raise HTTPException(status_code=404, detail=f"Version {target_version} not found for document {document_id}")

        doc.active_version = target_version
        doc.sha256 = version_row.sha256
        doc.page_count = version_row.page_count
        doc.chunk_count = version_row.chunk_count
        session.commit()

        log_audit_event(
            session=session,
            user_id=current_user.id,
            username=current_user.username,
            action="DOC_ROLLBACK",
            resource_type="document",
            resource_id=str(document_id),
            details={"target_version": target_version, "filename": doc.filename},
        )

        return {
            "document_id": doc.id,
            "filename": doc.filename,
            "active_version": doc.active_version,
            "message": f"Successfully rolled back document {doc.filename} to version {target_version}",
        }


@router.get("/{document_id}/compare/{target_version}", response_model=DocumentCompareResponseSchema)
def compare_document_versions(
    document_id: int,
    target_version: int,
    current_user: UserORM = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> DocumentCompareResponseSchema:
    """Compare metadata between active document version and a historical version."""
    with container.sqlite_session_factory() as session:
        doc = session.scalars(select(DocumentORM).where(DocumentORM.id == document_id)).first()
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found")

        version_row = session.scalars(
            select(DocumentVersionORM).where(
                DocumentVersionORM.document_id == document_id,
                DocumentVersionORM.version_number == target_version,
            )
        ).first()

        if not version_row:
            raise HTTPException(status_code=404, detail=f"Version {target_version} not found")

        changes = {
            "sha256_changed": doc.sha256 != version_row.sha256,
            "active_sha256": doc.sha256,
            "target_sha256": version_row.sha256,
            "page_count_delta": doc.page_count - version_row.page_count,
            "chunk_count_delta": doc.chunk_count - version_row.chunk_count,
        }

        return DocumentCompareResponseSchema(
            document_id=doc.id,
            filename=doc.filename,
            active_version=doc.active_version,
            target_version=target_version,
            changes=changes,
        )
