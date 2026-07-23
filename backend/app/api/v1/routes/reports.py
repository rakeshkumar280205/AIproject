"""API endpoints for Generated Technical, Compliance, and Audit Reports."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from app.api.dependencies import get_container
from app.api.schemas import ReportCreateRequestSchema, ReportListSchema, ReportSchema
from app.application.container import AppContainer
from app.core.security import get_current_user, require_role
from app.infrastructure.database.models import GeneratedReportORM, UserORM

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("", response_model=ReportListSchema, summary="List generated reports")
def list_reports(
    current_user: UserORM = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> ReportListSchema:
    """Retrieve list of all generated reports."""
    with container.sqlite_session_factory() as session:
        reports = session.scalars(select(GeneratedReportORM).order_by(GeneratedReportORM.created_at.desc())).all()
        return ReportListSchema(
            reports=[
                ReportSchema(
                    id=r.id,
                    title=r.title,
                    report_type=r.report_type,
                    content_markdown=r.content_markdown,
                    export_format=r.export_format,
                    created_at=r.created_at.isoformat(),
                )
                for r in reports
            ]
        )


@router.post("", response_model=ReportSchema, summary="Create a report")
def create_report(
    req: ReportCreateRequestSchema,
    current_user: UserORM = Depends(require_role(["Admin", "Engineer", "Operator"])),
    container: AppContainer = Depends(get_container),
) -> ReportSchema:
    """Save a new generated report."""
    with container.sqlite_session_factory() as session:
        report_orm = GeneratedReportORM(
            title=req.title,
            report_type=req.report_type,
            content_markdown=req.content_markdown,
            export_format=req.export_format,
        )
        session.add(report_orm)
        session.commit()

        return ReportSchema(
            id=report_orm.id,
            title=report_orm.title,
            report_type=report_orm.report_type,
            content_markdown=report_orm.content_markdown,
            export_format=report_orm.export_format,
            created_at=report_orm.created_at.isoformat(),
        )
