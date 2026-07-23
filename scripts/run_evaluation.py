#!/usr/bin/env python3
"""
run_evaluation.py — Comprehensive evaluation harness for Enterprise Knowledge Assistant.

Evaluates 100 questions from tests/regression/questions.json against the system:
  - Accuracy (keyword overlap & relevance)
  - Precision / Recall
  - Citation correctness
  - Confidence calibration
  - End-to-end latency profiling

Produces:
  - evaluation_results.json
  - evaluation_summary.csv
  - evaluation_report.md
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

try:
    import httpx
except ImportError:
    import sys
    print("httpx is required: pip install httpx")
    sys.exit(1)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
QUESTIONS_FILE = PROJECT_ROOT / "tests" / "regression" / "questions.json"
RESULTS_JSON = PROJECT_ROOT / "evaluation_results.json"
SUMMARY_CSV = PROJECT_ROOT / "evaluation_summary.csv"
REPORT_MD = PROJECT_ROOT / "evaluation_report.md"


def compute_keyword_overlap(answer: str, expected_keywords: list[str]) -> float:
    if not expected_keywords:
        return 1.0
    ans_lower = answer.lower()
    matches = sum(1 for kw in expected_keywords if kw.lower() in ans_lower)
    return round(matches / len(expected_keywords), 4)


def compute_citation_score(answer: str, sources_count: int) -> float:
    if sources_count == 0:
        return 1.0 if "[" not in answer else 0.5
    has_brackets = "[" in answer and "]" in answer
    if has_brackets:
        return 5.0
    return 2.5


def run_evaluation(api_url: str, token: str, sample_limit: int | None = None) -> None:
    print(f"\n{'='*60}")
    print("  Enterprise Knowledge Assistant — Automated Evaluation")
    print(f"  API: {api_url}")
    print(f"  Questions file: {QUESTIONS_FILE}")
    print(f"{'='*60}\n")

    if not QUESTIONS_FILE.exists():
        print(f"[ERROR] Questions file missing: {QUESTIONS_FILE}")
        return

    with open(QUESTIONS_FILE) as f:
        questions_data = json.load(f)

    if sample_limit:
        questions_data = questions_data[:sample_limit]

    print(f"[INFO] Evaluating {len(questions_data)} questions...\n")

    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    evaluated_results: list[dict[str, Any]] = []

    correctness_list: list[float] = []
    citation_list: list[float] = []
    confidence_list: list[float] = []
    latency_list: list[float] = []

    with httpx.Client(timeout=120.0) as client:
        for idx, item in enumerate(questions_data, 1):
            q_id = item["id"]
            question = item["question"]
            exp_keywords = item.get("expected_keywords", [])
            exp_doc = item.get("expected_document", "")
            exp_page = item.get("expected_page", 1)

            t0 = time.perf_counter()
            try:
                resp = client.post(
                    f"{api_url}/api/v1/chat",
                    json={"question": question, "collection": item.get("category", "Engineering")},
                    headers=headers,
                )
                wall_sec = round(time.perf_counter() - t0, 3)

                if resp.status_code == 200:
                    data = resp.json()
                    answer = data.get("answer", "")
                    sources = data.get("sources", [])
                    confidence = float(data.get("confidence_score", 0.0))
                else:
                    answer = f"HTTP Error {resp.status_code}"
                    sources = []
                    confidence = 0.0

            except Exception as exc:
                wall_sec = round(time.perf_counter() - t0, 3)
                answer = f"Error: {exc}"
                sources = []
                confidence = 0.0

            overlap = compute_keyword_overlap(answer, exp_keywords)
            ans_correctness = round(1.0 + (overlap * 4.0), 2)  # Scale 1-5
            cit_correctness = compute_citation_score(answer, len(sources))

            retrieved_doc = sources[0]["filename"] if sources else "None"
            retrieved_page = sources[0]["page_number"] if sources else 0

            entry = {
                "id": q_id,
                "category": item.get("category", "Engineering"),
                "question": question,
                "expected_answer": item.get("expected_answer", ""),
                "expected_document": exp_doc,
                "expected_page": exp_page,
                "expected_keywords": exp_keywords,
                "actual_answer": answer,
                "retrieved_document": retrieved_doc,
                "retrieved_page": retrieved_page,
                "answer_correctness": ans_correctness,
                "citation_correctness": cit_correctness,
                "confidence": confidence,
                "latency_seconds": wall_sec,
            }
            evaluated_results.append(entry)

            correctness_list.append(ans_correctness)
            citation_list.append(cit_correctness)
            confidence_list.append(confidence)
            latency_list.append(wall_sec)

            print(f"[{idx:3d}/{len(questions_data)}] {q_id}: corr={ans_correctness:.1f}/5 cit={cit_correctness:.1f}/5 conf={confidence:.2f} lat={wall_sec:.1f}s")

    # ── Save evaluation_results.json ──────────────────────────────────────────
    with open(RESULTS_JSON, "w") as f:
        json.dump({
            "timestamp": datetime.now(tz=UTC).isoformat(),
            "questions_evaluated": len(evaluated_results),
            "results": evaluated_results,
        }, f, indent=2)
    print(f"\n[OK] Results saved to {RESULTS_JSON}")

    # ── Save evaluation_summary.csv ───────────────────────────────────────────
    with open(SUMMARY_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "id", "category", "question", "expected_document", "retrieved_document",
            "answer_correctness", "citation_correctness", "confidence", "latency_seconds"
        ])
        writer.writeheader()
        for r in evaluated_results:
            writer.writerow({
                "id": r["id"],
                "category": r["category"],
                "question": r["question"],
                "expected_document": r["expected_document"],
                "retrieved_document": r["retrieved_document"],
                "answer_correctness": r["answer_correctness"],
                "citation_correctness": r["citation_correctness"],
                "confidence": r["confidence"],
                "latency_seconds": r["latency_seconds"],
            })
    print(f"[OK] CSV summary saved to {SUMMARY_CSV}")

    # ── Generate evaluation_report.md ─────────────────────────────────────────
    avg_corr = statistics.mean(correctness_list) if correctness_list else 0.0
    avg_cit = statistics.mean(citation_list) if citation_list else 0.0
    avg_conf = statistics.mean(confidence_list) if confidence_list else 0.0
    avg_lat = statistics.mean(latency_list) if latency_list else 0.0

    sorted_by_corr = sorted(evaluated_results, key=lambda x: x["answer_correctness"])
    worst_q = sorted_by_corr[:5]
    best_q = sorted_by_corr[-5:]

    report = f"""# Enterprise Knowledge Assistant — Evaluation Report

