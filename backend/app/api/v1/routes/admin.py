"""Administration endpoints for User RBAC management, Audit Trail search, and CSV export."""

from __future__ import annotations

import csv
import io
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select, func, desc

from app.api.dependencies import get_container
from app.api.schemas import AuditLogListSchema, AuditLogSchema, RoleUpdateSchema, UserAdminSchema
from app.application.container import AppContainer
from app.core.audit import log_audit_event
from app.core.security import require_role
from app.infrastructure.database.models import AuditLogORM, UserORM

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/users", response_model=list[UserAdminSchema])
def list_admin_users(
    current_user: UserORM = Depends(require_role(["Admin"])),
    container: AppContainer = Depends(get_container),
) -> list[UserAdminSchema]:
    """List all registered system users and their active roles."""
    with container.sqlite_session_factory() as session:
        users = session.scalars(select(UserORM).order_by(UserORM.id.asc())).all()
        return [
            UserAdminSchema(
                id=u.id,
                username=u.username,
                role=u.role,
                email=u.email,
                is_active=u.is_active,
                created_at=u.created_at.isoformat(),
            )
            for u in users
        ]


@router.patch("/users/{user_id}/role", response_model=UserAdminSchema)
def update_user_role(
    user_id: int,
    data: RoleUpdateSchema,
    current_user: UserORM = Depends(require_role(["Admin"])),
    container: AppContainer = Depends(get_container),
) -> UserAdminSchema:
    """Update a user's role authorization tier."""
    role_norm = data.role.strip().capitalize()
    allowed_roles = {"Admin", "Engineer", "Operator", "Viewer"}
    if role_norm not in allowed_roles:
        raise HTTPException(status_code=400, detail=f"Role must be one of {sorted(allowed_roles)}")

    with container.sqlite_session_factory() as session:
        user = session.scalars(select(UserORM).where(UserORM.id == user_id)).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        old_role = user.role
        user.role = role_norm
        session.commit()

        log_audit_event(
            session=session,
            user_id=current_user.id,
            username=current_user.username,
            action="ROLE_CHANGE",
            resource_type="user",
            resource_id=str(user_id),
            details={"old_role": old_role, "new_role": role_norm},
        )

        return UserAdminSchema(
            id=user.id,
            username=user.username,
            role=user.role,
            email=user.email,
            is_active=user.is_active,
            created_at=user.created_at.isoformat(),
        )


@router.delete("/users/{user_id}")
def delete_user(
    user_id: int,
    current_user: UserORM = Depends(require_role(["Admin"])),
    container: AppContainer = Depends(get_container),
):
    """Deactivate or remove a user account."""
    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot delete your own admin account")

    with container.sqlite_session_factory() as session:
        user = session.scalars(select(UserORM).where(UserORM.id == user_id)).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        username = user.username
        session.delete(user)
        session.commit()

        log_audit_event(
            session=session,
            user_id=current_user.id,
            username=current_user.username,
            action="USER_DELETE",
            resource_type="user",
            resource_id=str(user_id),
            details={"deleted_username": username},
        )

        return {"message": f"User {username} deleted successfully"}


@router.get("/audit-logs", response_model=AuditLogListSchema)
def get_audit_logs(
    action: str | None = Query(default=None, description="Filter by action name"),
    username: str | None = Query(default=None, description="Filter by username"),
    limit: int = Query(default=50, ge=1, le=500),
    current_user: UserORM = Depends(require_role(["Admin"])),
    container: AppContainer = Depends(get_container),
) -> AuditLogListSchema:
    """Query and filter security audit log history."""
    with container.sqlite_session_factory() as session:
        stmt = select(AuditLogORM)
        if action:
            stmt = stmt.where(AuditLogORM.action == action.strip())
        if username:
            stmt = stmt.where(AuditLogORM.username == username.strip())

        total = session.scalar(select(func.count(AuditLogORM.id))) or 0
        logs = session.scalars(stmt.order_by(desc(AuditLogORM.timestamp)).limit(limit)).all()

        log_schemas = [
            AuditLogSchema(
                id=l.id,
                username=l.username,
                action=l.action,
                resource_type=l.resource_type,
                resource_id=l.resource_id,
                details_json=l.details_json,
                ip_address=l.ip_address,
                timestamp=l.timestamp.isoformat(),
            )
            for l in logs
        ]

        return AuditLogListSchema(total=total, logs=log_schemas)


@router.get("/audit-logs/export")
def export_audit_logs_csv(
    current_user: UserORM = Depends(require_role(["Admin"])),
    container: AppContainer = Depends(get_container),
):
    """Export complete audit trail log entries as a CSV download."""
    with container.sqlite_session_factory() as session:
        logs = session.scalars(select(AuditLogORM).order_by(desc(AuditLogORM.timestamp))).all()

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["ID", "Timestamp", "Username", "User ID", "Action", "Resource Type", "Resource ID", "IP Address", "Details"])

        for l in logs:
            writer.writerow([
                l.id,
                l.timestamp.isoformat(),
                l.username,
                l.user_id or "",
                l.action,
                l.resource_type or "",
                l.resource_id or "",
                l.ip_address or "",
                l.details_json or "",
            ])

        csv_content = output.getvalue()
        return Response(
            content=csv_content,
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=audit_logs_export.csv"},
        )
