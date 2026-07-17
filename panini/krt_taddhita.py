"""Phase 12 krt/taddhita scaffolding."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Mapping, Sequence, Tuple


@dataclass(frozen=True)
class Affix:
    name: str
    category: str  # "krt" or "taddhita"
    suffix: str
    meaning: str
    requires: Tuple[str, ...] = ()


@dataclass(frozen=True)
class DerivedForm:
    base: str
    affix_name: str
    category: str
    form: str
    trace: Tuple[str, ...]


KRT_AFFIXES: Dict[str, Affix] = {
    "क्त": Affix(name="क्त", category="krt", suffix="त", meaning="past participle"),
    "क्त्वा": Affix(name="क्त्वा", category="krt", suffix="त्वा", meaning="gerund"),
    "ल्युट्": Affix(
        name="ल्युट्",
        category="krt",
        suffix="अन",
        meaning="action noun",
        requires=("it:ण्", "sem:action"),
    ),
}

TADDHITA_AFFIXES: Dict[str, Affix] = {
    "अण्": Affix(
        name="अण्",
        category="taddhita",
        suffix="अ",
        meaning="patronymic/derivative",
        requires=("it:ञ्", "sem:lineage"),
    ),
    "मतुप्": Affix(name="मतुप्", category="taddhita", suffix="मत्", meaning="possessive"),
    "तल्": Affix(name="तल्", category="taddhita", suffix="ता", meaning="abstract noun"),
}


def _sandhi_join(base: str, suffix: str) -> str:
    # Minimal join heuristic for scaffold:
    if not base:
        return suffix
    if not suffix:
        return base
    if base.endswith("अ") and suffix.startswith("अ"):
        return base[:-1] + "आ" + suffix[1:]
    return base + suffix


def list_affixes(category: str) -> Tuple[Affix, ...]:
    if category == "krt":
        return tuple(KRT_AFFIXES.values())
    if category == "taddhita":
        return tuple(TADDHITA_AFFIXES.values())
    raise ValueError(f"Unknown affix category: {category}")


def validate_affix_catalog() -> List[str]:
    errors: List[str] = []
    for cat, table in (("krt", KRT_AFFIXES), ("taddhita", TADDHITA_AFFIXES)):
        for key, a in table.items():
            if a.category != cat:
                errors.append(f"Category mismatch for {key}: {a.category} vs {cat}")
            if not a.suffix:
                errors.append(f"Empty suffix for {key}")
            for req in a.requires:
                if not (req.startswith("it:") or req.startswith("sem:")):
                    errors.append(f"Unsupported requirement tag for {key}: {req}")
    return errors


def _requirement_errors(affix: Affix, context: Mapping[str, object] | None) -> List[str]:
    ctx = context or {}
    it_markers = {str(x) for x in ctx.get("it_markers", [])} if isinstance(ctx.get("it_markers", []), (list, tuple, set)) else set()
    semantics = {str(x) for x in ctx.get("semantics", [])} if isinstance(ctx.get("semantics", []), (list, tuple, set)) else set()
    errors: List[str] = []
    for req in affix.requires:
        if req.startswith("it:"):
            marker = req.split(":", 1)[1]
            if marker not in it_markers:
                errors.append(f"missing it marker: {marker}")
        elif req.startswith("sem:"):
            sense = req.split(":", 1)[1]
            if sense not in semantics:
                errors.append(f"missing semantic condition: {sense}")
        else:
            errors.append(f"unsupported requirement: {req}")
    return errors


def derive_krt(base: str, affix_name: str, context: Mapping[str, object] | None = None) -> DerivedForm:
    if affix_name not in KRT_AFFIXES:
        raise ValueError(f"Unknown krt affix: {affix_name}")
    a = KRT_AFFIXES[affix_name]
    req_errors = _requirement_errors(a, context=context)
    if req_errors:
        raise ValueError(f"Unsatisfied requirements for {affix_name}: {', '.join(req_errors)}")
    form = _sandhi_join(base, a.suffix)
    return DerivedForm(
        base=base,
        affix_name=a.name,
        category=a.category,
        form=form,
        trace=(f"{base} + {a.suffix}", form),
    )


def derive_taddhita(base: str, affix_name: str, context: Mapping[str, object] | None = None) -> DerivedForm:
    if affix_name not in TADDHITA_AFFIXES:
        raise ValueError(f"Unknown taddhita affix: {affix_name}")
    a = TADDHITA_AFFIXES[affix_name]
    req_errors = _requirement_errors(a, context=context)
    if req_errors:
        raise ValueError(f"Unsatisfied requirements for {affix_name}: {', '.join(req_errors)}")
    form = _sandhi_join(base, a.suffix)
    return DerivedForm(
        base=base,
        affix_name=a.name,
        category=a.category,
        form=form,
        trace=(f"{base} + {a.suffix}", form),
    )


def derive_many(
    base: str,
    affixes: Sequence[Tuple[str, str]],
    contexts: Sequence[Mapping[str, object] | None] | None = None,
) -> Tuple[DerivedForm, ...]:
    """
    affixes: sequence of (category, affix_name)
    """
    out: List[DerivedForm] = []
    current = base
    contexts = list(contexts) if contexts is not None else [None] * len(affixes)
    if len(contexts) != len(affixes):
        raise ValueError("contexts length must match affixes length")
    for category, name in affixes:
        context = contexts[len(out)]
        if category == "krt":
            d = derive_krt(current, name, context=context)
        elif category == "taddhita":
            d = derive_taddhita(current, name, context=context)
        else:
            raise ValueError(f"Unknown category in chain: {category}")
        out.append(d)
        current = d.form
    return tuple(out)
