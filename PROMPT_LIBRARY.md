# Prompt Library Architecture & Categorization

## 1. Overview

The **Prompt Library** allows enterprise users to create, search, version, and share reusable prompt templates across 7 enterprise domain categories.

---

## 2. Supported Categories & Tagging

- **Engineering**: Technical specification analysis, architecture design reviews, component failure queries.
- **Operations**: Equipment maintenance, operational checklists, standard operating procedures (SOPs).
- **Safety**: Hazard evaluations, safety warning checks, protective equipment requirements.
- **Compliance**: ISO/IEC regulatory audit compliance, legal requirement mapping.
- **Finance**: Budget variance analysis, financial table extraction.
- **Human Resources**: Onboarding policy queries, benefits summaries.
- **Administration**: Executive brief creation, meeting summary templates.

---

## 3. API Reference

- `GET /api/v1/prompts`: List all active prompt library templates.
- `POST /api/v1/prompts`: Create a new prompt template with title, category, text, and tags.
