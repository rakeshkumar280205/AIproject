"""Document metadata endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool

from app.api.dependencies import get_container
from app.api.schemas import DeleteDocumentResponseSchema, DocumentListResponseSchema, IngestResponseDocumentSchema
from app.application.container import AppContainer

router = APIRouter(tags=["documents"])


@router.get("/documents", response_model=DocumentListResponseSchema, summary="List indexed documents")
async def list_documents(container: AppContainer = Depends(get_container)) -> DocumentListResponseSchema:
    """Return metadata for all indexed documents."""

    documents = await run_in_threadpool(container.document_repository.list_all)
    return DocumentListResponseSchema(
        documents=[IngestResponseDocumentSchema.model_validate(document) for document in documents],
    )


@router.delete(
    "/documents/{document_id}",
    response_model=DeleteDocumentResponseSchema,
    summary="Delete a document and its indexed vectors",
)
async def delete_document(document_id: int, container: AppContainer = Depends(get_container)) -> DeleteDocumentResponseSchema:
    """Delete a document, its chunks, and its stored vectors."""

    document = await run_in_threadpool(container.document_repository.get_by_id, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")

    vector_count = await run_in_threadpool(
        container.vector_store.delete,
        None,
        {"document_id": str(document_id)},
    )

    await run_in_threadpool(container.chunk_repository.delete_by_document_id, document_id)
    deleted = await run_in_threadpool(container.document_repository.delete_by_id, document_id)

    return DeleteDocumentResponseSchema(
        id=document_id,
        deleted=deleted,
        vector_count=vector_count,
        message="Document deleted" if deleted else "Document was not deleted",
    )
