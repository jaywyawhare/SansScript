"""Phase 17/19: benchmark runner with aggregate and category scoring."""

from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Sequence, Tuple, Union

from .conformance import ConformanceCaseResult, run_conformance_cases


@dataclass(frozen=True)
class KindMetrics:
    kind: str
    passed: int
    failed: int
    total: int
    accuracy: float


@dataclass(frozen=True)
class CategoryMetrics:
    category: str
    passed: int
    failed: int
    total: int
    accuracy: float


@dataclass(frozen=True)
class SuiteBenchmark:
    name: str
    passed: int
    failed: int
    total: int
    accuracy: float
    by_kind: Tuple[KindMetrics, ...]
    by_category: Tuple[CategoryMetrics, ...]
    results: Tuple[ConformanceCaseResult, ...]


@dataclass(frozen=True)
class BenchmarkReport:
    suites: Tuple[SuiteBenchmark, ...]
    passed: int
    failed: int
    total: int
    accuracy: float
    by_category: Tuple[CategoryMetrics, ...]


def _calc_kind_metrics(results: Sequence[ConformanceCaseResult]) -> Tuple[KindMetrics, ...]:
    buckets: Dict[str, List[ConformanceCaseResult]] = {}
    for r in results:
        buckets.setdefault(r.kind, []).append(r)

    out: List[KindMetrics] = []
    for kind in sorted(buckets.keys()):
        rs = buckets[kind]
        passed = sum(1 for x in rs if x.passed)
        total = len(rs)
        failed = total - passed
        acc = (passed / total) if total else 0.0
        out.append(KindMetrics(kind=kind, passed=passed, failed=failed, total=total, accuracy=acc))
    return tuple(out)


def _calc_category_metrics(
    results: Sequence[ConformanceCaseResult], category_by_case_id: Mapping[str, str]
) -> Tuple[CategoryMetrics, ...]:
    buckets: Dict[str, List[ConformanceCaseResult]] = {}
    for r in results:
        cat = category_by_case_id.get(r.case_id, "uncategorized")
        buckets.setdefault(cat, []).append(r)

    out: List[CategoryMetrics] = []
    for cat in sorted(buckets.keys()):
        rs = buckets[cat]
        passed = sum(1 for x in rs if x.passed)
        total = len(rs)
        failed = total - passed
        acc = (passed / total) if total else 0.0
        out.append(CategoryMetrics(category=cat, passed=passed, failed=failed, total=total, accuracy=acc))
    return tuple(out)


def run_benchmark_suites(suites: Sequence[Mapping[str, Any]]) -> BenchmarkReport:
    suite_reports: List[SuiteBenchmark] = []
    grand_passed = 0
    grand_failed = 0
    grand_total = 0
    grand_cat_pass: Dict[str, int] = {}
    grand_cat_total: Dict[str, int] = {}

    for s in suites:
        name = str(s.get("name", "unnamed_suite"))
        cases = list(s.get("cases", []))
        case_cat = {str(c.get("id", "")): str(c.get("category", "uncategorized")) for c in cases}
        conf = run_conformance_cases(cases)
        acc = (conf.passed / conf.total) if conf.total else 0.0
        by_category = _calc_category_metrics(conf.results, case_cat)
        suite_reports.append(
            SuiteBenchmark(
                name=name,
                passed=conf.passed,
                failed=conf.failed,
                total=conf.total,
                accuracy=acc,
                by_kind=_calc_kind_metrics(conf.results),
                by_category=by_category,
                results=conf.results,
            )
        )
        grand_passed += conf.passed
        grand_failed += conf.failed
        grand_total += conf.total
        for c in by_category:
            grand_cat_pass[c.category] = grand_cat_pass.get(c.category, 0) + c.passed
            grand_cat_total[c.category] = grand_cat_total.get(c.category, 0) + c.total

    grand_acc = (grand_passed / grand_total) if grand_total else 0.0
    grand_by_category: List[CategoryMetrics] = []
    for cat in sorted(grand_cat_total.keys()):
        total = grand_cat_total[cat]
        passed = grand_cat_pass.get(cat, 0)
        failed = total - passed
        acc = (passed / total) if total else 0.0
        grand_by_category.append(
            CategoryMetrics(category=cat, passed=passed, failed=failed, total=total, accuracy=acc)
        )
    return BenchmarkReport(
        suites=tuple(suite_reports),
        passed=grand_passed,
        failed=grand_failed,
        total=grand_total,
        accuracy=grand_acc,
        by_category=tuple(grand_by_category),
    )


def load_benchmark_fixture(path: Union[str, Path]) -> Dict[str, Any]:
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8"))


def phase17_fixture_path() -> Path:
    return Path(__file__).resolve().parent / "data" / "benchmark_phase17.json"


def run_phase17_benchmark() -> BenchmarkReport:
    fixture = load_benchmark_fixture(phase17_fixture_path())
    return run_benchmark_suites(fixture.get("suites", []))


def phase19_fixture_path() -> Path:
    return Path(__file__).resolve().parent / "data" / "benchmark_phase19.json"


def run_phase19_benchmark() -> BenchmarkReport:
    fixture = load_benchmark_fixture(phase19_fixture_path())
    return run_benchmark_suites(fixture.get("suites", []))


def benchmark_report_to_json(report: BenchmarkReport) -> str:
    payload = {
        "passed": report.passed,
        "failed": report.failed,
        "total": report.total,
        "accuracy": report.accuracy,
        "suites": [
            {
                "name": s.name,
                "passed": s.passed,
                "failed": s.failed,
                "total": s.total,
                "accuracy": s.accuracy,
                "by_kind": [
                    {
                        "kind": k.kind,
                        "passed": k.passed,
                        "failed": k.failed,
                        "total": k.total,
                        "accuracy": k.accuracy,
                    }
                    for k in s.by_kind
                ],
                "by_category": [
                    {
                        "category": c.category,
                        "passed": c.passed,
                        "failed": c.failed,
                        "total": c.total,
                        "accuracy": c.accuracy,
                    }
                    for c in s.by_category
                ],
            }
            for s in report.suites
        ],
        "by_category": [
            {
                "category": c.category,
                "passed": c.passed,
                "failed": c.failed,
                "total": c.total,
                "accuracy": c.accuracy,
            }
            for c in report.by_category
        ],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def benchmark_report_to_csv(report: BenchmarkReport) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["suite", "dimension", "value", "passed", "failed", "total", "accuracy"])
    for s in report.suites:
        for k in s.by_kind:
            w.writerow([s.name, "kind", k.kind, k.passed, k.failed, k.total, f"{k.accuracy:.6f}"])
        for c in s.by_category:
            w.writerow([s.name, "category", c.category, c.passed, c.failed, c.total, f"{c.accuracy:.6f}"])
        w.writerow([s.name, "suite_total", "__suite_total__", s.passed, s.failed, s.total, f"{s.accuracy:.6f}"])
    for c in report.by_category:
        w.writerow(["__overall__", "category", c.category, c.passed, c.failed, c.total, f"{c.accuracy:.6f}"])
    w.writerow(
        ["__overall__", "overall", "__overall__", report.passed, report.failed, report.total, f"{report.accuracy:.6f}"]
    )
    return buf.getvalue()
