#!/usr/bin/env python3
"""
Запуск benchmark для DeepSeek моделей.

Usage:
    python run_benchmark.py [--force]

Options:
    --force    Игнорировать кэш и запустить все тесты заново

Requires:
    export OPENROUTER_API_KEY=your_key_here
"""

import os
import sys
import json
import argparse

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_deepseek import run_benchmark, MODELS, PROVIDERS


def main():
    parser = argparse.ArgumentParser(description="DeepSeek Chunking Benchmark")
    parser.add_argument("--force", action="store_true", help="Ignore cache and run all tests again")
    args = parser.parse_args()

    # Check API key
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        print("Error: OPENROUTER_API_KEY environment variable not set")
        print("\nUsage:")
        print("  export OPENROUTER_API_KEY=your_key_here")
        print("  python run_benchmark.py [--force]")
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
    if args.force:
        print(f"  Mode: FORCE (cache ignored)")
    else:
        print(f"  Mode: RESUME (using cache)")
    print()

    # Run benchmark
    output_path = "output/report.html"
    log_path = "output/benchmark.log"
    os.makedirs("output", exist_ok=True)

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