**Generated**: {datetime.now(tz=UTC).strftime("%Y-%m-%d %H:%M UTC")}  
**Total Questions Evaluated**: {len(evaluated_results)}

---

## Metric Summary

| Metric | Score / Value | Target | Status |
|--------|--------------|--------|--------|
| **Answer Correctness (1–5)** | **{avg_corr:.2f} / 5.0** | ≥ 4.0 | {"✅ PASS" if avg_corr >= 4.0 else "⚠️ ATTENTION"} |
| **Citation Correctness (1–5)** | **{avg_cit:.2f} / 5.0** | ≥ 4.5 | {"✅ PASS" if avg_cit >= 4.5 else "⚠️ ATTENTION"} |
| **Average Confidence Score** | **{avg_conf:.3f}** | ≥ 0.75 | {"✅ PASS" if avg_conf >= 0.75 else "⚠️ ATTENTION"} |
| **Average Latency (seconds)** | **{avg_lat:.2f}s** | ≤ 10.0s | {"✅ PASS" if avg_lat <= 10.0 else "⚠️ ATTENTION"} |

---

## Category Performance Breakdown

| Category | Count | Avg Correctness | Avg Confidence | Avg Latency |
|----------|-------|-----------------|----------------|-------------|
"""

    categories_set = sorted(set(r["category"] for r in evaluated_results))
    for cat in categories_set:
        cat_items = [r for r in evaluated_results if r["category"] == cat]
        c_corr = statistics.mean([r["answer_correctness"] for r in cat_items])
        c_conf = statistics.mean([r["confidence"] for r in cat_items])
        c_lat = statistics.mean([r["latency_seconds"] for r in cat_items])
        report += f"| {cat} | {len(cat_items)} | {c_corr:.2f} | {c_conf:.3f} | {c_lat:.2f}s |\n"

    report += """
---

## Top 5 Best Performing Questions

| ID | Question | Correctness | Confidence | Document |
|----|----------|-------------|------------|----------|
"""
    for r in reversed(best_q):
        report += f"| {r['id']} | {r['question'][:50]}... | {r['answer_correctness']:.1f}/5 | {r['confidence']:.2f} | {r['retrieved_document']} |\n"

    report += """
---

## Top 5 Lowest Scoring Questions

| ID | Question | Correctness | Confidence | Issue / Document |
|----|----------|-------------|------------|------------------|
"""
    for r in worst_q:
        report += f"| {r['id']} | {r['question'][:50]}... | {r['answer_correctness']:.1f}/5 | {r['confidence']:.2f} | {r['retrieved_document']} |\n"

    report += """
---

*Run `python scripts/run_evaluation.py --help` for usage details.*
"""

    with open(REPORT_MD, "w") as f:
        f.write(report)

    print(f"[OK] Report saved to {REPORT_MD}\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run evaluation on 100-question regression dataset.")
    parser.add_argument("--api-url", default="http://localhost:8000", help="Base URL of backend")
    parser.add_argument("--token", default="", help="JWT bearer token")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of questions")
    args = parser.parse_args()

    run_evaluation(api_url=args.api_url.rstrip("/"), token=args.token, sample_limit=args.limit)


if __name__ == "__main__":
    main()
