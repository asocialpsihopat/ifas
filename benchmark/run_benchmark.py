#!/usr/bin/env python3
"""
Запуск benchmark для DeepSeek моделей.

Usage:
    python run_benchmark.py

Requires:
    export OPENROUTER_API_KEY=your_key_here
"""

import os
import sys
import json

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_deepseek import run_benchmark, MODELS, PROVIDERS


def main():
    # Check API key
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        print("Error: OPENROUTER_API_KEY environment variable not set")
        print("\nUsage:")
        print("  export OPENROUTER_API_KEY=your_key_here")
        print("  python run_benchmark.py")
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
    print()

    # Run benchmark
    output_path = "output/report.html"
    os.makedirs("output", exist_ok=True)

    results = run_benchmark(
        test_feedbacks=test_feedbacks, models=MODELS, providers=PROVIDERS, output_path=output_path
    )

    print(f"\nBenchmark complete!")
    print(f"Report: {output_path}")


if __name__ == "__main__":
    main()
