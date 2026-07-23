"""API endpoints for Intelligent Document Processing (tables, figures, entities, graph, duplicates)."""

from __future__ import annotations

import json
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from app.api.dependencies import get_container
from app.api.schemas import (
    EntityDetailSchema,
    EntityListSchema,
    FigureDetailSchema,
    FigureListSchema,
    KnowledgeGraphEdgeSchema,
    KnowledgeGraphResponseSchema,
    NearDuplicateSchema,
    TableDetailSchema,
    TableListSchema,
)
from app.application.container import AppContainer
from app.core.security import get_current_user
from app.infrastructure.database.models import (
    DocumentORM,
    EntityORM,
    FigureORM,
    KnowledgeGraphEdgeORM,
    NearDuplicateORM,
    TableORM,
    UserORM,
)

router = APIRouter(prefix="/documents", tags=["idp"])


@router.get("/{document_id}/tables", response_model=TableListSchema)
def get_document_tables(
    document_id: int,
    current_user: UserORM = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> TableListSchema:
    """Retrieve all structured tables extracted from a document."""
    with container.sqlite_session_factory() as session:
        doc = session.scalars(select(DocumentORM).where(DocumentORM.id == document_id)).first()
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found")

        tables = session.scalars(
            select(TableORM).where(TableORM.document_id == document_id).order_by(TableORM.page_number.asc())
        ).all()

        results = []
        for t in tables:
            headers = []
            if t.headers_json:
                try:
                    headers = json.loads(t.headers_json)
                except Exception:
                    headers = []

            bbox = None
            if t.bounding_box_json:
                try:
                    bbox = json.loads(t.bounding_box_json)
                except Exception:
                    bbox = None

            results.append(
                TableDetailSchema(
                    id=t.id,
                    document_id=t.document_id,
                    page_number=t.page_number,
                    bounding_box=bbox,
                    rows_count=t.rows_count,
                    cols_count=t.cols_count,
                    headers=headers,
                    markdown_content=t.markdown_content,
                    csv_content=t.csv_content,
                )
            )

        return TableListSchema(document_id=document_id, tables=results)


@router.get("/{document_id}/figures", response_model=FigureListSchema)
def get_document_figures(
    document_id: int,
    current_user: UserORM = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> FigureListSchema:
    """Retrieve all figures, diagrams, and image captions extracted from a document."""
    with container.sqlite_session_factory() as session:
        doc = session.scalars(select(DocumentORM).where(DocumentORM.id == document_id)).first()
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found")

        figures = session.scalars(
            select(FigureORM).where(FigureORM.document_id == document_id).order_by(FigureORM.page_number.asc())
        ).all()

        results = []
        for f in figures:
            bbox = None
            if f.bounding_box_json:
                try:
                    bbox = json.loads(f.bounding_box_json)
                except Exception:
                    bbox = None

            results.append(
                FigureDetailSchema(
                    id=f.id,
                    document_id=f.document_id,
                    page_number=f.page_number,
                    bounding_box=bbox,
                    image_path=f.image_path,
                    caption=f.caption,
                    width=f.width,
                    height=f.height,
                )
            )

        return FigureListSchema(document_id=document_id, figures=results)


@router.get("/{document_id}/entities", response_model=EntityListSchema)
def get_document_entities(
    document_id: int,
    current_user: UserORM = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> EntityListSchema:
    """Retrieve extracted domain entities (Products, Components, Standards, Safety Notices)."""
    with container.sqlite_session_factory() as session:
        doc = session.scalars(select(DocumentORM).where(DocumentORM.id == document_id)).first()
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found")

        entities = session.scalars(
            select(EntityORM).where(EntityORM.document_id == document_id).order_by(EntityORM.page_number.asc())
        ).all()

        results = [
            EntityDetailSchema(
                id=e.id,
                document_id=e.document_id,
                entity_type=e.entity_type,
                entity_value=e.entity_value,
                page_number=e.page_number,
                confidence=e.confidence,
            )
            for e in entities
        ]

        return EntityListSchema(document_id=document_id, entities=results)


@router.get("/{document_id}/graph", response_model=KnowledgeGraphResponseSchema)
def get_document_knowledge_graph(
    document_id: int,
    current_user: UserORM = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> KnowledgeGraphResponseSchema:
    """Retrieve Knowledge Graph relationship edges for a document."""
    with container.sqlite_session_factory() as session:
        doc = session.scalars(select(DocumentORM).where(DocumentORM.id == document_id)).first()
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found")

        edges = session.scalars(
            select(KnowledgeGraphEdgeORM).where(
                (KnowledgeGraphEdgeORM.source_name == doc.filename) | (KnowledgeGraphEdgeORM.target_name == doc.filename)
            )
        ).all()

        results = []
        for eg in edges:
            meta = {}
            if eg.metadata_json:
                try:
                    meta = json.loads(eg.metadata_json)
                except Exception:
                    meta = {}
            results.append(
                KnowledgeGraphEdgeSchema(
                    id=eg.id,
                    source_name=eg.source_name,
                    source_type=eg.source_type,
                    target_name=eg.target_name,
                    target_type=eg.target_type,
                    relation=eg.relation,
                    metadata=meta,
                )
            )

        return KnowledgeGraphResponseSchema(document_id=document_id, edges=results)


@router.get("/{document_id}/duplicates", response_model=list[NearDuplicateSchema])
def get_near_duplicates(
    document_id: int,
    current_user: UserORM = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> list[NearDuplicateSchema]:
    """Retrieve near-duplicate document matches and revision similarity scores."""
    with container.sqlite_session_factory() as session:
        duplicates = session.scalars(
            select(NearDuplicateORM).where(NearDuplicateORM.document_id == document_id)
        ).all()

        return [
            NearDuplicateSchema(
                document_id=d.document_id,
                similar_document_id=d.similar_document_id,
                similarity_score=d.similarity_score,
                recommendation=d.recommendation,
            )
            for d in duplicates
        ]
