"""Phase 3 morphology scaffolding (sup/tiṅ seeds + derivation hook)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Sequence, Tuple

from .corpus import core_corpus, ordered_rules
from .derivation import DerivationEngine, DerivationResult
from .lexicon import Lexicon


@dataclass(frozen=True)
class Dhatu:
    name: str
    gana: str
    gloss: str


DHATUS: Dict[str, Dhatu] = {
    "गम्": Dhatu(name="गम्", gana="भ्वादि", gloss="to go"),
    "भू": Dhatu(name="भू", gana="भ्वादि", gloss="to be"),
    "कृ": Dhatu(name="कृ", gana="तनादि", gloss="to do"),
}

# Minimal tiṅ and sup markers as token seeds for derivation.
TING_SUFFIXES: Dict[str, Tuple[str, ...]] = {
    "लट्-प्रथम-एक": ("ति",),
    "लट्-मध्यम-एक": ("सि",),
    "लट्-उत्तम-एक": ("मि",),
}

SUP_SUFFIXES: Dict[str, Tuple[str, ...]] = {
    "प्रथमा-एक": ("ः",),
    "द्वितीया-एक": ("म्",),
    "षष्ठी-एक": ("स्य",),
}


def derive_tinanta(dhatu: str, lakara_person_number: str) -> DerivationResult:
    return derive_tinanta_with_lexicon(dhatu, lakara_person_number, lexicon=None)


def derive_tinanta_with_lexicon(
    dhatu: str, lakara_person_number: str, lexicon: Lexicon | None
) -> DerivationResult:
    dhatu_inventory = DHATUS
    if lexicon is not None:
        dhatu_inventory = {
            k: Dhatu(name=v.root, gana=v.gana, gloss=v.gloss) for k, v in lexicon.dhatus.items()
        }

    if dhatu not in dhatu_inventory:
        raise ValueError(f"Unknown dhatu: {dhatu}")
    if lakara_person_number not in TING_SUFFIXES:
        raise ValueError(f"Unknown tiṅ key: {lakara_person_number}")

    # Seed as [stem, boundary, suffix] to allow sandhi/phonology rewrites.
    start = [dhatu, "|", *TING_SUFFIXES[lakara_person_number]]
    rules = ordered_rules(core_corpus())
    return DerivationEngine(rules).derive(start, max_depth=6, beam_width=64)


def derive_subanta(stem: str, case_number: str) -> DerivationResult:
    if case_number not in SUP_SUFFIXES:
        raise ValueError(f"Unknown sup key: {case_number}")
    start = [stem, "|", *SUP_SUFFIXES[case_number]]
    rules = ordered_rules(core_corpus())
    return DerivationEngine(rules).derive(start, max_depth=6, beam_width=64)


def best_surface(finals: Iterable[Sequence[str]]) -> str:
    # Heuristic: shortest token sequence then lexical order for deterministic output.
    candidates = [" ".join(f) for f in finals]
    candidates.sort(key=lambda s: (len(s.split(" ")), s))
    return candidates[0] if candidates else ""
