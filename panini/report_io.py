"""Phase 18: report artifact persistence and baseline diff helpers."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Tuple


def utc_timestamp_slug() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def write_text(path: Path, text: str) -> Path:
    ensure_dir(path.parent)
    path.write_text(text, encoding="utf-8")
    return path


def write_json(path: Path, payload: Mapping[str, Any]) -> Path:
    ensure_dir(path.parent)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def read_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


@dataclass(frozen=True)
class DiffSummary:
    current_total: int
    current_passed: int
    current_failed: int
    baseline_total: int
    baseline_passed: int
    baseline_failed: int
    delta_passed: int
    delta_failed: int
    delta_accuracy: float
    changed_cases: Tuple[str, ...]


def _index_case_pass(results: Iterable[Mapping[str, Any]]) -> Dict[str, bool]:
    out: Dict[str, bool] = {}
    for r in results:
        cid = str(r.get("case_id", ""))
        if not cid:
            continue
        out[cid] = bool(r.get("passed", False))
    return out


def diff_conformance_payload(current: Mapping[str, Any], baseline: Mapping[str, Any]) -> DiffSummary:
    cur_total = int(current.get("total", 0))
    cur_pass = int(current.get("passed", 0))
    cur_fail = int(current.get("failed", max(0, cur_total - cur_pass)))
    base_total = int(baseline.get("total", 0))
    base_pass = int(baseline.get("passed", 0))
    base_fail = int(baseline.get("failed", max(0, base_total - base_pass)))

    cur_idx = _index_case_pass(current.get("results", []))
    base_idx = _index_case_pass(baseline.get("results", []))
    changed = sorted(
        cid for cid in set(cur_idx.keys()).union(base_idx.keys()) if cur_idx.get(cid) != base_idx.get(cid)
    )

    cur_acc = (cur_pass / cur_total) if cur_total else 0.0
    base_acc = (base_pass / base_total) if base_total else 0.0
    return DiffSummary(
        current_total=cur_total,
        current_passed=cur_pass,
        current_failed=cur_fail,
        baseline_total=base_total,
        baseline_passed=base_pass,
        baseline_failed=base_fail,
        delta_passed=cur_pass - base_pass,
        delta_failed=cur_fail - base_fail,
        delta_accuracy=cur_acc - base_acc,
        changed_cases=tuple(changed),
    )


def diff_benchmark_payload(current: Mapping[str, Any], baseline: Mapping[str, Any]) -> DiffSummary:
    # Same shape for high-level summary fields.
    return diff_conformance_payload(current, baseline)


def save_report_artifacts(
    out_dir: Path,
    name: str,
    json_payload: Mapping[str, Any],
    csv_text: str | None = None,
    timestamp: str | None = None,
) -> Tuple[Path, Path | None]:
    ts = timestamp or utc_timestamp_slug()
    base = ensure_dir(out_dir)
    json_path = base / f"{name}_{ts}.json"
    write_json(json_path, json_payload)

    csv_path = None
    if csv_text is not None:
        csv_path = base / f"{name}_{ts}.csv"
        write_text(csv_path, csv_text)
    return json_path, csv_path

