#!/usr/bin/env python3
"""Run Phase 21 Panini claim-readiness audit."""

import argparse
import os
import sys
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from panini.audit import (
    claim_audit_to_json,
    claim_audit_to_text,
    load_claim_targets,
    phase21_targets_path,
    phase22_scholarly_targets_path,
    run_claim_audit,
)


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--profile", choices=("engineering", "scholarly"), default="engineering")
    p.add_argument("--targets", default=None, help="Path to claim target JSON")
    p.add_argument("--format", choices=("text", "json"), default="text")
    args = p.parse_args()

    if args.targets:
        targets = load_claim_targets(Path(args.targets))
    elif args.profile == "scholarly":
        targets = load_claim_targets(phase22_scholarly_targets_path())
    else:
        targets = load_claim_targets(phase21_targets_path())
    report = run_claim_audit(targets=targets)

    if args.format == "json":
        print(claim_audit_to_json(report))
    else:
        print(claim_audit_to_text(report))
    return 0 if report.claim_ready else 2


if __name__ == "__main__":
    raise SystemExit(main())
