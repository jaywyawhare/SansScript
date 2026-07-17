"""Phase 15/20 conformance runner for gold fixtures across modules."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple, Union

from .corpus import ordered_rules, phase5_demo_corpus
from .internal_sandhi import apply_internal_sandhi_text
from .karaka import parse_labeled_args, validate_karaka_args
from .krt_taddhita import derive_krt, derive_taddhita
from .paradigms import (
    get_sup_form,
    get_ting_form,
    phase13_resources,
    validate_subject_verb_agreement,
)
from .ranking import rank_derivations
from .reverse_sandhi import reverse_external_sandhi_text
from .samasa import top_samasa_candidates
from .sandhi import apply_external_sandhi_text
from .valency import phase16_resources, validate_verb_frame


@dataclass(frozen=True)
class ConformanceCaseResult:
    case_id: str
    kind: str
    passed: bool
    details: Dict[str, Any]


@dataclass(frozen=True)
class ConformanceReport:
    passed: int
    failed: int
    total: int
    results: Tuple[ConformanceCaseResult, ...]


def _run_forward_external(case: Dict[str, Any]) -> ConformanceCaseResult:
    out, trace = apply_external_sandhi_text(case["input"])
    exp = case["expected_output"]
    ok = out == exp
    must_rules = case.get("expected_rules_contains", [])
    seen_rules = [t.rule_name for t in trace]
    for r in must_rules:
        ok = ok and any(r in sr for sr in seen_rules)
    return ConformanceCaseResult(
        case_id=case["id"],
        kind=case["kind"],
        passed=ok,
        details={"output": out, "expected": exp, "rules": seen_rules},
    )


def _run_forward_internal(case: Dict[str, Any]) -> ConformanceCaseResult:
    out, trace = apply_internal_sandhi_text(case["input"])
    exp = case["expected_output"]
    ok = out == exp
    must_rules = case.get("expected_rules_contains", [])
    seen_rules = [t.rule_name for t in trace]
    for r in must_rules:
        ok = ok and any(r in sr for sr in seen_rules)
    return ConformanceCaseResult(
        case_id=case["id"],
        kind=case["kind"],
        passed=ok,
        details={"output": out, "expected": exp, "rules": seen_rules},
    )


def _run_reverse_external(case: Dict[str, Any]) -> ConformanceCaseResult:
    cands = reverse_external_sandhi_text(case["input"])
    got = [list(c.tokens) for c in cands]
    expected_contains = case.get("expected_candidates_contains", [])
    ok = True
    for target in expected_contains:
        ok = ok and any(tokens == target for tokens in got)
    return ConformanceCaseResult(
        case_id=case["id"],
        kind=case["kind"],
        passed=ok,
        details={"candidates": got[:10], "expected_contains": expected_contains},
    )


def _run_rank_derivation(case: Dict[str, Any]) -> ConformanceCaseResult:
    corpus = phase5_demo_corpus()
    ranked = rank_derivations(
        start=case["input_tokens"],
        rules=ordered_rules(corpus),
        sutras=corpus,
        max_depth=1,
        beam_width=16,
        top_k=5,
    )
    top = list(ranked[0].tokens) if ranked else []
    exp = case["expected_top_tokens"]
    ok = top == exp
    return ConformanceCaseResult(
        case_id=case["id"],
        kind=case["kind"],
        passed=ok,
        details={"top": top, "expected_top": exp},
    )


def _run_karaka_validate(case: Dict[str, Any]) -> ConformanceCaseResult:
    rows = list(case.get("args", []))
    args = parse_labeled_args(rows)
    errors = validate_karaka_args(args)
    exp_count = int(case.get("expected_error_count", 0))
    ok = len(errors) == exp_count
    return ConformanceCaseResult(
        case_id=case["id"],
        kind=case["kind"],
        passed=ok,
        details={"error_count": len(errors), "expected_error_count": exp_count},
    )


def _run_samasa_top(case: Dict[str, Any]) -> ConformanceCaseResult:
    cands = top_samasa_candidates(case["input"], top_k=1)
    if not cands:
        return ConformanceCaseResult(
            case_id=case["id"],
            kind=case["kind"],
            passed=False,
            details={"error": "No samasa candidates produced"},
        )
    top = cands[0]
    exp = case.get("expected_top", {})
    ok = (
        top.left == exp.get("left")
        and top.right == exp.get("right")
        and top.samasa_type == exp.get("samasa_type")
    )
    return ConformanceCaseResult(
        case_id=case["id"],
        kind=case["kind"],
        passed=ok,
        details={
            "top": {"left": top.left, "right": top.right, "samasa_type": top.samasa_type},
            "expected_top": exp,
        },
    )


def _run_krt_derive(case: Dict[str, Any]) -> ConformanceCaseResult:
    try:
        out = derive_krt(case["base"], case["affix"], context=case.get("context"))
        exp = case["expected_form"]
        ok = out.form == exp
        details = {"form": out.form, "expected": exp}
    except Exception as exc:
        ok = False
        details = {"error": str(exc)}
    return ConformanceCaseResult(
        case_id=case["id"],
        kind=case["kind"],
        passed=ok,
        details=details,
    )


def _run_taddhita_derive(case: Dict[str, Any]) -> ConformanceCaseResult:
    try:
        out = derive_taddhita(case["base"], case["affix"], context=case.get("context"))
        exp = case["expected_form"]
        ok = out.form == exp
        details = {"form": out.form, "expected": exp}
    except Exception as exc:
        ok = False
        details = {"error": str(exc)}
    return ConformanceCaseResult(
        case_id=case["id"],
        kind=case["kind"],
        passed=ok,
        details=details,
    )


def _run_sup_lookup(case: Dict[str, Any]) -> ConformanceCaseResult:
    res = phase13_resources()
    out = get_sup_form(case["lemma"], case["gender"], case["slot"], res)
    exp = case["expected_form"]
    ok = out == exp
    return ConformanceCaseResult(
        case_id=case["id"],
        kind=case["kind"],
        passed=ok,
        details={"form": out, "expected": exp},
    )


def _run_ting_lookup(case: Dict[str, Any]) -> ConformanceCaseResult:
    res = phase13_resources()
    out = get_ting_form(case["dhatu"], case["lakara"], case["slot"], res)
    exp = case["expected_form"]
    ok = out == exp
    return ConformanceCaseResult(
        case_id=case["id"],
        kind=case["kind"],
        passed=ok,
        details={"form": out, "expected": exp},
    )


def _run_agreement(case: Dict[str, Any]) -> ConformanceCaseResult:
    err = validate_subject_verb_agreement(case["subject_number"], case["verb_slot"])
    should_pass = bool(case.get("expected_pass", True))
    ok = (err is None) == should_pass
    return ConformanceCaseResult(
        case_id=case["id"],
        kind=case["kind"],
        passed=ok,
        details={"error": err, "expected_pass": should_pass},
    )


def _run_valency_validate(case: Dict[str, Any]) -> ConformanceCaseResult:
    res = phase16_resources()
    args = parse_labeled_args(case.get("args", []))
    errs = validate_verb_frame(case["verb"], args, res)
    exp_count = int(case.get("expected_error_count", 0))
    ok = len(errs) == exp_count
    return ConformanceCaseResult(
        case_id=case["id"],
        kind=case["kind"],
        passed=ok,
        details={"error_count": len(errs), "expected_error_count": exp_count},
    )


def run_conformance_cases(cases: Sequence[Dict[str, Any]]) -> ConformanceReport:
    results: List[ConformanceCaseResult] = []
    for c in cases:
        kind = c["kind"]
        if kind == "forward_external":
            res = _run_forward_external(c)
        elif kind == "forward_internal":
            res = _run_forward_internal(c)
        elif kind == "reverse_external":
            res = _run_reverse_external(c)
        elif kind == "rank_derivation":
            res = _run_rank_derivation(c)
        elif kind == "karaka_validate":
            res = _run_karaka_validate(c)
        elif kind == "samasa_top":
            res = _run_samasa_top(c)
        elif kind == "krt_derive":
            res = _run_krt_derive(c)
        elif kind == "taddhita_derive":
            res = _run_taddhita_derive(c)
        elif kind == "sup_lookup":
            res = _run_sup_lookup(c)
        elif kind == "ting_lookup":
            res = _run_ting_lookup(c)
        elif kind == "agreement":
            res = _run_agreement(c)
        elif kind == "valency_validate":
            res = _run_valency_validate(c)
        else:
            res = ConformanceCaseResult(
                case_id=c.get("id", "unknown"),
                kind=kind,
                passed=False,
                details={"error": f"Unknown conformance kind: {kind}"},
            )
        results.append(res)

    passed = sum(1 for r in results if r.passed)
    failed = len(results) - passed
    return ConformanceReport(
        passed=passed,
        failed=failed,
        total=len(results),
        results=tuple(results),
    )


def load_conformance_fixture(path: Union[str, Path]) -> Dict[str, Any]:
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8"))


def phase15_fixture_path() -> Path:
    return Path(__file__).resolve().parent / "data" / "conformance_phase15.json"


def run_phase15_conformance() -> ConformanceReport:
    fixture = load_conformance_fixture(phase15_fixture_path())
    return run_conformance_cases(fixture.get("cases", []))


def phase20_fixture_path() -> Path:
    return Path(__file__).resolve().parent / "data" / "conformance_phase20.json"


def run_phase20_conformance() -> ConformanceReport:
    fixture = load_conformance_fixture(phase20_fixture_path())
    return run_conformance_cases(fixture.get("cases", []))


def conformance_report_to_json(report: ConformanceReport) -> str:
    payload = {
        "passed": report.passed,
        "failed": report.failed,
        "total": report.total,
        "results": [
            {
                "case_id": r.case_id,
                "kind": r.kind,
                "passed": r.passed,
                "details": r.details,
            }
            for r in report.results
        ],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)
