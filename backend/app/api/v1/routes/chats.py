"""API endpoints for multi-user conversation management, search, and history."""

from __future__ import annotations

import json
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, or_

from app.api.dependencies import get_container
from app.api.schemas import ChatDetailSchema, ChatListItemSchema, ChatRenameRequestSchema
from app.application.container import AppContainer
from app.core.security import get_current_user
from app.infrastructure.database.models import ChatORM, MessageORM, UserORM

router = APIRouter(prefix="/chats", tags=["chats"])


@router.get("", response_model=list[ChatListItemSchema])
def list_chats(
    search: str | None = Query(default=None, description="Filter chats by title or query content"),
    archived: bool = Query(default=False, description="Include archived chats"),
    current_user: UserORM = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> list[ChatListItemSchema]:
    """List active user conversations ordered by last update time."""
    with container.sqlite_session_factory() as session:
        stmt = select(ChatORM).where(ChatORM.is_deleted == False)

        if current_user.username != "legacy_admin" and current_user.role != "Admin":
            stmt = stmt.where(ChatORM.user_id == current_user.id)

        if not archived:
            stmt = stmt.where(ChatORM.is_archived == False)

        if search:
            search_pattern = f"%{search.strip()}%"
            stmt = stmt.where(or_(ChatORM.title.like(search_pattern), ChatORM.memory_summary.like(search_pattern)))

        stmt = stmt.order_by(ChatORM.is_pinned.desc(), ChatORM.updated_at.desc())
        chats = session.scalars(stmt).all()

        return [
            ChatListItemSchema(
                id=c.id,
                title=c.title,
                collection_name=c.collection_name,
                is_pinned=c.is_pinned,
                is_archived=c.is_archived,
                created_at=c.created_at.isoformat(),
                updated_at=c.updated_at.isoformat(),
            )
            for c in chats
        ]


@router.get("/{chat_id}", response_model=ChatDetailSchema)
def get_chat_detail(
    chat_id: str,
    current_user: UserORM = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> ChatDetailSchema:
    """Retrieve complete message history and metadata for a single chat."""
    with container.sqlite_session_factory() as session:
        stmt = select(ChatORM).where(ChatORM.id == chat_id, ChatORM.is_deleted == False)
        if current_user.username != "legacy_admin" and current_user.role != "Admin":
            stmt = stmt.where(ChatORM.user_id == current_user.id)

        chat = session.scalars(stmt).first()
        if not chat:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat conversation not found")

        messages = session.scalars(
            select(MessageORM).where(MessageORM.chat_id == chat_id).order_by(MessageORM.created_at.asc())
        ).all()

        msg_list: list[dict[str, Any]] = []
        for m in messages:
            sources = []
            if m.sources_json:
                try:
                    sources = json.loads(m.sources_json)
                except Exception:
                    sources = []
            msg_list.append({
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "sources": sources,
                "confidence_score": m.confidence_score,
                "latency_seconds": m.latency_seconds,
                "created_at": m.created_at.isoformat(),
            })

        return ChatDetailSchema(
            id=chat.id,
            title=chat.title,
            collection_name=chat.collection_name,
            memory_summary=chat.memory_summary,
            is_pinned=chat.is_pinned,
            is_archived=chat.is_archived,
            messages=msg_list,
            created_at=chat.created_at.isoformat(),
            updated_at=chat.updated_at.isoformat(),
        )


@router.patch("/{chat_id}/rename", response_model=ChatListItemSchema)
def rename_chat(
    chat_id: str,
    data: ChatRenameRequestSchema,
    current_user: UserORM = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> ChatListItemSchema:
    """Rename a conversation title."""
    with container.sqlite_session_factory() as session:
        stmt = select(ChatORM).where(ChatORM.id == chat_id, ChatORM.is_deleted == False)
        if current_user.username != "legacy_admin" and current_user.role != "Admin":
            stmt = stmt.where(ChatORM.user_id == current_user.id)

        chat = session.scalars(stmt).first()
        if not chat:
            raise HTTPException(status_code=404, detail="Chat not found")

        chat.title = data.title.strip()
        session.commit()
        session.refresh(chat)

        return ChatListItemSchema(
            id=chat.id,
            title=chat.title,
            collection_name=chat.collection_name,
            is_pinned=chat.is_pinned,
            is_archived=chat.is_archived,
            created_at=chat.created_at.isoformat(),
            updated_at=chat.updated_at.isoformat(),
        )


@router.post("/{chat_id}/pin", response_model=ChatListItemSchema)
def toggle_pin_chat(
    chat_id: str,
    current_user: UserORM = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> ChatListItemSchema:
    """Toggle pin status for a chat."""
    with container.sqlite_session_factory() as session:
        stmt = select(ChatORM).where(ChatORM.id == chat_id, ChatORM.is_deleted == False)
        if current_user.username != "legacy_admin" and current_user.role != "Admin":
            stmt = stmt.where(ChatORM.user_id == current_user.id)

        chat = session.scalars(stmt).first()
        if not chat:
            raise HTTPException(status_code=404, detail="Chat not found")

        chat.is_pinned = not chat.is_pinned
        session.commit()
        session.refresh(chat)

        return ChatListItemSchema(
            id=chat.id,
            title=chat.title,
            collection_name=chat.collection_name,
            is_pinned=chat.is_pinned,
            is_archived=chat.is_archived,
            created_at=chat.created_at.isoformat(),
            updated_at=chat.updated_at.isoformat(),
        )


@router.post("/{chat_id}/archive", response_model=ChatListItemSchema)
def toggle_archive_chat(
    chat_id: str,
    current_user: UserORM = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> ChatListItemSchema:
    """Toggle archive status for a chat."""
    with container.sqlite_session_factory() as session:
        stmt = select(ChatORM).where(ChatORM.id == chat_id, ChatORM.is_deleted == False)
        if current_user.username != "legacy_admin" and current_user.role != "Admin":
            stmt = stmt.where(ChatORM.user_id == current_user.id)

        chat = session.scalars(stmt).first()
        if not chat:
            raise HTTPException(status_code=404, detail="Chat not found")

        chat.is_archived = not chat.is_archived
        session.commit()
        session.refresh(chat)

        return ChatListItemSchema(
            id=chat.id,
            title=chat.title,
            collection_name=chat.collection_name,
            is_pinned=chat.is_pinned,
            is_archived=chat.is_archived,
            created_at=chat.created_at.isoformat(),
            updated_at=chat.updated_at.isoformat(),
        )


@router.delete("/{chat_id}")
def soft_delete_chat(
    chat_id: str,
    current_user: UserORM = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
):
    """Soft delete a chat conversation."""
    with container.sqlite_session_factory() as session:
        stmt = select(ChatORM).where(ChatORM.id == chat_id, ChatORM.is_deleted == False)
        if current_user.username != "legacy_admin" and current_user.role != "Admin":
            stmt = stmt.where(ChatORM.user_id == current_user.id)

        chat = session.scalars(stmt).first()
        if not chat:
            raise HTTPException(status_code=404, detail="Chat not found")

        chat.is_deleted = True
        session.commit()

        return {"message": f"Chat {chat_id} deleted successfully"}
