#!/usr/bin/env python3
"""
benchmark_quality.py — Before/After answer quality benchmark for the Enterprise Knowledge Assistant.

Compares answer quality metrics before and after the advanced AI enhancements:
  - Answer correctness (keyword overlap with expected)
  - Confidence score distribution
  - Hallucination risk rate
  - Verification score (faithfulness)
  - Follow-up question generation rate
  - End-to-end latency

Usage:
  # Run against the live API (default: http://localhost:8000)
  python scripts/benchmark_quality.py

  # Custom API URL and sample size
  python scripts/benchmark_quality.py --api-url http://localhost:8000 --sample 20

  # Specify a token for authenticated API
  python scripts/benchmark_quality.py --token YOUR_JWT_TOKEN

Output:
  benchmark_before_after_report.md   — Formatted comparison report
  benchmark_results_after.json       — Full result dataset (after enrichments)
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import time
from datetime import datetime, UTC
from pathlib import Path
from typing import Any

try:
    import httpx
except ImportError:
    import sys
    print("Install httpx: pip install httpx")
    sys.exit(1)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
EVAL_RESULTS_PATH = PROJECT_ROOT / "evaluation_results.json"
OUTPUT_REPORT = PROJECT_ROOT / "benchmark_before_after_report.md"
OUTPUT_JSON = PROJECT_ROOT / "benchmark_results_after.json"


# ─────────────────────────────────────────────────────────────────────────────
# Metrics helpers
# ─────────────────────────────────────────────────────────────────────────────

def keyword_overlap(answer: str, expected_keywords: list[str]) -> float:
    """Fraction of expected keywords present in the answer (case-insensitive)."""
    if not expected_keywords:
        return 0.0
    answer_lower = answer.lower()
    matched = sum(1 for kw in expected_keywords if kw.lower() in answer_lower)
    return round(matched / len(expected_keywords), 4)


def correctness_score(answer: str, expected_answer: str, expected_keywords: list[str]) -> float:
    """Composite correctness: keyword overlap + length sanity check."""
    kw_score = keyword_overlap(answer, expected_keywords)
    # Penalize very short answers (< 20 chars) or identical to "not found" response
    if len(answer.strip()) < 20 or "could not find" in answer.lower():
        return 0.0
    return kw_score


def risk_level_to_int(level: str) -> int:
    """Map hallucination risk level to integer for averaging."""
    return {"none": 0, "low": 1, "medium": 2, "high": 3}.get(level, 0)


# ─────────────────────────────────────────────────────────────────────────────
# API client
# ─────────────────────────────────────────────────────────────────────────────

def call_chat_api(
    client: httpx.Client,
    api_url: str,
    question: str,
    collection: str = "Engineering",
    token: str = "",
) -> dict[str, Any]:
    """Call POST /api/v1/chat and return the JSON response."""
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    payload = {
        "question": question,
        "collection": collection,
        "top_k": None,
    }

    t0 = time.perf_counter()
    try:
        response = client.post(
            f"{api_url}/api/v1/chat",
            json=payload,
            headers=headers,
            timeout=120.0,
        )
        response.raise_for_status()
        data = response.json()
        data["_wall_latency"] = round(time.perf_counter() - t0, 3)
        return data
    except Exception as exc:
        return {
            "error": str(exc),
            "_wall_latency": round(time.perf_counter() - t0, 3),
            "answer": "",
            "confidence_score": 0.0,
        }


# ─────────────────────────────────────────────────────────────────────────────
# Main benchmark loop
# ─────────────────────────────────────────────────────────────────────────────

def run_benchmark(
    api_url: str,
    token: str,
    sample_size: int,
    verbose: bool,
) -> None:
    print(f"\n{'='*60}")
    print("  Enterprise Knowledge Assistant — Quality Benchmark")
    print(f"  API: {api_url}")
    print(f"  Sample: {sample_size} questions")
    print(f"{'='*60}\n")

    # Load evaluation dataset
    if not EVAL_RESULTS_PATH.exists():
        print(f"[ERROR] Evaluation dataset not found: {EVAL_RESULTS_PATH}")
        print("  Run evaluation/run_evaluation.py first to generate evaluation_results.json")
        return

    with open(EVAL_RESULTS_PATH) as f:
        eval_data = json.load(f)

    questions_data = eval_data if isinstance(eval_data, list) else eval_data.get("results", [])

    # Sample questions
    import random
    random.seed(42)
    sample = random.sample(questions_data, min(sample_size, len(questions_data)))
    print(f"[INFO] Loaded {len(questions_data)} eval entries, sampling {len(sample)}\n")

    results_after: list[dict[str, Any]] = []

    # Metrics accumulators
    correctness_scores: list[float] = []
    confidence_scores: list[float] = []
    verification_scores: list[float] = []
    hallucination_risk_ints: list[int] = []
    latencies: list[float] = []
    has_followup_count = 0
    multi_doc_count = 0
    error_count = 0

    # "Before" metrics from evaluation dataset (baseline)
    before_correctness: list[float] = []
    before_confidence: list[float] = []
    before_latency: list[float] = []

    with httpx.Client(timeout=120.0) as client:
        for i, entry in enumerate(sample, 1):
            question = entry.get("question", "")
            expected_keywords = entry.get("expected_keywords", [])
            expected_answer = entry.get("expected_answer", "")
            collection = entry.get("expected_document_collection", "Engineering")

            # Baseline from evaluation dataset
            before_correctness.append(float(entry.get("answer_correctness", 0)) / 5.0)  # scale 1-5 → 0-1
            before_confidence.append(float(entry.get("confidence_score", 0)))
            before_latency.append(float(entry.get("latency_seconds", 0)))

            if verbose:
                print(f"[{i:3d}/{len(sample)}] {question[:70]}...")

            api_result = call_chat_api(
                client=client,
                api_url=api_url,
                question=question,
                collection=collection,
                token=token,
            )

            if "error" in api_result:
                error_count += 1
                if verbose:
                    print(f"         ❌ Error: {api_result['error']}")
                continue

            answer = api_result.get("answer", "")
            conf = float(api_result.get("confidence_score", 0.0))
            latency = float(api_result.get("_wall_latency", 0.0))

            corr = correctness_score(answer, expected_answer, expected_keywords)
            correctness_scores.append(corr)
            confidence_scores.append(conf)
            latencies.append(latency)

            # Verification
            verif = api_result.get("verification") or {}
            if verif:
                verification_scores.append(float(verif.get("score", 0.5)))

            # Hallucination
            halluc = api_result.get("hallucination_report") or {}
            if halluc:
                hallucination_risk_ints.append(
                    risk_level_to_int(halluc.get("risk_level", "none"))
                )

            # Follow-up
            followups = api_result.get("followup_questions", [])
            if followups:
                has_followup_count += 1

            # Multi-doc
            if api_result.get("is_multi_doc_synthesis"):
                multi_doc_count += 1

            result_entry = {
                "question": question,
                "expected_keywords": expected_keywords,
                "answer": answer,
                "correctness_score": corr,
                "confidence_score": conf,
                "verification_score": verif.get("score") if verif else None,
                "hallucination_risk": halluc.get("risk_level") if halluc else None,
                "followup_questions": followups,
                "is_multi_doc_synthesis": api_result.get("is_multi_doc_synthesis", False),
                "rewritten_question": api_result.get("rewritten_question"),
                "adaptive_top_k": api_result.get("adaptive_top_k"),
                "wall_latency_seconds": latency,
                "confidence_explanation": api_result.get("confidence_explanation"),
            }
            results_after.append(result_entry)

            if verbose:
                h_level = halluc.get("risk_level", "n/a") if halluc else "n/a"
                v_score = f"{verif.get('score', 0):.2f}" if verif else "n/a"
                print(
                    f"         ✅ corr={corr:.2f} conf={conf:.2f} "
                    f"verif={v_score} halluc={h_level} lat={latency:.1f}s"
                )

    # ── Save JSON results ──────────────────────────────────────────────────────
    output = {
        "benchmark_timestamp": datetime.now(tz=UTC).isoformat(),
        "api_url": api_url,
        "sample_size": len(sample),
        "results": results_after,
    }
    with open(OUTPUT_JSON, "w") as f:
        json.dump(output, f, indent=2)
    print(f"\n[OK] Detailed results saved → {OUTPUT_JSON}")

    # ── Compute aggregate stats ────────────────────────────────────────────────
    def safe_mean(lst: list[float]) -> float:
        return statistics.mean(lst) if lst else 0.0

    def safe_stdev(lst: list[float]) -> float:
        return statistics.stdev(lst) if len(lst) > 1 else 0.0

    after_stats = {
        "correctness":    safe_mean(correctness_scores),
        "confidence":     safe_mean(confidence_scores),
        "verification":   safe_mean(verification_scores) if verification_scores else None,
        "hallucination":  safe_mean([float(x) for x in hallucination_risk_ints]) if hallucination_risk_ints else None,
        "latency":        safe_mean(latencies),
        "latency_p95":    sorted(latencies)[int(0.95 * len(latencies))] if latencies else 0.0,
    }

    before_stats = {
        "correctness": safe_mean(before_correctness),
        "confidence":  safe_mean(before_confidence),
        "latency":     safe_mean(before_latency),
    }

    def delta(after: float | None, before: float) -> str:
        if after is None:
            return "N/A"
        diff = after - before
        sign = "+" if diff >= 0 else ""
        return f"{sign}{diff:.3f}"

    # ── Generate markdown report ───────────────────────────────────────────────
    n_after = len(correctness_scores)
    report = f"""# EKA Quality Benchmark — Before vs After Advanced AI Enhancements

