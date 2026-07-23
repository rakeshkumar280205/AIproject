"""API endpoints for managing multi-domain knowledge collections."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func

from app.api.dependencies import get_container
from app.api.schemas import CollectionListSchema, CollectionStatsSchema
from app.application.container import AppContainer
from app.core.security import get_current_user
from app.infrastructure.database.models import DocumentORM, UserORM

router = APIRouter(prefix="/collections", tags=["collections"])

SUPPORTED_COLLECTIONS = {
    "Engineering": ["Admin", "Engineer", "Operator", "Viewer"],
    "HR": ["Admin", "Engineer"],
    "Finance": ["Admin", "Engineer"],
    "Operations": ["Admin", "Engineer", "Operator"],
}


@router.get("", response_model=CollectionListSchema)
def list_collections(
    current_user: UserORM = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> CollectionListSchema:
    """List all available knowledge collections and statistics accessible to the user."""
    results: list[CollectionStatsSchema] = []

    with container.sqlite_session_factory() as session:
        for name, allowed_roles in SUPPORTED_COLLECTIONS.items():
            # Query document count and total chunk count in this collection
            doc_count = session.scalar(
                select(func.count(DocumentORM.id)).where(DocumentORM.collection == name)
            ) or 0
            chunk_count = session.scalar(
                select(func.sum(DocumentORM.chunk_count)).where(DocumentORM.collection == name)
            ) or 0

            # Fetch ChromaDB vector count for this collection
            vector_count = 0
            try:
                matches = container.vector_store.get_all(collection=name)
                vector_count = len(matches)
            except Exception:
                vector_count = int(chunk_count)

            results.append(
                CollectionStatsSchema(
                    collection_name=name,
                    document_count=doc_count,
                    chunk_count=int(chunk_count),
                    vector_count=vector_count,
                    permissions=allowed_roles,
                )
            )

    return CollectionListSchema(collections=results)


@router.get("/{collection_name}/stats", response_model=CollectionStatsSchema)
def get_collection_stats(
    collection_name: str,
    current_user: UserORM = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> CollectionStatsSchema:
    """Get detailed statistics for a single collection."""
    c_name = collection_name.strip().capitalize()
    if c_name not in SUPPORTED_COLLECTIONS:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Collection '{collection_name}' not found. Supported: {list(SUPPORTED_COLLECTIONS.keys())}",
        )

    allowed_roles = SUPPORTED_COLLECTIONS[c_name]
    with container.sqlite_session_factory() as session:
        doc_count = session.scalar(
            select(func.count(DocumentORM.id)).where(DocumentORM.collection == c_name)
        ) or 0
        chunk_count = session.scalar(
            select(func.sum(DocumentORM.chunk_count)).where(DocumentORM.collection == c_name)
        ) or 0

        vector_count = 0
        try:
            matches = container.vector_store.get_all(collection=c_name)
            vector_count = len(matches)
        except Exception:
            vector_count = int(chunk_count)

        return CollectionStatsSchema(
            collection_name=c_name,
            document_count=doc_count,
            chunk_count=int(chunk_count),
            vector_count=vector_count,
            permissions=allowed_roles,
        )
