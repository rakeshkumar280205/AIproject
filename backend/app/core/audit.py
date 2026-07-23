"""Audit trail logging helper for enterprise compliance."""

from __future__ import annotations

import json
from typing import Any
from sqlalchemy.orm import Session

from app.infrastructure.database.models import AuditLogORM


def log_audit_event(
    session: Session,
    username: str,
    action: str,
    user_id: int | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    details: dict[str, Any] | None = None,
    ip_address: str | None = None,
) -> AuditLogORM:
    """Record an audit trail event in the SQLite database."""
    entry = AuditLogORM(
        user_id=user_id,
        username=username,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details_json=json.dumps(details) if details else None,
        ip_address=ip_address,
    )
    session.add(entry)
    session.commit()
    return entry