**Generated**: {datetime.now(tz=UTC).strftime("%Y-%m-%d %H:%M UTC")}  
**API**: `{api_url}`  
**Sample size**: {len(sample)} questions ({n_after} successful, {error_count} errors)

---

## Summary Comparison

| Metric | Before Enhancements | After Enhancements | Δ Change |
|--------|--------------------|--------------------|----------|
| Answer Correctness (keyword overlap) | {before_stats["correctness"]:.3f} | {after_stats["correctness"]:.3f} | {delta(after_stats["correctness"], before_stats["correctness"])} |
| Confidence Score | {before_stats["confidence"]:.3f} | {after_stats["confidence"]:.3f} | {delta(after_stats["confidence"], before_stats["confidence"])} |
| Avg Latency (s) | {before_stats["latency"]:.2f}s | {after_stats["latency"]:.2f}s | {delta(after_stats["latency"], before_stats["latency"])}s |

---

## New Metrics (Advanced Enrichments)

| Metric | Value |
|--------|-------|
| Verification Score (faithfulness, 0–1) | {after_stats["verification"]:.3f if after_stats["verification"] is not None else "disabled"} |
| Avg Hallucination Risk (0=none, 3=high) | {after_stats["hallucination"]:.2f if after_stats["hallucination"] is not None else "disabled"} |
| P95 Latency | {after_stats["latency_p95"]:.2f}s |
| Follow-up Questions Generated | {has_followup_count}/{n_after} ({100*has_followup_count/max(1,n_after):.0f}%) |
| Multi-Document Synthesis Triggered | {multi_doc_count}/{n_after} ({100*multi_doc_count/max(1,n_after):.0f}%) |

