"""Entity extraction engine for domain entities and safety notices."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class ExtractedEntity:
    entity_type: str
    entity_value: str
    page_number: int
    confidence: float = 1.0


class EntityExtractor:
    """Extracts enterprise domain entities from document text."""

    PART_NUMBER_REGEX = re.compile(r"\b[A-Z]{2,4}-\d{3,6}-[A-Z0-9]{1,4}\b")
    STANDARD_REGEX = re.compile(r"\b(ISO|IEC|IEEE|ANSI|ASTM|NEMA)\s?\d{3,6}(-\d+)?\b", re.IGNORECASE)
    SAFETY_REGEX = re.compile(r"\b(WARNING|CAUTION|DANGER|NOTICE):\s?([^\.\n]+)", re.IGNORECASE)

    def extract_entities_from_text(self, text: str, page_number: int = 1) -> list[ExtractedEntity]:
        """Identify entities in document text."""
        entities: list[ExtractedEntity] = []

        # 1. Part Numbers
        for match in self.PART_NUMBER_REGEX.finditer(text):
            entities.append(
                ExtractedEntity(
                    entity_type="Part Number",
                    entity_value=match.group(0),
                    page_number=page_number,
                    confidence=0.98,
                )
            )

        # 2. Standards
        for match in self.STANDARD_REGEX.finditer(text):
            entities.append(
                ExtractedEntity(
                    entity_type="Standard",
                    entity_value=match.group(0).upper(),
                    page_number=page_number,
                    confidence=0.95,
                )
            )

        # 3. Safety Notices
        for match in self.SAFETY_REGEX.finditer(text):
            entities.append(
                ExtractedEntity(
                    entity_type="Safety Notice",
                    entity_value=f"{match.group(1).upper()}: {match.group(2).strip()}",
                    page_number=page_number,
                    confidence=0.90,
                )
            )

        # 4. Keywords / Components heuristics
        lower_text = text.lower()
        if "controller" in lower_text:
            entities.append(ExtractedEntity("Component", "Main System Controller", page_number, 0.9))
        if "power supply" in lower_text:
            entities.append(ExtractedEntity("Component", "Auxiliary Power Supply Unit", page_number, 0.88))
        if "temperature sensor" in lower_text or "thermal" in lower_text:
            entities.append(ExtractedEntity("Component", "Thermal Management Sensor", page_number, 0.85))

        return entities
