# Agent Framework & Tool Calling Architecture — Enterprise Knowledge Assistant

## 1. Executive Summary

Phase 6 introduces an extensible **Agent Framework** and **Tool Calling Architecture**. It elevates the application into an Enterprise AI Work Platform capable of multi-step reasoning, dynamic task planning, tool execution, citation verification, and report compilation.

---

## 2. Agent Framework Architecture

```mermaid
graph TD
    USER[👤 User / Trigger] --> PLANNER[🧠 PlannerAgent\n(Goal decomposition & task list)]
    PLANNER --> EXECUTOR[⚡ ExecutorAgent\n(Automatic Tool Selection)]

    subgraph TOOLS["🛠️ Tool Registry (14 Enterprise Tools)"]
        T1["SearchDocuments"]
        T2["SearchTables"]
        T3["SearchFigures"]
        T4["SearchKnowledgeGraph"]
        T5["SearchEntities"]
        T6["CompareDocuments"]
        T7["GenerateReport"]
        T8["DocumentStatistics"]
    end

    EXECUTOR <--> TOOLS
    EXECUTOR --> VERIFIER[🛡️ VerifierAgent\n(4-Factor Verification & Citation Check)]
    VERIFIER --> REPORTER[📄 ReportGeneratorAgent\n(Markdown/PDF/HTML Report Generation)]
    REPORTER --> HITL[👥 Human-in-the-Loop Approval Queue]
```

---

## 3. Core Agent Components

### 3.1 PlannerAgent (`agent_framework.py`)
- Analyzes goals and constructs an ordered task execution plan.
- Configurable maximum planning depth (default: `max_depth = 5`).

### 3.2 ExecutorAgent (`agent_framework.py`)
- Automatically selects and invokes tools based on step intent (Tables, Figures, Knowledge Graph, Entities, Documents).

### 3.3 VerifierAgent (`agent_framework.py`)
- Evaluates **Citation Precision**, **Hallucination Risk**, **Confidence Score**, and **Coverage Score**.

### 3.4 ReportGeneratorAgent (`agent_framework.py`)
- Compiles multi-section technical, compliance, incident, or audit reports with structured Markdown and citations.

---

## 4. API Endpoints

- `GET /api/v1/workflows`
- `POST /api/v1/workflows/{id}/execute`
- `GET /api/v1/workflow-runs`
- `GET /api/v1/reports`
- `GET /api/v1/prompts`
- `GET /api/v1/workspace`
- `GET /api/v1/notifications`
- `GET /api/v1/approvals`
- `GET /api/v1/analytics`
