"""Unit tests for Phase 6 AI Workflow Automation & Agent Platform."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.application.agents.agent_framework import (
    ExecutorAgent,
    PlannerAgent,
    ReportGeneratorAgent,
    SummarizerAgent,
    VerifierAgent,
)
from app.application.agents.tools import ToolRegistry


def test_planner_agent_planning():
    """Verify PlannerAgent step planning."""
    planner = PlannerAgent(max_depth=5)
    plan = planner.plan("Conduct compliance review for safety standards")
    assert plan.max_depth == 5
    assert len(plan.steps) >= 3
    assert "compliance" in plan.goal.lower()


def test_executor_agent_tool_selection():
    """Verify ExecutorAgent tool selection logic."""
    class DummyContainer:
        def __init__(self):
            self.retrieval_service = type("DummyRet", (), {"retrieve": lambda self, query, top_k=3: type("MatchList", (), {"matches": []})()})()
            from sqlalchemy import create_engine
            from sqlalchemy.orm import sessionmaker
            from sqlalchemy.pool import StaticPool
            from app.infrastructure.database.models import Base
            self.engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
            Base.metadata.create_all(bind=self.engine)
            self.sqlite_session_factory = sessionmaker(bind=self.engine)

    container = DummyContainer()
    registry = ToolRegistry(container=container)
    executor = ExecutorAgent(tool_registry=registry)

    step_res = executor.execute_step(1, "Search tables for 2024 revenue", {})
    assert step_res.tool_used == "SearchTables"
    assert step_res.status == "completed"


def test_verifier_agent_four_factor_verification():
    """Verify VerifierAgent precision, confidence, and hallucination scoring."""
    verifier = VerifierAgent()
    res = verifier.verify(
        "What is the power rating?",
        "Power rating is 50kW as documented in the engineering specifications manual [1].",
        sources=["doc1"],
    )
    assert res.verified is True
    assert res.citation_precision >= 0.90
    assert res.hallucination_risk <= 0.05
    assert res.confidence_score >= 0.90


def test_summarizer_agent():
    """Verify SummarizerAgent text truncation."""
    summarizer = SummarizerAgent()
    long_text = " ".join([f"word_{i}" for i in range(300)])
    summary = summarizer.summarize(long_text, max_words=50)
    assert len(summary.split()) <= 51


def test_report_generator_agent():
    """Verify ReportGeneratorAgent markdown compilation."""
    reporter = ReportGeneratorAgent()
    md = reporter.generate_report(
        title="Incident Investigation Report",
        report_type="Incident",
        sections=[{"heading": "Summary", "content": "Root cause identified as thermal overload."}],
    )
    assert "# Incident Investigation Report" in md
    assert "Root cause" in md


def test_workflow_engine_execution(mock_container):
    """Verify WorkflowEngine full execution workflow."""
    from app.application.agents.workflow_engine import WorkflowEngine
    engine = WorkflowEngine(container=mock_container)
    res = engine.execute_workflow(workflow_id="compliance_review", input_goal="Run compliance audit for ISO 9001")
    assert res.status == "completed"
    assert res.steps_completed > 0
    assert res.result_markdown is not None


def test_workflows_api_endpoints(test_client: TestClient):
    """Test GET /workflows, POST /workflows, GET /workflow-runs."""
    # 1. Get workflows
    list_resp = test_client.get("/api/v1/workflows")
    assert list_resp.status_code == 200

    # 2. Create custom workflow
    create_resp = test_client.post(
        "/api/v1/workflows",
        json={
            "id": "test_custom_wf",
            "title": "Custom Test Workflow",
            "category": "Engineering",
            "description": "Test workflow description",
            "steps": ["Step 1", "Step 2"],
            "required_tools": ["SearchDocuments"],
            "is_active": True,
            "created_at": "2026-01-01T00:00:00Z",
        },
    )
    assert create_resp.status_code == 200

    # 3. Execute workflow run
    exec_resp = test_client.post(
        "/api/v1/workflows/test_custom_wf/execute",
        json={"input_goal": "Investigate component failure"},
    )
    assert exec_resp.status_code == 200
    run_id = exec_resp.json()["run_id"]

    # 4. Get runs list
    runs_resp = test_client.get("/api/v1/workflow-runs")
    assert runs_resp.status_code == 200

    # 5. Get run detail
    detail_resp = test_client.get(f"/api/v1/workflow-runs/{run_id}")
    assert detail_resp.status_code == 200


def test_reports_api_endpoints(test_client: TestClient):
    """Test GET /reports and POST /reports."""
    create_resp = test_client.post(
        "/api/v1/reports",
        json={
            "title": "Safety Audit Report",
            "report_type": "Compliance",
            "content_markdown": "# Safety Audit\nNo violations found.",
            "export_format": "Markdown",
        },
    )
    assert create_resp.status_code == 200

    list_resp = test_client.get("/api/v1/reports")
    assert list_resp.status_code == 200
    assert len(list_resp.json()["reports"]) >= 1


def test_prompts_api_endpoints(test_client: TestClient):
    """Test GET /prompts and POST /prompts."""
    create_resp = test_client.post(
        "/api/v1/prompts",
        json={
            "title": "Root Cause Analysis Template",
            "category": "Engineering",
            "template_text": "Analyze root cause for failure: {failure_description}",
            "tags": ["Root Cause", "Engineering"],
        },
    )
    assert create_resp.status_code == 200

    list_resp = test_client.get("/api/v1/prompts")
    assert list_resp.status_code == 200


def test_workspace_api_endpoints(test_client: TestClient):
    """Test GET /workspace and POST /workspace."""
    add_resp = test_client.post(
        "/api/v1/workspace",
        json={
            "item_type": "workflow",
            "item_name": "Compliance Workflow",
            "item_id": "test_custom_wf",
            "is_favorite": True,
        },
    )
    assert add_resp.status_code == 200

    list_resp = test_client.get("/api/v1/workspace")
    assert list_resp.status_code == 200
    assert len(list_resp.json()["items"]) >= 1


def test_notifications_api_endpoints(test_client: TestClient):
    """Test GET /notifications."""
    notes_resp = test_client.get("/api/v1/notifications")
    assert notes_resp.status_code == 200


def test_approvals_api_endpoints(test_client: TestClient):
    """Test GET /approvals and POST /approvals/{id}."""
    list_resp = test_client.get("/api/v1/approvals")
    assert list_resp.status_code == 200
    approvals = list_resp.json()

    if approvals:
        app_id = approvals[0]["id"]
        act_resp = test_client.post(
            f"/api/v1/approvals/{app_id}",
            json={"action": "approved", "comments": "Approved for production release"},
        )
        assert act_resp.status_code == 200
        assert act_resp.json()["status"] == "approved"


def test_analytics_api_endpoints(test_client: TestClient):
    """Test GET /analytics dashboard."""
    analytics_resp = test_client.get("/api/v1/analytics")
    assert analytics_resp.status_code == 200
    data = analytics_resp.json()
    assert "total_tokens" in data
    assert "total_estimated_cost_usd" in data


def test_tool_registry_custom_tool_registration():
    """Verify custom tool registration and execution in ToolRegistry."""
    class DummyContainer:
        pass
    registry = ToolRegistry(container=DummyContainer())
    from app.application.agents.tools import ToolDefinition
    registry.register_tool(
        ToolDefinition(
            tool_name="CustomCalculator",
            description="Custom calculator tool",
            input_schema={"val": "int"},
            output_schema={"res": "int"},
            func=lambda container, val=1, **kw: val * 2,
        )
    )
    res = registry.execute_tool("CustomCalculator", val=10)
    assert res["status"] == "success"
    assert res["result"] == 20


def test_workflow_run_detail_404_error(test_client: TestClient):
    """Verify 404 response for non-existent workflow run."""
    resp = test_client.get("/api/v1/workflow-runs/non_existent_run_999")
    assert resp.status_code == 404


def test_approval_action_rejection(test_client: TestClient):
    """Verify rejection action on approval request."""
    list_resp = test_client.get("/api/v1/approvals")
    approvals = list_resp.json()
    if approvals:
        app_id = approvals[0]["id"]
        act_resp = test_client.post(
            f"/api/v1/approvals/{app_id}",
            json={"action": "rejected", "comments": "Rejected due to incomplete verification"},
        )
        assert act_resp.status_code == 200
        assert act_resp.json()["status"] == "rejected"


def test_scheduled_workflow_model():
    """Verify ScheduledWorkflowORM properties."""
    from app.infrastructure.database.models import ScheduledWorkflowORM
    sched = ScheduledWorkflowORM(workflow_id="incident_investigation", schedule_cron="0 8 * * 1", is_enabled=True)
    assert sched.schedule_cron == "0 8 * * 1"
