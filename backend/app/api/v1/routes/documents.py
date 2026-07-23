"""Document metadata endpoints with RBAC role checks and collection filtering."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
import io
import fitz
from pathlib import Path

from app.api.dependencies import get_container
from app.api.schemas import DeleteDocumentResponseSchema, DocumentListResponseSchema, IngestResponseDocumentSchema
from app.application.container import AppContainer
from app.core.security import require_role
from app.infrastructure.database.models import UserORM

router = APIRouter(tags=["documents"])


@router.get("/documents/{document_id}/page/{page_number}/preview", summary="Get PDF page preview image")
async def get_pdf_page_preview(
    document_id: int,
    page_number: int,
    container: AppContainer = Depends(get_container),
):
    """Render a specific page of an indexed PDF document as a PNG image."""
    document = await run_in_threadpool(container.document_repository.get_by_id, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")

    file_path = container.settings.dataset_directory / document.filename
    if not file_path.exists():
        # Fallback to search in root if not in dataset directory directly
        file_path = Path(document.filename)
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="PDF file not found on disk")

    try:
        doc = fitz.open(file_path)
        if page_number < 1 or page_number > doc.page_count:
            doc.close()
            raise HTTPException(status_code=400, detail="Page number out of range")
        page = doc[page_number - 1]
        pix = page.get_pixmap(dpi=110)
        img_bytes = pix.tobytes("png")
        doc.close()
        return StreamingResponse(io.BytesIO(img_bytes), media_type="image/png")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to render preview: {e}")


@router.get("/documents", response_model=DocumentListResponseSchema, summary="List indexed documents")
async def list_documents(
    collection: str = "Engineering",
    current_user: UserORM = Depends(require_role(["Admin", "Engineer", "Operator"])),
    container: AppContainer = Depends(get_container),
) -> DocumentListResponseSchema:
    """Return metadata for documents matching the selected collection."""

    documents = await run_in_threadpool(container.document_repository.list_all)
    # Filter documents by their collection membership
    filtered = [
        doc
        for doc in documents
        if getattr(doc, "collection", "Engineering").strip().lower() == collection.strip().lower()
    ]
    return DocumentListResponseSchema(
        documents=[IngestResponseDocumentSchema.model_validate(document) for document in filtered],
    )


@router.delete(
    "/documents/{document_id}",
    response_model=DeleteDocumentResponseSchema,
    summary="Delete a document and its indexed vectors",
)
async def delete_document(
    document_id: int,
    current_user: UserORM = Depends(require_role(["Admin"])),
    container: AppContainer = Depends(get_container),
) -> DeleteDocumentResponseSchema:
    """Delete a document, its chunks, and its stored vectors from its collection (Admin-only)."""

    document = await run_in_threadpool(container.document_repository.get_by_id, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")

    target_collection = getattr(document, "collection", "Engineering")

    vector_count = await run_in_threadpool(
        container.vector_store.delete,
        None,
        {"document_id": str(document_id)},
        target_collection,
    )

    await run_in_threadpool(container.chunk_repository.delete_by_document_id, document_id)
    deleted = await run_in_threadpool(container.document_repository.delete_by_id, document_id)

    from app.core.audit import log_audit_event
    with container.sqlite_session_factory() as session:
        log_audit_event(
            session=session,
            user_id=current_user.id,
            username=current_user.username,
            action="DOC_DELETE",
            resource_type="document",
            resource_id=str(document_id),
            details={"collection": target_collection},
        )

    return DeleteDocumentResponseSchema(
        id=document_id,
        deleted=deleted,
        vector_count=vector_count,
        message="Document deleted" if deleted else "Document was not deleted",
    )
