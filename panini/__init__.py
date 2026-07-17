"""Phase 1 Panini rule engine package."""

from .rule_engine import RuleEngine, Rule, Var, Ref, Application
from .sutras import apply_core_sutras, CORE_SUTRAS
from .sandhi import (
    EXTERNAL_SANDHI_RULES,
    apply_external_sandhi_tokens,
    apply_external_sandhi_text,
    apply_external_sandhi_words,
)
from .corpus import (
    Sutra,
    core_corpus,
    ordered_rules,
    load_sutra_dataset,
    phase4_demo_corpus,
    phase5_demo_corpus,
    phase6_demo_corpus,
    sutra_index,
    validate_corpus,
)
from .derivation import DerivationEngine, DerivationResult, DerivationStep
from .morphology import derive_tinanta, derive_tinanta_with_lexicon, derive_subanta, best_surface, DHATUS
from .policies import make_vipratisedha_selector, make_utsarga_apavada_selector, make_paninian_selector
from .scoping import ScopedSutra, resolve_scopes, scoped_index
from .reverse_sandhi import ReverseCandidate, reverse_external_sandhi_tokens, reverse_external_sandhi_text
from .lexicon import DhatuEntry, Lexicon, load_lexicon, phase8_demo_lexicon, validate_lexicon
from .ranking import ScoredAnalysis, rank_derivations, rank_reverse_sandhi_analyses
from .internal_sandhi import INTERNAL_SANDHI_RULES, apply_internal_sandhi_tokens, apply_internal_sandhi_text
from .karaka import (
    VIBHAKTI_BY_KARAKA,
    KarakaArg,
    KarakaConstraintError,
    validate_karaka_args,
    parse_labeled_args,
)
from .samasa import SAMASA_TYPES, SamasaCandidate, generate_samasa_candidates, top_samasa_candidates
from .krt_taddhita import (
    Affix,
    DerivedForm,
    KRT_AFFIXES,
    TADDHITA_AFFIXES,
    list_affixes,
    validate_affix_catalog,
    derive_krt,
    derive_taddhita,
    derive_many,
)
from .paradigms import (
    StriPratyaya,
    SupParadigm,
    TingParadigm,
    ParadigmResources,
    load_paradigm_resources,
    phase13_resources,
    validate_paradigm_resources,
    derive_stri_form,
    get_sup_form,
    get_ting_form,
    validate_subject_verb_agreement,
)
from .conformance import (
    ConformanceCaseResult,
    ConformanceReport,
    run_conformance_cases,
    run_phase15_conformance,
    run_phase20_conformance,
    conformance_report_to_json,
    load_conformance_fixture,
    phase15_fixture_path,
    phase20_fixture_path,
)
from .valency import (
    VerbFrame,
    ValencyResources,
    ValencyError,
    load_valency_resources,
    phase16_resources,
    validate_valency_resources,
    validate_verb_frame,
    summarize_frame,
)
from .benchmark import (
    KindMetrics,
    CategoryMetrics,
    SuiteBenchmark,
    BenchmarkReport,
    run_benchmark_suites,
    run_phase17_benchmark,
    run_phase19_benchmark,
    benchmark_report_to_json,
    benchmark_report_to_csv,
    load_benchmark_fixture,
    phase17_fixture_path,
    phase19_fixture_path,
)
from .report_io import (
    DiffSummary,
    utc_timestamp_slug,
    write_text,
    write_json,
    read_json,
    save_report_artifacts,
    diff_conformance_payload,
    diff_benchmark_payload,
)
from .audit import (
    DimensionAudit,
    ClaimAuditReport,
    load_claim_targets,
    phase21_targets_path,
    phase22_scholarly_targets_path,
    run_claim_audit,
    claim_audit_to_json,
    claim_audit_to_text,
)
