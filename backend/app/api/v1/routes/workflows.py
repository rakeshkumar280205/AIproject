"""API endpoints for managing and executing AI Workflows."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from app.api.dependencies import get_container
from app.api.schemas import (
    WorkflowExecuteRequestSchema,
    WorkflowListSchema,
    WorkflowRunListSchema,
    WorkflowRunSchema,
    WorkflowSchema,
)
from app.application.container import AppContainer
from app.core.security import get_current_user, require_role
from app.infrastructure.database.models import UserORM, WorkflowORM, WorkflowRunORM

router = APIRouter(prefix="", tags=["workflows"])


@router.get("/workflows", response_model=WorkflowListSchema, summary="List all workflow definitions")
def list_workflows(
    current_user: UserORM = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> WorkflowListSchema:
    """Retrieve all available automated workflows."""
    with container.sqlite_session_factory() as session:
        wfs = session.scalars(select(WorkflowORM).where(WorkflowORM.is_active == True)).all()
        results = []
        for w in wfs:
            steps = json.loads(w.steps_json) if w.steps_json else []
            tools = json.loads(w.required_tools_json) if w.required_tools_json else []
            results.append(
                WorkflowSchema(
                    id=w.id,
                    title=w.title,
                    category=w.category,
                    description=w.description,
                    steps=steps,
                    required_tools=tools,
                    is_active=w.is_active,
                    created_at=w.created_at.isoformat(),
                )
            )
        return WorkflowListSchema(workflows=results)


@router.post("/workflows", response_model=WorkflowSchema, summary="Create a new custom workflow definition")
def create_workflow(
    wf_in: WorkflowSchema,
    current_user: UserORM = Depends(require_role(["Admin", "Engineer"])),
    container: AppContainer = Depends(get_container),
) -> WorkflowSchema:
    """Create a new reusable workflow definition."""
    with container.sqlite_session_factory() as session:
        existing = session.scalars(select(WorkflowORM).where(WorkflowORM.id == wf_in.id)).first()
        if existing:
            raise HTTPException(status_code=400, detail=f"Workflow with ID '{wf_in.id}' already exists")

        wf_orm = WorkflowORM(
            id=wf_in.id,
            title=wf_in.title,
            category=wf_in.category,
            description=wf_in.description,
            steps_json=json.dumps(wf_in.steps),
            required_tools_json=json.dumps(wf_in.required_tools),
            is_active=True,
        )
        session.add(wf_orm)
        session.commit()

        return WorkflowSchema(
            id=wf_orm.id,
            title=wf_orm.title,
            category=wf_orm.category,
            description=wf_orm.description,
            steps=wf_in.steps,
            required_tools=wf_in.required_tools,
            is_active=True,
            created_at=datetime.now(tz=UTC).isoformat(),
        )


@router.patch("/workflows/{workflow_id}", response_model=WorkflowSchema, summary="Update workflow definition")
def update_workflow(
    workflow_id: str,
    wf_in: WorkflowSchema,
    current_user: UserORM = Depends(require_role(["Admin", "Engineer"])),
    container: AppContainer = Depends(get_container),
) -> WorkflowSchema:
    """Update existing workflow properties."""
    with container.sqlite_session_factory() as session:
        wf = session.scalars(select(WorkflowORM).where(WorkflowORM.id == workflow_id)).first()
        if not wf:
            raise HTTPException(status_code=404, detail="Workflow not found")

        wf.title = wf_in.title
        wf.category = wf_in.category
        wf.description = wf_in.description
        wf.steps_json = json.dumps(wf_in.steps)
        wf.required_tools_json = json.dumps(wf_in.required_tools)
        session.commit()

        return WorkflowSchema(
            id=wf.id,
            title=wf.title,
            category=wf.category,
            description=wf.description,
            steps=wf_in.steps,
            required_tools=wf_in.required_tools,
            is_active=wf.is_active,
            created_at=wf.created_at.isoformat(),
        )


@router.delete("/workflows/{workflow_id}", summary="Delete workflow definition")
def delete_workflow(
    workflow_id: str,
    current_user: UserORM = Depends(require_role(["Admin"])),
    container: AppContainer = Depends(get_container),
):
    """Deactivate or remove a workflow definition."""
    with container.sqlite_session_factory() as session:
        wf = session.scalars(select(WorkflowORM).where(WorkflowORM.id == workflow_id)).first()
        if not wf:
            raise HTTPException(status_code=404, detail="Workflow not found")

        wf.is_active = False
        session.commit()
        return {"message": f"Workflow {workflow_id} deactivated"}


@router.post("/workflows/{workflow_id}/execute", response_model=WorkflowRunSchema, summary="Execute workflow run")
def execute_workflow_run(
    workflow_id: str,
    req: WorkflowExecuteRequestSchema,
    current_user: UserORM = Depends(require_role(["Admin", "Engineer", "Operator"])),
    container: AppContainer = Depends(get_container),
) -> WorkflowRunSchema:
    """Trigger execution of an automated workflow plan."""
    res = container.workflow_engine.execute_workflow(
        workflow_id=workflow_id,
        input_goal=req.input_goal,
        user_id=current_user.id,
    )

    return WorkflowRunSchema(
        run_id=res.run_id,
        workflow_id=res.workflow_id,
        status=res.status,
        steps_completed=res.steps_completed,
        total_steps=res.total_steps,
        tool_calls_count=res.tool_calls_count,
        prompt_tokens=res.prompt_tokens,
        completion_tokens=res.completion_tokens,
        total_duration_ms=res.execution_time_ms,
        result_markdown=res.result_markdown,
        created_at=datetime.now(tz=UTC).isoformat(),
    )


@router.get("/workflow-runs", response_model=WorkflowRunListSchema, summary="List workflow execution history")
def list_workflow_runs(
    current_user: UserORM = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> WorkflowRunListSchema:
    """Retrieve history of past workflow runs."""
    with container.sqlite_session_factory() as session:
        runs = session.scalars(select(WorkflowRunORM).order_by(WorkflowRunORM.created_at.desc())).all()
        return WorkflowRunListSchema(
            runs=[
                WorkflowRunSchema(
                    run_id=r.id,
                    workflow_id=r.workflow_id,
                    status=r.status,
                    steps_completed=r.steps_completed,
                    total_steps=r.total_steps,
                    tool_calls_count=r.tool_calls_count,
                    prompt_tokens=r.prompt_tokens,
                    completion_tokens=r.completion_tokens,
                    total_duration_ms=r.total_duration_ms,
                    result_markdown=r.result_markdown,
                    created_at=r.created_at.isoformat(),
                )
                for r in runs
            ]
        )


@router.get("/workflow-runs/{run_id}", response_model=WorkflowRunSchema, summary="Get workflow run detail")
def get_workflow_run_detail(
    run_id: str,
    current_user: UserORM = Depends(get_current_user),
    container: AppContainer = Depends(get_container),
) -> WorkflowRunSchema:
    """Retrieve details and step execution log for a workflow run."""
    with container.sqlite_session_factory() as session:
        r = session.scalars(select(WorkflowRunORM).where(WorkflowRunORM.id == run_id)).first()
        if not r:
            raise HTTPException(status_code=404, detail="Workflow run not found")

        return WorkflowRunSchema(
            run_id=r.id,
            workflow_id=r.workflow_id,
            status=r.status,
            steps_completed=r.steps_completed,
            total_steps=r.total_steps,
            tool_calls_count=r.tool_calls_count,
            prompt_tokens=r.prompt_tokens,
            completion_tokens=r.completion_tokens,
            total_duration_ms=r.total_duration_ms,
            result_markdown=r.result_markdown,
            created_at=r.created_at.isoformat(),
        )
