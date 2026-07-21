"""RAG Pipeline Performance & Latency Diagnostic Benchmark Script."""

from __future__ import annotations

import sys
import time
from pathlib import Path

# Add backend directory to sys.path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Ensure stdout handles UTF-8 encoding on Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from app.application.container import build_container
from app.infrastructure.config import get_settings


TEST_QUESTIONS = [
    "What are the prerequisite steps for installing SEPM on maxDNA?",
    "How do I configure Symantec Endpoint Protection for maxDNA?",
    "What is the system requirements overview in the user guide?",
]


def run_benchmark() -> None:
    """Run RAG pipeline benchmark and report latency statistics."""
    print("=" * 70)
    print(" 🚀 Enterprise Knowledge Assistant (EKA) - RAG Benchmark Suite")
    print("=" * 70)

    settings = get_settings()
    print(f"Model Engine       : {settings.ollama_llm_model}")
    print(f"Embedding Model    : {settings.ollama_embedding_model}")
    print(f"Temperature        : {settings.ollama_temperature}")
    print(f"Num Predict        : {settings.ollama_num_predict}")
    print(f"Num Ctx            : {settings.ollama_num_ctx}")
    print(f"Repeat Penalty     : {settings.ollama_repeat_penalty}")
    print(f"Top-K Retrieval    : {settings.top_k_retrieval}")
    print("-" * 70)

    container = build_container(settings)

    retrieval_times: list[float] = []
    llm_gen_times: list[float] = []
    total_times: list[float] = []
    token_counts: list[int] = []
    prompt_sizes: list[int] = []
    context_sizes: list[int] = []

    print("\nExecuting Test Queries...\n")

    for idx, question in enumerate(TEST_QUESTIONS, 1):
        print(f"[{idx}/{len(TEST_QUESTIONS)}] Question: \"{question}\"")
        
        # Warm run / First query (uncached)
        response = container.rag_service.answer(question)

        retrieval_times.append(response.retrieval_time_seconds)
        llm_gen_times.append(response.llm_generation_time_seconds)
        total_times.append(response.total_request_time_seconds)
        
        approx_tokens = len(response.answer.split())
        token_counts.append(approx_tokens)

        # Estimate prompt / context sizes
        source_chars = sum(len(s.text) for s in response.sources)
        context_sizes.append(source_chars)
        prompt_sizes.append(len(question) + source_chars + 300)

        t_per_sec = (approx_tokens / response.llm_generation_time_seconds) if response.llm_generation_time_seconds > 0 else 0

        print(f"  └─ Retrieval     : {response.retrieval_time_seconds:.3f} s")
        print(f"  └─ LLM Gen       : {response.llm_generation_time_seconds:.3f} s ({t_per_sec:.1f} tokens/sec)")
        print(f"  └─ Total Latency : {response.total_request_time_seconds:.3f} s")
        print(f"  └─ Confidence    : {response.confidence_score * 100:.1f}%")
        print(f"  └─ Sources       : {len(response.sources)} chunks ({source_chars} chars)")

        # Test cache hit speedup
        t_cache_start = time.perf_counter()
        cached_resp = container.rag_service.answer(question)
        t_cache_elapsed = time.perf_counter() - t_cache_start
        print(f"  └─ Cache Hit     : {t_cache_elapsed:.4f} s (Is Cached: {cached_resp.is_cached})\n")

    # Summary Statistics
    avg_retrieval = sum(retrieval_times) / len(retrieval_times)
    avg_llm = sum(llm_gen_times) / len(llm_gen_times)
    avg_total = sum(total_times) / len(total_times)
    avg_tokens = sum(token_counts) / len(token_counts)
    avg_tps = (avg_tokens / avg_llm) if avg_llm > 0 else 0
    avg_prompt_sz = sum(prompt_sizes) / len(prompt_sizes)
    avg_context_sz = sum(context_sizes) / len(context_sizes)

    print("=" * 70)
    print(" 📊 Benchmark Summary Results")
    print("=" * 70)
    print(f" Average Retrieval Time   : {avg_retrieval:.3f} s")
    print(f" Average LLM Gen Time     : {avg_llm:.3f} s")
    print(f" Average Total Latency    : {avg_total:.3f} s")
    print(f" Average Tokens / Sec     : {avg_tps:.2f} tok/s")
    print(f" Average Prompt Size      : {avg_prompt_sz:.0f} chars")
    print(f" Average Context Size     : {avg_context_sz:.0f} chars")
    print("=" * 70)


if __name__ == "__main__":
    run_benchmark()
