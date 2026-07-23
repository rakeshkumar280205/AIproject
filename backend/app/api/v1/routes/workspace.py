"""API endpoints for Personal Workspace saved items."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from app.api.dependencies import get_container
from app.api.schemas import WorkspaceAddSchema, WorkspaceItemSchema, WorkspaceListSchema
from app.application.container import AppContainer
from app.core.security import get_current_user
from app.infrastructure.database.models import UserORM, WorkspaceItemORM

router = APIRouter(prefix="/workspace", tags=["workspace"])


@router.get("", response_model=WorkspaceListSchema, summary="Get personal workspace saved items")
def get_workspace_items(
    current_user: UserORM = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> WorkspaceListSchema:
    """Retrieve saved workflows, prompts, reports, and favorite searches."""
    with container.sqlite_session_factory() as session:
        items = session.scalars(
            select(WorkspaceItemORM)
            .where(WorkspaceItemORM.user_id == current_user.id)
            .order_by(WorkspaceItemORM.created_at.desc())
        ).all()

        return WorkspaceListSchema(
            items=[
                WorkspaceItemSchema(
                    id=it.id,
                    item_type=it.item_type,
                    item_name=it.item_name,
                    item_id=it.item_id,
                    is_favorite=it.is_favorite,
                    created_at=it.created_at.isoformat(),
                )
                for it in items
            ]
        )


@router.post("", response_model=WorkspaceItemSchema, summary="Add item to workspace")
def add_workspace_item(
    req: WorkspaceAddSchema,
    current_user: UserORM = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> WorkspaceItemSchema:
    """Save an item to user's workspace."""
    with container.sqlite_session_factory() as session:
        item = WorkspaceItemORM(
            user_id=current_user.id,
            item_type=req.item_type,
            item_name=req.item_name,
            item_id=req.item_id,
            is_favorite=req.is_favorite,
        )
        session.add(item)
        session.commit()

        return WorkspaceItemSchema(
            id=item.id,
            item_type=item.item_type,
            item_name=item.item_name,
            item_id=item.item_id,
            is_favorite=item.is_favorite,
            created_at=item.created_at.isoformat(),
        )
