#!/usr/bin/env python3
"""Phase 18 report artifact + baseline diff utility."""

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from panini.benchmark import benchmark_report_to_csv, benchmark_report_to_json, run_phase17_benchmark, run_phase19_benchmark
from panini.conformance import conformance_report_to_json, run_phase15_conformance, run_phase20_conformance
from panini.report_io import (
    diff_benchmark_payload,
    diff_conformance_payload,
    read_json,
    save_report_artifacts,
    utc_timestamp_slug,
)


def _run_conformance_payload(phase: str):
    report = run_phase15_conformance() if phase == "15" else run_phase20_conformance()
    return json.loads(conformance_report_to_json(report)), None, report.failed


def _run_benchmark_payload(phase: str):
    report = run_phase17_benchmark() if phase == "17" else run_phase19_benchmark()
    return json.loads(benchmark_report_to_json(report)), benchmark_report_to_csv(report), report.failed


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--kind", choices=("conformance", "benchmark"), required=True)
    p.add_argument("--conformance-phase", choices=("15", "20"), default="20")
    p.add_argument("--benchmark-phase", choices=("17", "19"), default="19")
    p.add_argument("--out-dir", default="panini_artifacts")
    p.add_argument("--timestamp", default=None)
    p.add_argument("--baseline-json", default=None)
    args = p.parse_args()

    if args.kind == "conformance":
        payload, csv_text, failed = _run_conformance_payload(args.conformance_phase)
    else:
        payload, csv_text, failed = _run_benchmark_payload(args.benchmark_phase)

    ts = args.timestamp or utc_timestamp_slug()
    name = f"panini_{args.kind}"
    json_path, csv_path = save_report_artifacts(Path(args.out_dir), name, payload, csv_text=csv_text, timestamp=ts)

    print(f"saved_json={json_path}")
    if csv_path is not None:
        print(f"saved_csv={csv_path}")

    if args.baseline_json:
        baseline = read_json(Path(args.baseline_json))
        if args.kind == "conformance":
            diff = diff_conformance_payload(payload, baseline)
        else:
            diff = diff_benchmark_payload(payload, baseline)

        print(
            "diff:"
            f" delta_passed={diff.delta_passed}"
            f" delta_failed={diff.delta_failed}"
            f" delta_accuracy={diff.delta_accuracy:.6f}"
            f" changed_cases={len(diff.changed_cases)}"
        )

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
