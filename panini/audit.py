"""Phase 21: claim-readiness audit for Panini coverage assertions."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Mapping, Tuple, Union

from .benchmark import run_phase19_benchmark
from .conformance import run_phase20_conformance
from .corpus import phase5_demo_corpus
from .krt_taddhita import KRT_AFFIXES, TADDHITA_AFFIXES
from .lexicon import load_lexicon, phase8_demo_lexicon
from .paradigms import load_paradigm_resources, phase13_resources
from .policies import make_paninian_selector, make_utsarga_apavada_selector, make_vipratisedha_selector
from .scoping import resolve_scopes
from .valency import load_valency_resources, phase16_resources


@dataclass(frozen=True)
class DimensionAudit:
    key: str
    title: str
    passed: bool
    score: float
    max_score: float
    summary: str
    gaps: Tuple[str, ...]
    evidence: Dict[str, Any]


@dataclass(frozen=True)
class ClaimAuditReport:
    claim_ready: bool
    score: float
    max_score: float
    dimensions: Tuple[DimensionAudit, ...]


def load_claim_targets(path: Union[str, Path]) -> Dict[str, Any]:
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8"))


def phase21_targets_path() -> Path:
    return Path(__file__).resolve().parent / "data" / "claim_targets_phase21.json"


def phase22_scholarly_targets_path() -> Path:
    return Path(__file__).resolve().parent / "data" / "claim_targets_phase22_scholarly.json"


def _ratio(n: int, d: int) -> float:
    return (float(n) / float(d)) if d else 0.0


def _conformance_kind_set() -> Tuple[set[str], Dict[str, Any]]:
    report = run_phase20_conformance()
    kinds = {r.kind for r in report.results}
    evidence = {
        "failed": report.failed,
        "total": report.total,
        "accuracy": _ratio(report.passed, report.total),
    }
    return kinds, evidence


def _benchmark_category_accuracy() -> Dict[str, float]:
    report = run_phase19_benchmark()
    out = {c.category: c.accuracy for c in report.by_category}
    out["__overall__"] = report.accuracy
    return out


def _load_json(path: str | Path) -> Dict[str, Any]:
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8"))


def _implemented_families(kind_set: set[str], has_it: bool, has_sem: bool, has_paribhasa: bool, has_asiddha: bool) -> set[str]:
    mapping = {
        "forward_external": "sandhi_external",
        "forward_internal": "sandhi_internal",
        "reverse_external": "reverse_sandhi",
        "rank_derivation": "derivation_ranking",
        "karaka_validate": "karaka",
        "samasa_top": "samasa",
        "krt_derive": "krt",
        "taddhita_derive": "taddhita",
        "sup_lookup": "paradigms",
        "ting_lookup": "paradigms",
        "agreement": "paradigms",
        "valency_validate": "valency",
    }
    fam = {mapping[k] for k in kind_set if k in mapping}
    if has_it:
        fam.add("anubandha_it")
    if has_sem:
        fam.add("semantic_conditions")
    if has_paribhasa:
        fam.add("paribhasa")
    if has_asiddha:
        fam.add("asiddhatva")
    return fam


def run_claim_audit(targets: Mapping[str, Any] | None = None) -> ClaimAuditReport:
    cfg = dict(targets or load_claim_targets(phase21_targets_path()))
    required_families = set(cfg.get("required_capability_families", []))
    required_kinds = set(cfg.get("required_prakriya_kinds", []))
    min_sizes = dict(cfg.get("minimum_sizes", {}))
    min_acc = dict(cfg.get("minimum_accuracy", {}))
    target_zones = set(cfg.get("target_asiddha_zones", []))
    paribhasa_features = tuple(cfg.get("paribhasa_features", []))
    ds_paths = dict(cfg.get("dataset_paths", {}))
    scholarly = bool(cfg.get("scholarly_profile", False))

    kind_set, conf_ev = _conformance_kind_set()
    bench = run_phase19_benchmark()
    bench_acc = _benchmark_category_accuracy()

    all_affixes = tuple(KRT_AFFIXES.values()) + tuple(TADDHITA_AFFIXES.values())
    it_affix_count = sum(1 for a in all_affixes for req in a.requires if str(req).startswith("it:"))
    semantic_affix_count = sum(1 for a in all_affixes if a.requires)

    corpus = phase5_demo_corpus()
    zones = {s.asiddha_zone for s in corpus if s.asiddha_zone}

    has_paribhasa = all(
        (
            make_vipratisedha_selector is not None,
            make_utsarga_apavada_selector is not None,
            make_paninian_selector is not None,
            resolve_scopes is not None,
        )
    )
    implemented = _implemented_families(
        kind_set=kind_set,
        has_it=it_affix_count > 0,
        has_sem=semantic_affix_count > 0,
        has_paribhasa=has_paribhasa,
        has_asiddha=bool(zones),
    )

    lex = load_lexicon(Path(ds_paths["lexicon"])) if ds_paths.get("lexicon") else phase8_demo_lexicon()
    par = (
        load_paradigm_resources(Path(ds_paths["paradigms"])) if ds_paths.get("paradigms") else phase13_resources()
    )
    val = load_valency_resources(Path(ds_paths["valency"])) if ds_paths.get("valency") else phase16_resources()
    if ds_paths.get("benchmark_gold"):
        bench_total_cases = len(_load_json(Path(ds_paths["benchmark_gold"])).get("cases", []))
    else:
        bench_total_cases = sum(s.total for s in bench.suites)

    dims: List[DimensionAudit] = []

    cov_hits = len(required_families.intersection(implemented))
    cov_total = len(required_families)
    cov_score = _ratio(cov_hits, cov_total)
    cov_gaps = tuple(sorted(required_families - implemented))
    dims.append(
        DimensionAudit(
            key="coverage_scope",
            title="Sutra/Capability Coverage Scope",
            passed=cov_hits == cov_total and cov_total > 0,
            score=cov_score,
            max_score=1.0,
            summary=f"covered {cov_hits}/{cov_total} capability families",
            gaps=cov_gaps,
            evidence={"implemented_families": sorted(implemented)},
        )
    )

    dims.append(
        DimensionAudit(
            key="anubandha_it",
            title="Anubandha/It Marker Machinery",
            passed=it_affix_count > 0,
            score=1.0 if it_affix_count > 0 else 0.0,
            max_score=1.0,
            summary=f"affix rules with explicit it markers: {it_affix_count}",
            gaps=tuple() if it_affix_count > 0 else ("no explicit it-marker constraints in affix rules",),
            evidence={"it_affix_count": it_affix_count},
        )
    )

    paribhasa_hit = len(paribhasa_features) if has_paribhasa else 0
    dims.append(
        DimensionAudit(
            key="paribhasa_engine",
            title="Paribhasa/Meta-rule Engine",
            passed=has_paribhasa,
            score=_ratio(paribhasa_hit, len(paribhasa_features)),
            max_score=1.0,
            summary=f"meta features detected: {paribhasa_hit}/{len(paribhasa_features)}",
            gaps=tuple() if has_paribhasa else ("policy/scoping meta-engine incomplete",),
            evidence={"features": list(paribhasa_features), "detected": has_paribhasa},
        )
    )

    zone_hits = len(target_zones.intersection(zones))
    dims.append(
        DimensionAudit(
            key="asiddhatva_layering",
            title="Asiddhatva Layering",
            passed=zone_hits == len(target_zones) and len(target_zones) > 0,
            score=_ratio(zone_hits, len(target_zones)),
            max_score=1.0,
            summary=f"asiddha zones present: {zone_hits}/{len(target_zones)}",
            gaps=tuple(sorted(target_zones - zones)),
            evidence={"present_zones": sorted(zones)},
        )
    )

    prak_hits = len(required_kinds.intersection(kind_set))
    prak_total = len(required_kinds)
    prak_passed = prak_hits == prak_total and conf_ev["failed"] == 0
    dims.append(
        DimensionAudit(
            key="complete_prakriya",
            title="Complete Prakriya Pipeline",
            passed=prak_passed,
            score=_ratio(prak_hits, prak_total),
            max_score=1.0,
            summary=f"conformance kinds covered: {prak_hits}/{prak_total}",
            gaps=tuple(sorted(required_kinds - kind_set)),
            evidence=conf_ev,
        )
    )

    dims.append(
        DimensionAudit(
            key="semantic_conditions",
            title="Semantic/Sense Conditions",
            passed=semantic_affix_count > 0,
            score=1.0 if semantic_affix_count > 0 else 0.0,
            max_score=1.0,
            summary=f"affixes with semantic requirements: {semantic_affix_count}",
            gaps=tuple() if semantic_affix_count > 0 else ("no semantic condition constraints configured",),
            evidence={"semantic_affix_count": semantic_affix_count},
        )
    )

    size_hits = 0
    size_total = 4
    size_gaps: List[str] = []
    if len(lex.dhatus) >= int(min_sizes.get("lexicon_dhatus", 0)):
        size_hits += 1
    else:
        size_gaps.append("lexicon_dhatus")
    if len(par.sup_paradigms) >= int(min_sizes.get("paradigm_sup_entries", 0)):
        size_hits += 1
    else:
        size_gaps.append("paradigm_sup_entries")
    if len(par.ting_paradigms) >= int(min_sizes.get("paradigm_ting_entries", 0)):
        size_hits += 1
    else:
        size_gaps.append("paradigm_ting_entries")
    if len(val.frames) >= int(min_sizes.get("valency_frames", 0)):
        size_hits += 1
    else:
        size_gaps.append("valency_frames")
    dims.append(
        DimensionAudit(
            key="data_completeness",
            title="Data Completeness",
            passed=size_hits == size_total,
            score=_ratio(size_hits, size_total),
            max_score=1.0,
            summary=f"resource size thresholds met: {size_hits}/{size_total}",
            gaps=tuple(size_gaps),
            evidence={
                "lexicon_dhatus": len(lex.dhatus),
                "paradigm_sup_entries": len(par.sup_paradigms),
                "paradigm_ting_entries": len(par.ting_paradigms),
                "valency_frames": len(val.frames),
            },
        )
    )

    gold_hits = 0
    gold_total = 2
    gold_gaps: List[str] = []
    conf_case_total = (
        len(_load_json(Path(ds_paths["conformance_gold"])).get("cases", []))
        if ds_paths.get("conformance_gold")
        else int(conf_ev["total"])
    )
    if conf_case_total >= int(min_sizes.get("gold_conformance_cases", 0)):
        gold_hits += 1
    else:
        gold_gaps.append("gold_conformance_cases")
    if bench_total_cases >= int(min_sizes.get("gold_benchmark_cases", 0)):
        gold_hits += 1
    else:
        gold_gaps.append("gold_benchmark_cases")
    dims.append(
        DimensionAudit(
            key="gold_corpus",
            title="Gold Corpus Size",
            passed=gold_hits == gold_total,
            score=_ratio(gold_hits, gold_total),
            max_score=1.0,
            summary=f"gold corpus thresholds met: {gold_hits}/{gold_total}",
            gaps=tuple(gold_gaps),
            evidence={"conformance_cases": conf_case_total, "benchmark_cases": bench_total_cases},
        )
    )

    amb_rev = bench_acc.get("reverse_sandhi", 0.0)
    amb_rank = bench_acc.get("ranking", 0.0)
    amb_hits = 0
    if amb_rev >= float(min_acc.get("ambiguity_reverse", 1.0)):
        amb_hits += 1
    if amb_rank >= float(min_acc.get("ambiguity_ranking", 1.0)):
        amb_hits += 1
    dims.append(
        DimensionAudit(
            key="ambiguity_resolution",
            title="Ambiguity Resolution Quality",
            passed=amb_hits == 2,
            score=_ratio(amb_hits, 2),
            max_score=1.0,
            summary=f"ambiguity accuracy thresholds met: {amb_hits}/2",
            gaps=tuple(
                x
                for x, ok in (
                    ("reverse_sandhi", amb_rev >= float(min_acc.get("ambiguity_reverse", 1.0))),
                    ("ranking", amb_rank >= float(min_acc.get("ambiguity_ranking", 1.0))),
                )
                if not ok
            ),
            evidence={"reverse_sandhi_accuracy": amb_rev, "ranking_accuracy": amb_rank},
        )
    )

    conf_acc_ok = conf_ev["accuracy"] >= float(min_acc.get("conformance", 1.0))
    bench_acc_ok = bench_acc.get("__overall__", 0.0) >= float(min_acc.get("benchmark", 1.0))
    prereq_ok = all(d.passed for d in dims[:-1]) if dims else False
    evidence_ok = prereq_ok and conf_acc_ok and bench_acc_ok
    dims.append(
        DimensionAudit(
            key="claim_evidence",
            title="Claim Evidence Sufficiency",
            passed=evidence_ok,
            score=1.0 if evidence_ok else 0.0,
            max_score=1.0,
            summary="claim evidence is sufficient" if evidence_ok else "claim evidence is insufficient",
            gaps=tuple(
                g
                for g, ok in (
                    ("prerequisite dimensions", prereq_ok),
                    ("conformance accuracy", conf_acc_ok),
                    ("benchmark accuracy", bench_acc_ok),
                )
                if not ok
            ),
            evidence={
                "conformance_accuracy": conf_ev["accuracy"],
                "benchmark_accuracy": bench_acc.get("__overall__", 0.0),
            },
        )
    )

    if scholarly:
        prov_path = cfg.get("provenance_path")
        prov = _load_json(Path(prov_path)) if prov_path else {"datasets": []}
        datasets = list(prov.get("datasets", []))
        non_synth = [d for d in datasets if not bool(d.get("synthetic", True))]
        canonical = [d for d in non_synth if str(d.get("source_type", "")) == "canonical"]
        prov_hits = 0
        prov_total = 2
        if len(non_synth) == len(datasets) and len(datasets) > 0:
            prov_hits += 1
        if len(canonical) == len(datasets) and len(datasets) > 0:
            prov_hits += 1
        dims.append(
            DimensionAudit(
                key="provenance_quality",
                title="Dataset Provenance Quality",
                passed=prov_hits == prov_total,
                score=_ratio(prov_hits, prov_total),
                max_score=1.0,
                summary=f"provenance gates met: {prov_hits}/{prov_total}",
                gaps=tuple(
                    g
                    for g, ok in (
                        ("non_synthetic_sources", len(non_synth) == len(datasets) and len(datasets) > 0),
                        ("canonical_sources", len(canonical) == len(datasets) and len(datasets) > 0),
                    )
                    if not ok
                ),
                evidence={"datasets": len(datasets), "non_synthetic": len(non_synth), "canonical": len(canonical)},
            )
        )

        sutra_map_path = cfg.get("sutra_map_path")
        sm = _load_json(Path(sutra_map_path)) if sutra_map_path else {}
        implemented = int(sm.get("implemented_sutras", 0))
        total = int(sm.get("total_sutras", 0))
        coverage = _ratio(implemented, total)
        threshold = float(cfg.get("minimum_sutra_coverage_ratio", 0.99))
        dims.append(
            DimensionAudit(
                key="sutra_map_coverage",
                title="Sutra-map Coverage Ratio",
                passed=coverage >= threshold and total > 0,
                score=min(1.0, coverage / threshold) if threshold > 0 else 0.0,
                max_score=1.0,
                summary=f"sutra coverage={coverage:.4f}, threshold={threshold:.4f}",
                gaps=tuple() if coverage >= threshold and total > 0 else ("sutra_coverage_below_threshold",),
                evidence={"implemented_sutras": implemented, "total_sutras": total, "coverage": coverage},
            )
        )

    score = sum(d.score for d in dims)
    max_score = sum(d.max_score for d in dims)
    claim_ready = all(d.passed for d in dims)
    return ClaimAuditReport(claim_ready=claim_ready, score=score, max_score=max_score, dimensions=tuple(dims))


def claim_audit_to_json(report: ClaimAuditReport) -> str:
    payload = {
        "claim_ready": report.claim_ready,
        "score": report.score,
        "max_score": report.max_score,
        "readiness": (report.score / report.max_score) if report.max_score else 0.0,
        "dimensions": [
            {
                "key": d.key,
                "title": d.title,
                "passed": d.passed,
                "score": d.score,
                "max_score": d.max_score,
                "summary": d.summary,
                "gaps": list(d.gaps),
                "evidence": d.evidence,
            }
            for d in report.dimensions
        ],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def claim_audit_to_text(report: ClaimAuditReport) -> str:
    lines = [
        f"claim_ready={str(report.claim_ready).lower()}",
        f"score={report.score:.3f}/{report.max_score:.3f}",
        f"readiness={(report.score / report.max_score) if report.max_score else 0.0:.3f}",
    ]
    for d in report.dimensions:
        lines.append(
            f"- {d.key}: {'PASS' if d.passed else 'FAIL'} ({d.score:.3f}/{d.max_score:.3f}) :: {d.summary}"
        )
        if d.gaps:
            lines.append(f"  gaps: {', '.join(d.gaps)}")
    return "\n".join(lines)
