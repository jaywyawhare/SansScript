#!/usr/bin/env python3
"""Run Panini conformance fixture and print JSON report."""

import argparse
import os
import sys
from pathlib import Path

# Ensure repo root is importable when executed from tools/
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from panini.conformance import (
    conformance_report_to_json,
    load_conformance_fixture,
    run_conformance_cases,
    run_phase15_conformance,
    run_phase20_conformance,
)


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--phase", choices=("15", "20"), default="20")
    p.add_argument("--fixture", default=None, help="Path to custom conformance fixture JSON")
    args = p.parse_args()

    if args.fixture:
        payload = load_conformance_fixture(Path(args.fixture))
        report = run_conformance_cases(payload.get("cases", []))
    elif args.phase == "15":
        report = run_phase15_conformance()
    else:
        report = run_phase20_conformance()

    print(conformance_report_to_json(report))
    return 0 if report.failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
