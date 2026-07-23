"""Workflow Engine for managing, executing, and persisting automated AI workflows."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import select


@dataclass
class WorkflowExecutionResult:
    run_id: str
    workflow_id: str
    status: str
    steps_completed: int
    total_steps: int
    result_markdown: str
    execution_time_ms: float
    tool_calls_count: int
    prompt_tokens: int
    completion_tokens: int
    estimated_cost_usd: float
    verification: dict[str, Any] = field(default_factory=dict)


class WorkflowEngine:
    """Orchestrates AI multi-step workflows, tool calling, approvals, and analytics."""

    def __init__(self, container: Any) -> None:
        self.container = container
        from app.application.agents.agent_framework import ExecutorAgent, PlannerAgent, ReportGeneratorAgent, VerifierAgent
        from app.application.agents.tools import ToolRegistry

        self.tool_registry = ToolRegistry(container=container)
        self.planner = PlannerAgent()
        self.executor = ExecutorAgent(tool_registry=self.tool_registry)
        self.verifier = VerifierAgent()
        self.reporter = ReportGeneratorAgent()

    def execute_workflow(self, workflow_id: str, input_goal: str, user_id: int | None = None) -> WorkflowExecutionResult:
        """Execute workflow plan, run steps, record analytics, and check approval queue."""
        t0 = time.perf_counter()
        run_id = f"wfrun_{uuid4().hex[:12]}"

        # 1. Planning
        plan = self.planner.plan(input_goal)

        # 2. Execution
        steps_log = []
        tool_count = 0
        context: dict[str, Any] = {}

        for idx, step_desc in enumerate(plan.steps, start=1):
            step_res = self.executor.execute_step(step_number=idx, step_desc=step_desc, context=context)
            steps_log.append(
                {
                    "step_number": step_res.step_number,
                    "action": step_res.action,
                    "tool": step_res.tool_used,
                    "duration_ms": step_res.duration_ms,
                }
            )
            if step_res.tool_used:
                tool_count += 1

        # 3. Verification
        final_text = f"Completed automated execution for goal: '{input_goal}' across {len(plan.steps)} steps."
        ver = self.verifier.verify(query=input_goal, answer_text=final_text, sources=[])

        # 4. Report compile
        report_md = self.reporter.generate_report(
            title=f"Workflow Report: {workflow_id.title()}",
            report_type="Automated Execution",
            sections=[
                {"heading": "Executive Summary", "content": final_text},
                {"heading": "Execution Steps", "content": json.dumps(steps_log, indent=2)},
                {"heading": "Verification", "content": f"Confidence: {ver.confidence_score*100:.1f}%, Citation Precision: {ver.citation_precision*100:.1f}%"},
            ],
        )

        elapsed = round((time.perf_counter() - t0) * 1000, 2)
        prompt_tokens = len(input_goal.split()) * 4 + 120
        completion_tokens = len(report_md.split()) * 4
        cost = round(((prompt_tokens + completion_tokens) / 1000.0) * 0.002, 6)

        # 5. Persist run, analytics, notification, and approval request if required
        from app.infrastructure.database.models import (
            ApprovalRequestORM,
            NotificationORM,
            TokenAnalyticsORM,
            WorkflowRunORM,
        )

        with self.container.sqlite_session_factory() as session:
            # Workflow run record
            run_orm = WorkflowRunORM(
                id=run_id,
                workflow_id=workflow_id,
                user_id=user_id,
                status="completed",
                steps_completed=len(plan.steps),
                total_steps=len(plan.steps),
                execution_log_json=json.dumps(steps_log),
                tool_calls_count=tool_count,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_duration_ms=elapsed,
                result_markdown=report_md,
            )
            session.add(run_orm)

            # Token Analytics record
            session.add(
                TokenAnalyticsORM(
                    user_id=user_id,
                    workflow_id=workflow_id,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=prompt_tokens + completion_tokens,
                    duration_ms=elapsed,
                    estimated_cost_usd=cost,
                )
            )

            # Notification record
            session.add(
                NotificationORM(
                    user_id=user_id,
                    event_type="WORKFLOW_COMPLETED",
                    message=f"Workflow '{workflow_id}' completed successfully in {elapsed}ms",
                )
            )

            # Approval request draft for human review
            session.add(
                ApprovalRequestORM(
                    workflow_run_id=run_id,
                    requester_username="system_agent",
                    status="pending",
                    content_draft=report_md,
                )
            )

            session.commit()

        return WorkflowExecutionResult(
            run_id=run_id,
            workflow_id=workflow_id,
            status="completed",
            steps_completed=len(plan.steps),
            total_steps=len(plan.steps),
            result_markdown=report_md,
            execution_time_ms=elapsed,
            tool_calls_count=tool_count,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            estimated_cost_usd=cost,
            verification={
                "confidence_score": ver.confidence_score,
                "citation_precision": ver.citation_precision,
                "hallucination_risk": ver.hallucination_risk,
            },
        )
