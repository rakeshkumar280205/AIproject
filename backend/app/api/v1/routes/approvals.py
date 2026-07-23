"""API endpoints for Human-in-the-Loop (HITL) approval workflows."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from app.api.dependencies import get_container
from app.api.schemas import ApprovalActionSchema, ApprovalRequestSchema
from app.application.container import AppContainer
from app.core.security import get_current_user, require_role
from app.infrastructure.database.models import ApprovalRequestORM, UserORM

router = APIRouter(prefix="/approvals", tags=["approvals"])


@router.get("", response_model=list[ApprovalRequestSchema], summary="List pending approval requests")
def list_approvals(
    current_user: UserORM = Depends(require_role(["Admin", "Engineer"])),
    container: AppContainer = Depends(get_container),
) -> list[ApprovalRequestSchema]:
    """Retrieve queue of reports and content drafts pending review."""
    with container.sqlite_session_factory() as session:
        requests = session.scalars(select(ApprovalRequestORM).order_by(ApprovalRequestORM.created_at.desc())).all()
        return [
            ApprovalRequestSchema(
                id=a.id,
                workflow_run_id=a.workflow_run_id,
                requester_username=a.requester_username,
                reviewer_username=a.reviewer_username,
                status=a.status,
                content_draft=a.content_draft,
                comments=a.comments,
                created_at=a.created_at.isoformat(),
            )
            for a in requests
        ]


@router.post("/{approval_id}", response_model=ApprovalRequestSchema, summary="Approve, reject, or request revision")
def action_approval(
    approval_id: int,
    action_in: ApprovalActionSchema,
    current_user: UserORM = Depends(require_role(["Admin", "Engineer"])),
    container: AppContainer = Depends(get_container),
) -> ApprovalRequestSchema:
    """Action an approval request (approve, reject, or request_revision)."""
    with container.sqlite_session_factory() as session:
        app_req = session.scalars(select(ApprovalRequestORM).where(ApprovalRequestORM.id == approval_id)).first()
        if not app_req:
            raise HTTPException(status_code=404, detail="Approval request not found")

        app_req.status = action_in.action
        app_req.reviewer_username = current_user.username
        app_req.comments = action_in.comments
        session.commit()

        return ApprovalRequestSchema(
            id=app_req.id,
            workflow_run_id=app_req.workflow_run_id,
            requester_username=app_req.requester_username,
            reviewer_username=app_req.reviewer_username,
            status=app_req.status,
            content_draft=app_req.content_draft,
            comments=app_req.comments,
            created_at=app_req.created_at.isoformat(),
        )