---

## Confidence Score Distribution (After)

```
{"".join(
    f"  {label}: {'█' * round(pct*20)} {round(pct*100):.0f}%\n"
    for label, (lo, hi) in [
        ("Very High (≥0.85)", (0.85, 1.01)),
        ("High (0.70–0.84)",  (0.70, 0.85)),
        ("Medium (0.55–0.69)",(0.55, 0.70)),
        ("Low (0.35–0.54)",   (0.35, 0.55)),
        ("Very Low (<0.35)",  (0.0,  0.35)),
    ]
    for pct in [sum(1 for s in confidence_scores if lo <= s < hi) / max(1, len(confidence_scores))]
)}```

---

## Key Observations

- Query rewriting: {'Enabled' if any(r.get("rewritten_question") for r in results_after) else 'Disabled or no rewrites triggered'}
- Adaptive top-k range: {min((r.get("adaptive_top_k") or 3) for r in results_after if results_after)} – {max((r.get("adaptive_top_k") or 3) for r in results_after if results_after)} chunks
- Errors during benchmark: {error_count}

---

*Run `python scripts/benchmark_quality.py --help` for options.*
"""

    with open(OUTPUT_REPORT, "w") as f:
        f.write(report)

    print(f"[OK] Report saved → {OUTPUT_REPORT}\n")
    print("=" * 60)
    print(f"  Correctness:   {before_stats['correctness']:.3f} → {after_stats['correctness']:.3f}  "
          f"({delta(after_stats['correctness'], before_stats['correctness'])})")
    print(f"  Confidence:    {before_stats['confidence']:.3f} → {after_stats['confidence']:.3f}  "
          f"({delta(after_stats['confidence'], before_stats['confidence'])})")
    print(f"  Latency:       {before_stats['latency']:.2f}s → {after_stats['latency']:.2f}s  "
          f"({delta(after_stats['latency'], before_stats['latency'])}s)")
    if after_stats["verification"] is not None:
        print(f"  Verification:  {after_stats['verification']:.3f}")
    print("=" * 60)


# ─────────────────────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Benchmark EKA answer quality before/after advanced AI enhancements."
    )
    parser.add_argument(
        "--api-url",
        default="http://localhost:8000",
        help="Base URL of the running EKA backend (default: http://localhost:8000)",
    )
    parser.add_argument(
        "--sample",
        type=int,
        default=25,
        help="Number of questions to sample from evaluation_results.json (default: 25)",
    )
    parser.add_argument(
        "--token",
        default="",
        help="JWT bearer token for authenticated API calls",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Print per-question results",
    )

    args = parser.parse_args()
    run_benchmark(
        api_url=args.api_url.rstrip("/"),
        token=args.token,
        sample_size=args.sample,
        verbose=args.verbose,
    )


if __name__ == "__main__":
    main()
