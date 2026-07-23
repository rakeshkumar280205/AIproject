"""API endpoints for Cost & Token Analytics dashboard."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select

from app.api.dependencies import get_container
from app.api.schemas import AnalyticsDashboardSchema
from app.application.container import AppContainer
from app.core.security import require_role
from app.infrastructure.database.models import TokenAnalyticsORM, UserORM, WorkflowRunORM

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("", response_model=AnalyticsDashboardSchema, summary="Get token and cost analytics dashboard metrics")
def get_analytics_dashboard(
    current_user: UserORM = Depends(require_role(["Admin"])),
    container: AppContainer = Depends(get_container),
) -> AnalyticsDashboardSchema:
    """Retrieve cost, token consumption, and duration metrics."""
    with container.sqlite_session_factory() as session:
        prompt_sum = session.scalar(select(func.sum(TokenAnalyticsORM.prompt_tokens))) or 0
        comp_sum = session.scalar(select(func.sum(TokenAnalyticsORM.completion_tokens))) or 0
        total_tokens = session.scalar(select(func.sum(TokenAnalyticsORM.total_tokens))) or 0
        cost_sum = session.scalar(select(func.sum(TokenAnalyticsORM.estimated_cost_usd))) or 0.0
        duration_avg = session.scalar(select(func.avg(TokenAnalyticsORM.duration_ms))) or 0.0

        tool_calls = session.scalar(select(func.sum(WorkflowRunORM.tool_calls_count))) or 0
        wf_runs = session.scalar(select(func.count(WorkflowRunORM.id))) or 0

        return AnalyticsDashboardSchema(
            total_prompt_tokens=int(prompt_sum),
            total_completion_tokens=int(comp_sum),
            total_tokens=int(total_tokens),
            total_tool_calls=int(tool_calls),
            total_workflow_runs=int(wf_runs),
            total_estimated_cost_usd=round(float(cost_sum), 4),
            average_workflow_duration_ms=round(float(duration_avg), 2),
        )
