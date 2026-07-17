# Panini Engine (Phase 1-22 Foundations)

This folder contains a formal, declarative rewrite engine for Panini-style rules.

## Scope

Phase 1 provides:

- Rule representation (`Rule`) with LHS/RHS patterns
- Variable binding with predicates (`Var`, `Ref`)
- Deterministic rewrite strategy (priority-first, then leftmost)
- Rewrite trace (`Application`) for debugging/conformance
- A small core sutra set in `sutras.py`

Phase 2 adds:

- External sandhi module (`sandhi.py`)
- Phonological class definitions (`phonology.py`)
- Expanded rule catalog:
  - Savarna dirgha subset
  - Guna/vrddhi subset
  - iko yan aci subset
- simplified visarga behavior

Phase 3 scaffold adds:

- Sutra corpus metadata (`corpus.py`)
- Non-greedy derivation graph search (`derivation.py`)
- Morphology pipeline seeds (`morphology.py`) for early `sup`/`tiṅ` experiments

Phase 4 adds:

- Structured sutra dataset loading from JSON (`corpus.py`, `data/sutras_phase4.json`)
- Conflict-policy selectors (`policies.py`):
  - vipratiṣedha-style ordering hook
  - utsarga-apavāda preference hook
- Policy-driven derivation selection in BFS (`derivation.py`)

Phase 5 adds:

- Inheritance-aware sutra dataset loading (`inherit` rows in JSON)
- Corpus validation helpers (`validate_corpus`)
- Composite Paninian selector:
  - `nitya` priority
  - `utsarga/apavada` preference
- optional `asiddha_zone` gating

Phase 6 adds:

- Adhikara + anuvritti scope resolution (`scoping.py`)
- Dataset support for:
  - `anuvritti_emit`
  - `anuvritti_from`
  - inheritance-aware row loading
- Scope demo corpus (`data/sutras_phase6.json`)

Phase 7 adds:

- Reverse-sandhi candidate generation (`reverse_sandhi.py`)
- Baseline ambiguity ranking over reverse candidates

Phase 8 adds:

- Lexical resource loader (`lexicon.py`)
- Demo lexicon dataset (`data/lexicon_phase8.json`) with:
  - dhatupatha-style entries
  - stem frequencies
- Lexicon-aware reverse-sandhi ranking
- Morphology entrypoint with lexicon-backed dhatu inventory

Phase 9 adds:

- Beam-scored derivation ranking (`ranking.py`)
- Path-level ambiguity ranking over terminal analyses
- Optional integration with:
  - conflict selectors
  - lexicon frequency signal

Phase 10 adds:

- Karaka-vibhakti baseline constraint layer (`karaka.py`)
- Labeled argument parser + validation errors

Phase 11 adds:

- Samasa scaffolding (`samasa.py`)
- Compound split candidate generation
- Baseline samasa-type tagging + ranking

Phase 12 adds:

- Krt/Taddhita affix scaffolding (`krt_taddhita.py`)
- Affix catalogs + validator
- Single-step and chained derivation helpers

Phase 13 adds:

- Structured stri-pratyaya + sup/ting resources (`paradigms.py`)
- Paradigm dataset loader (`data/paradigms_phase13.json`)
- Baseline subject-verb number agreement check

Phase 14 adds:

- Internal sandhi rule set (`internal_sandhi.py`)
- Reverse internal sandhi candidates (via `reverse_sandhi.py`)
- Combined reverse-analysis ranking helper (`rank_reverse_sandhi_analyses`)

Phase 15 adds:

- Formal conformance runner (`conformance.py`)
- Gold fixture dataset (`data/conformance_phase15.json`)
- JSON report emitter + CLI runner (`tools/panini_conformance.py`)

Phase 16 adds:

- Verb valency resource model (`valency.py`)
- Frame-level karaka validation (required/optional roles per verb)
- Valency dataset (`data/valency_phase16.json`)

Phase 17 adds:

- Corpus-scale benchmark runner (`benchmark.py`)
- Suite fixture dataset (`data/benchmark_phase17.json`)
- JSON + CSV benchmark report emitters
- CLI runner (`tools/panini_benchmark.py`)

Phase 18 adds:

- Report artifact persistence helpers (`report_io.py`)
- Baseline diff summaries for conformance/benchmark reports
- Artifact/diff CLI (`tools/panini_reports.py`)

Phase 19 adds:

- Larger benchmark fixture (`data/benchmark_phase19.json`)
- Category-level benchmark metrics in JSON/CSV reports
- Benchmark CLI phase switch (`tools/panini_benchmark.py --phase 17|19`)

Phase 20 adds:

- Extended conformance kinds covering:
  - karaka validation
  - samasa top candidate
  - krt/taddhita derivation checks
  - sup/ting paradigm lookups
  - agreement and valency checks
- Conformance fixture expansion (`data/conformance_phase20.json`)
- Conformance CLI phase switch (`tools/panini_conformance.py --phase 15|20`)

Phase 21 adds:

- Claim-readiness audit framework (`audit.py`)
- 10-dimension support scorecard for Panini completeness claims
- Targets config (`data/claim_targets_phase21.json`)
- Audit CLI (`tools/panini_audit.py`)

Phase 22 adds:

- Scholarly audit profile (`tools/panini_audit.py --profile scholarly`)
- Provenance-quality gate (`data/provenance_phase22.json`)
- Sutra-map coverage gate (`data/sutra_coverage_phase22.json`)

It still does **not** implement complete Ashtadhyayi coverage.

## Run tests

```bash
python3 -m unittest \
  panini.test_rule_engine \
  panini.test_sandhi_phase2 \
  panini.test_derivation_phase3 \
  panini.test_phase4_policies \
  panini.test_phase5_paninian \
  panini.test_phase6_scoping \
  panini.test_phase7_reverse_sandhi \
  panini.test_phase8_lexicon \
  panini.test_phase9_ranking \
  panini.test_phase10_karaka \
  panini.test_phase11_samasa \
  panini.test_phase12_krt_taddhita \
  panini.test_phase13_paradigms \
  panini.test_phase14_internal_sandhi \
  panini.test_phase15_conformance \
  panini.test_phase16_valency \
  panini.test_phase17_benchmark \
  panini.test_phase18_report_io \
  panini.test_phase19_benchmark_categories \
  panini.test_phase20_conformance_extended \
  panini.test_phase21_claim_audit \
  panini.test_phase22_scholarly_audit
```

## Example

```python
from panini.sandhi import apply_external_sandhi_text

out, trace = apply_external_sandhi_text("अ | इ")
print(out)  # ए
```

```python
from panini.morphology import derive_tinanta, best_surface

res = derive_tinanta("भू", "लट्-प्रथम-एक")
print(best_surface(res.finals))
```
