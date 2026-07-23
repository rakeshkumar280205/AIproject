"""Knowledge Graph relationship extraction and edge modeling."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class GraphEdge:
    source_name: str
    source_type: str
    target_name: str
    target_type: str
    relation: str  # depends_on, requires, references, supersedes
    metadata: dict[str, Any] = field(default_factory=dict)


class KnowledgeGraphBuilder:
    """Builds relationship graphs between domain entities and documents."""

    def build_graph_edges(self, filename: str, entities: list[Any]) -> list[GraphEdge]:
        """Construct knowledge graph relationship edges from document entities."""
        edges: list[GraphEdge] = []
        doc_node = filename

        standards = [e for e in entities if e.entity_type == "Standard"]
        components = [e for e in entities if e.entity_type == "Component"]
        safeties = [e for e in entities if e.entity_type == "Safety Notice"]

        # Document references Standard
        for std in standards:
            edges.append(
                GraphEdge(
                    source_name=doc_node,
                    source_type="Document",
                    target_name=std.entity_value,
                    target_type="Standard",
                    relation="references",
                )
            )

        # Safety Notice references Standard
        for sf in safeties:
            for std in standards:
                edges.append(
                    GraphEdge(
                        source_name=sf.entity_value[:60],
                        source_type="Safety Notice",
                        target_name=std.entity_value,
                        target_type="Standard",
                        relation="references",
                    )
                )

        # Component dependency chain
        if len(components) >= 2:
            edges.append(
                GraphEdge(
                    source_name=components[0].entity_value,
                    source_type="Component",
                    target_name=components[1].entity_value,
                    target_type="Component",
                    relation="depends_on",
                )
            )

        return edges
