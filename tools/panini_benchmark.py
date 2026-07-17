#!/usr/bin/env python3
"""Run Panini benchmark fixture and print JSON and CSV reports."""

import argparse
import os
import sys
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from panini.benchmark import (
    benchmark_report_to_csv,
    benchmark_report_to_json,
    load_benchmark_fixture,
    run_benchmark_suites,
    run_phase17_benchmark,
    run_phase19_benchmark,
)


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--phase", choices=("17", "19"), default="19")
    p.add_argument("--fixture", default=None, help="Path to custom benchmark fixture JSON")
    args = p.parse_args()

    if args.fixture:
        payload = load_benchmark_fixture(Path(args.fixture))
        report = run_benchmark_suites(payload.get("suites", []))
    elif args.phase == "17":
        report = run_phase17_benchmark()
    else:
        report = run_phase19_benchmark()

    print(benchmark_report_to_json(report))
    print("\n--- CSV ---")
    print(benchmark_report_to_csv(report).rstrip("\n"))
    return 0 if report.failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
