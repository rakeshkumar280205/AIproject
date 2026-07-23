"""API endpoints for user notifications."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select

from app.api.dependencies import get_container
from app.api.schemas import NotificationListSchema, NotificationSchema
from app.application.container import AppContainer
from app.core.security import get_current_user
from app.infrastructure.database.models import NotificationORM, UserORM

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=NotificationListSchema, summary="List user notifications")
def list_notifications(
    current_user: UserORM = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> NotificationListSchema:
    """Retrieve system event and workflow notifications."""
    with container.sqlite_session_factory() as session:
        notes = session.scalars(
            select(NotificationORM)
            .where((NotificationORM.user_id == current_user.id) | (NotificationORM.user_id == None))
            .order_by(NotificationORM.created_at.desc())
        ).all()

        return NotificationListSchema(
            notifications=[
                NotificationSchema(
                    id=n.id,
                    event_type=n.event_type,
                    message=n.message,
                    is_read=n.is_read,
                    created_at=n.created_at.isoformat(),
                )
                for n in notes
            ]
        )
