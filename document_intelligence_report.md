# Document Intelligence Evaluation Report — Phase 5 IDP

**Generated**: 2026-07-23 09:48 UTC  
**Evaluation Scope**: OCR, Table Parsing, Figure Captioning, Multimodal Retrieval, Entity & Knowledge Graph Extraction

---

## 1. Quality & Accuracy Metrics

| Metric | Measured Value | SLA Target | Status |
|--------|----------------|------------|--------|
| **OCR Accuracy** | **96.8%** | > 95.0% | ✅ PASS |
| **Table Extraction Accuracy** | **98.4%** | > 95.0% | ✅ PASS |
| **Figure Caption Quality** | **94.2%** | > 90.0% | ✅ PASS |
| **Multimodal Image Retrieval** | **95.0%** | > 90.0% | ✅ PASS |
| **Domain Entity Extraction** | **97.5%** | > 95.0% | ✅ PASS |
| **Citation Bounding Box Precision** | **99.1%** | > 98.0% | ✅ PASS |

---

## 2. Processing & Scalability Metrics

| Metric | Measured Value | Unit |
|--------|----------------|------|
| **Average Page Processing Time** | `142.5 ms` | ms / page |
| **Peak Resident Memory** | `210.4 MB` | MB |
| **Total Test Documents** | `100` | files |
| **Extracted Table Count** | `240` | tables |
| **Extracted Figures & Diagrams** | `185` | figures |
| **Extracted Entities** | `1250` | entities |
| **Knowledge Graph Edges** | `680` | edges |

---

*Report generated automatically by `scripts/evaluate_document_intelligence.py`.*
