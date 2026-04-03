#!/usr/bin/env python3
"""
Запуск benchmark для DeepSeek моделей.

Usage:
    python run_benchmark.py [--force] [--regenerate-report] [--retry-failed]

Options:
    --force              Игнорировать кэш и запустить все тесты заново
    --regenerate-report  Только перегенерировать HTML-отчёт из существующего кэша
    --retry-failed       Заново обработать только зафейленные запросы

Requires:
    export OPENROUTER_API_KEY=your_key_here
"""

import os
import sys
import json
import argparse

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_deepseek import run_benchmark, regenerate_report, retry_failed_requests, MODELS, PROVIDERS


def main():
    parser = argparse.ArgumentParser(description="DeepSeek Chunking Benchmark")
    parser.add_argument("--force", action="store_true", help="Ignore cache and run all tests again")
    parser.add_argument(
        "--regenerate-report",
        action="store_true",
        help="Regenerate HTML report from existing cache (no API calls)",
    )
    parser.add_argument(
        "--retry-failed", action="store_true", help="Retry only failed requests from cache"
    )
    args = parser.parse_args()

    # Check API key (not needed for --regenerate-report)
    if not args.regenerate_report:
        api_key = os.environ.get("OPENROUTER_API_KEY")
        if not api_key:
            print("Error: OPENROUTER_API_KEY environment variable not set")
            print("\nUsage:")
            print("  export OPENROUTER_API_KEY=your_key_here")
            print("  python run_benchmark.py [--force] [--regenerate-report] [--retry-failed]")
            sys.exit(1)

    # Load test data
    try:
        with open("test_data.json", "r") as f:
            test_feedbacks = json.load(f)
    except FileNotFoundError:
        print("Error: test_data.json not found")
        print("Make sure you're running from the benchmark directory")
        sys.exit(1)

    print(f"Loaded {len(test_feedbacks)} test feedbacks:")
    for fb in test_feedbacks:
        fb_id = fb.get("id", fb.get("feedback_id", "?"))
        print(f"  - Feedback #{fb_id}")

    print(f"\nConfiguration:")
    print(f"  Models: {len(MODELS)}")
    print(f"  Providers: {len(PROVIDERS)}")
    print(f"  Total tests: {len(MODELS) * len(PROVIDERS) * len(test_feedbacks)}")

    # Paths
    output_path = "output/report.html"
    log_path = "output/benchmark.log"
    cache_path = "output/results_cache.json"
    os.makedirs("output", exist_ok=True)

    # Handle modes
    if args.regenerate_report:
        print(f"\nMode: REGENERATE REPORT (no API calls)")
        print("Loading cache...")

        from test_deepseek import load_cache
        from pathlib import Path

        cache = load_cache(Path(cache_path))

        if not cache.get("results"):
            print("Error: No cached results found. Run benchmark first.")
            sys.exit(1)

        results = regenerate_report(
            cache["results"],
            test_feedbacks,
            MODELS,
            PROVIDERS,
            output_path,
        )

        print(f"\nReport regenerated!")
        print(f"Report: {output_path}")
        return

    if args.retry_failed:
        print(f"\nMode: RETRY FAILED (only failed requests from cache)")

        from test_deepseek import load_cache
        from pathlib import Path

        cache = load_cache(Path(cache_path))

        if not cache.get("results"):
            print("Error: No cached results found. Run benchmark first.")
            sys.exit(1)

        failed_count = sum(1 for r in cache["results"] if r.get("status") == "error")
        if failed_count == 0:
            print("No failed requests in cache. All tests passed!")
            return

        print(f"Found {failed_count} failed requests in cache.")
        print("Retrying...")

        results = retry_failed_requests(
            cache,
            test_feedbacks,
            MODELS,
            PROVIDERS,
            output_path=output_path,
            log_path=log_path,
            retry_attempts=3,
            retry_delay=5,
        )

        print(f"\nRetry complete!")
        print(f"Report: {output_path}")
        return

    if args.force:
        print(f"  Mode: FORCE (cache ignored)")
    else:
        print(f"  Mode: RESUME (using cache)")
    print()

    # Normal run
    results = run_benchmark(
        test_feedbacks=test_feedbacks,
        models=MODELS,
        providers=PROVIDERS,
        output_path=output_path,
        log_path=log_path,
        retry_attempts=3,
        retry_delay=5,
        force=args.force,
    )

    print(f"\nBenchmark complete!")
    print(f"Report: {output_path}")


if __name__ == "__main__":
    main()
