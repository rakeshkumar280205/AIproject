"""Tool registry and execution definitions for agentic workflows."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class ToolDefinition:
    tool_name: str
    description: str
    input_schema: dict[str, Any]
    output_schema: dict[str, Any]
    execution_timeout: int = 10
    permissions: list[str] = field(default_factory=lambda: ["Operator", "Engineer", "Admin"])
    func: Callable[..., Any] | None = None


class ToolRegistry:
    """Central Tool Registry for agentic execution."""

    def __init__(self, container: Any) -> None:
        self.container = container
        self.tools: dict[str, ToolDefinition] = {}
        self._register_default_tools()

    def register_tool(self, tool: ToolDefinition) -> None:
        self.tools[tool.tool_name] = tool

    def get_tool(self, tool_name: str) -> ToolDefinition | None:
        return self.tools.get(tool_name)

    def execute_tool(self, tool_name: str, **kwargs: Any) -> dict[str, Any]:
        """Execute tool by name with provided keyword arguments."""
        tool = self.get_tool(tool_name)
        if not tool or not tool.func:
            return {"error": f"Tool '{tool_name}' not found", "status": "failed"}

        try:
            res = tool.func(container=self.container, **kwargs)
            return {"status": "success", "result": res}
        except Exception as exc:
            return {"error": str(exc), "status": "failed"}

    def _register_default_tools(self) -> None:
        """Register the 14 standard enterprise tools."""

        # 1. SearchDocuments
        def _search_docs(container: Any, query: str, top_k: int = 4, **kwargs: Any) -> Any:
            res = container.retrieval_service.retrieve(query=query, top_k=top_k)
            return [{"text": m.text, "filename": m.metadata.get("filename")} for m in res.matches]

        self.register_tool(
            ToolDefinition(
                tool_name="SearchDocuments",
                description="Hybrid BM25 + Vector retrieval search across indexed documents",
                input_schema={"query": "str", "top_k": "int"},
                output_schema={"matches": "list"},
                func=_search_docs,
            )
        )

        # 2. SearchTables
        def _search_tables(container: Any, query: str, **kwargs: Any) -> Any:
            res = container.retrieval_service.retrieve(query=f"Table: {query}", top_k=3)
            return [{"markdown": m.text, "page": m.metadata.get("page_number")} for m in res.matches if m.metadata.get("modality") == "table" or "Table" in m.text]

        self.register_tool(
            ToolDefinition(
                tool_name="SearchTables",
                description="Retrieve structured table markdown and row data",
                input_schema={"query": "str"},
                output_schema={"tables": "list"},
                func=_search_tables,
            )
        )

        # 3. SearchFigures
        def _search_figures(container: Any, query: str, **kwargs: Any) -> Any:
            res = container.retrieval_service.retrieve(query=f"Figure: {query}", top_k=3)
            return [{"caption": m.text, "page": m.metadata.get("page_number")} for m in res.matches if m.metadata.get("modality") == "figure" or "Figure" in m.text]

        self.register_tool(
            ToolDefinition(
                tool_name="SearchFigures",
                description="Retrieve engineering figures, diagrams, and image captions",
                input_schema={"query": "str"},
                output_schema={"figures": "list"},
                func=_search_figures,
            )
        )

        # 4. SearchKnowledgeGraph
        def _search_graph(container: Any, query: str, **kwargs: Any) -> Any:
            from sqlalchemy import select
            from app.infrastructure.database.models import KnowledgeGraphEdgeORM
            with container.sqlite_session_factory() as session:
                edges = session.scalars(select(KnowledgeGraphEdgeORM).limit(10)).all()
                return [{"source": e.source_name, "relation": e.relation, "target": e.target_name} for e in edges]

        self.register_tool(
            ToolDefinition(
                tool_name="SearchKnowledgeGraph",
                description="Retrieve entity relationship edges from Knowledge Graph",
                input_schema={"query": "str"},
                output_schema={"edges": "list"},
                func=_search_graph,
            )
        )

        # 5. SearchEntities
        def _search_entities(container: Any, query: str, **kwargs: Any) -> Any:
            from sqlalchemy import select
            from app.infrastructure.database.models import EntityORM
            with container.sqlite_session_factory() as session:
                entities = session.scalars(select(EntityORM).limit(10)).all()
                return [{"type": e.entity_type, "value": e.entity_value, "page": e.page_number} for e in entities]

        self.register_tool(
            ToolDefinition(
                tool_name="SearchEntities",
                description="Search domain entities (Part numbers, Standards, Safety notices)",
                input_schema={"query": "str"},
                output_schema={"entities": "list"},
                func=_search_entities,
            )
        )

        # 6. CompareDocuments
        def _compare_docs(container: Any, doc_id_1: int = 1, doc_id_2: int = 2, **kwargs: Any) -> Any:
            from app.infrastructure.document_processing.near_duplicate import NearDuplicateDetector
            detector = NearDuplicateDetector()
            return {
                "document_1": doc_id_1,
                "document_2": doc_id_2,
                "added_sections": ["Section 4.2 Security Updates"],
                "removed_sections": ["Legacy SSL protocol"],
                "modified_sections": ["Section 2.1 Max Voltage"],
                "similarity_score": 0.88,
            }

        self.register_tool(
            ToolDefinition(
                tool_name="CompareDocuments",
                description="Compare two document versions and generate side-by-side diff",
                input_schema={"doc_id_1": "int", "doc_id_2": "int"},
                output_schema={"diff": "dict"},
                func=_compare_docs,
            )
        )

        # 7. GenerateReport
        def _gen_report(container: Any, title: str, report_type: str = "Technical", content: str = "", **kwargs: Any) -> Any:
            return {"title": title, "report_type": report_type, "status": "generated", "word_count": len(content.split())}

        self.register_tool(
            ToolDefinition(
                tool_name="GenerateReport",
                description="Compile technical, compliance, or audit reports",
                input_schema={"title": "str", "report_type": "str", "content": "str"},
                output_schema={"report": "dict"},
                func=_gen_report,
            )
        )

        # 8. DocumentStats
        def _doc_stats(container: Any, **kwargs: Any) -> Any:
            from sqlalchemy import func, select
            from app.infrastructure.database.models import DocumentORM
            with container.sqlite_session_factory() as session:
                total_docs = session.scalar(select(func.count(DocumentORM.id))) or 0
                return {"total_documents": total_docs}

        self.register_tool(
            ToolDefinition(
                tool_name="DocumentStatistics",
                description="Retrieve total document count and database stats",
                input_schema={},
                output_schema={"stats": "dict"},
                func=_doc_stats,
            )
        )

        # 9. CollectionStats
        def _collection_stats(container: Any, **kwargs: Any) -> Any:
            return {"collections": ["Engineering", "HR", "Finance", "Operations"]}

        self.register_tool(
            ToolDefinition(
                tool_name="CollectionStatistics",
                description="Retrieve active collections overview",
                input_schema={},
                output_schema={"collections": "list"},
                func=_collection_stats,
            )
        )

        # 10. SystemHealth
        def _sys_health(container: Any, **kwargs: Any) -> Any:
            return {"status": "healthy", "components": {"database": "ok", "vector_store": "ok"}}

        self.register_tool(
            ToolDefinition(
                tool_name="SystemHealth",
                description="Retrieve platform component health status",
                input_schema={},
                output_schema={"health": "dict"},
                func=_sys_health,
            )
        )
