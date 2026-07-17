"""Sutra corpus metadata and ordered rule loading."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple, Union

from .phonology import is_vowel, is_voiceless_consonant
from .rule_engine import Ref, Rule, Var
from .sandhi import EXTERNAL_SANDHI_RULES
from .sutras import CORE_SUTRAS


@dataclass(frozen=True)
class Sutra:
    """A sutra entry with provenance and precedence metadata."""

    code: str
    title: str
    domain: str
    precedence: int
    rule: Rule
    tags: Tuple[str, ...] = ()
    chapter: str = ""
    adhikara: Tuple[str, ...] = ()
    nitya: bool = False
    asiddha_zone: str = ""
    anuvritti_emit: Tuple[str, ...] = ()
    anuvritti_from: Tuple[str, ...] = ()


def _class_predicate(name: str):
    table = {
        "vowel": is_vowel,
        "voiceless_consonant": is_voiceless_consonant,
    }
    if name not in table:
        raise ValueError(f"Unknown token class in sutra dataset: {name}")
    return table[name]


def _parse_pattern_atom(raw: Union[str, dict]):
    if isinstance(raw, str):
        return raw
    if isinstance(raw, dict) and "var" in raw:
        pred = None
        cls = raw.get("class")
        if cls is not None:
            pred = _class_predicate(cls)
        return Var(name=raw["var"], predicate=pred)
    raise ValueError(f"Invalid LHS atom: {raw!r}")


def _parse_rhs_atom(raw: Union[str, dict]):
    if isinstance(raw, str):
        return raw
    if isinstance(raw, dict) and "ref" in raw:
        return Ref(name=raw["ref"])
    raise ValueError(f"Invalid RHS atom: {raw!r}")


def load_sutra_dataset(path: Union[str, Path]) -> Tuple[Sutra, ...]:
    p = Path(path)
    payload = json.loads(p.read_text(encoding="utf-8"))
    rows: List[Sutra] = []
    carry: Optional[Sutra] = None
    for row in payload.get("sutras", []):
        inherit = bool(row.get("inherit", False))
        if inherit and carry is None:
            raise ValueError("First sutra row cannot use inherit=true")

        rule_row = row["rule"]
        lhs = tuple(_parse_pattern_atom(x) for x in rule_row["lhs"])
        rhs = tuple(_parse_rhs_atom(x) for x in rule_row["rhs"])
        precedence = int(row.get("precedence", carry.precedence if (inherit and carry) else 0))
        domain = row.get("domain", carry.domain if (inherit and carry) else "")
        tags = tuple(row.get("tags", list(carry.tags) if (inherit and carry) else []))
        chapter = row.get("chapter", carry.chapter if (inherit and carry) else "")
        adhikara = tuple(row.get("adhikara", list(carry.adhikara) if (inherit and carry) else []))
        nitya = bool(row.get("nitya", carry.nitya if (inherit and carry) else False))
        asiddha_zone = row.get("asiddha_zone", carry.asiddha_zone if (inherit and carry) else "")
        anuvritti_emit = tuple(row.get("anuvritti_emit", list(carry.anuvritti_emit) if (inherit and carry) else []))
        anuvritti_from = tuple(row.get("anuvritti_from", list(carry.anuvritti_from) if (inherit and carry) else []))
        rule = Rule(
            name=rule_row["name"],
            lhs=lhs,
            rhs=rhs,
            priority=precedence,
        )
        carry = Sutra(
            code=row["code"],
            title=row["title"],
            domain=domain,
            precedence=precedence,
            rule=rule,
            tags=tags,
            chapter=chapter,
            adhikara=adhikara,
            nitya=nitya,
            asiddha_zone=asiddha_zone,
            anuvritti_emit=anuvritti_emit,
            anuvritti_from=anuvritti_from,
        )
        rows.append(carry)
    return tuple(rows)


def phase4_demo_corpus() -> Tuple[Sutra, ...]:
    here = Path(__file__).resolve().parent
    return load_sutra_dataset(here / "data" / "sutras_phase4.json")


def phase5_demo_corpus() -> Tuple[Sutra, ...]:
    here = Path(__file__).resolve().parent
    return load_sutra_dataset(here / "data" / "sutras_phase5.json")


def phase6_demo_corpus() -> Tuple[Sutra, ...]:
    here = Path(__file__).resolve().parent
    return load_sutra_dataset(here / "data" / "sutras_phase6.json")


def core_corpus() -> Tuple[Sutra, ...]:
    rows: List[Sutra] = []
    for idx, r in enumerate(CORE_SUTRAS, start=1):
        rows.append(
            Sutra(
                code=f"PH1.{idx:03d}",
                title=r.name,
                domain="core",
                precedence=r.priority,
                rule=r,
            )
        )
    for idx, r in enumerate(EXTERNAL_SANDHI_RULES, start=1):
        rows.append(
            Sutra(
                code=f"SD2.{idx:03d}",
                title=r.name,
                domain="sandhi",
                precedence=r.priority,
                rule=r,
            )
        )
    return tuple(rows)


def ordered_rules(corpus: Iterable[Sutra]) -> Tuple[Rule, ...]:
    rows = sorted(corpus, key=lambda s: (-s.precedence, s.code))
    return tuple(s.rule for s in rows)


def sutra_index(corpus: Iterable[Sutra]) -> Dict[str, Sutra]:
    return {s.rule.name: s for s in corpus}


def validate_corpus(corpus: Iterable[Sutra]) -> List[str]:
    corpus = tuple(corpus)
    errors: List[str] = []
    seen_codes = set()
    seen_rule_names = set()
    for s in corpus:
        if not s.code:
            errors.append("Sutra code cannot be empty")
        if s.code in seen_codes:
            errors.append(f"Duplicate sutra code: {s.code}")
        seen_codes.add(s.code)

        if s.rule.name in seen_rule_names:
            errors.append(f"Duplicate rule name: {s.rule.name}")
        seen_rule_names.add(s.rule.name)

        if s.precedence < 0:
            errors.append(f"Negative precedence: {s.code}")
        if not s.domain:
            errors.append(f"Missing domain: {s.code}")
        if not s.title:
            errors.append(f"Missing title: {s.code}")
    all_codes = {s.code for s in corpus}
    for s in corpus:
        for src in s.anuvritti_from:
            if src not in all_codes:
                errors.append(f"Unknown anuvritti source {src} in {s.code}")
    return errors
