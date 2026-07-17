"""Adhikara + anuvritti scope resolution."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Tuple

from .corpus import Sutra


@dataclass(frozen=True)
class ScopedSutra:
    sutra: Sutra
    effective_adhikara: Tuple[str, ...]
    effective_anuvritti: Tuple[str, ...]


def resolve_scopes(corpus: Iterable[Sutra]) -> Tuple[ScopedSutra, ...]:
    rows = tuple(corpus)
    by_code: Dict[str, Sutra] = {s.code: s for s in rows}
    emitted: Dict[str, Tuple[str, ...]] = {}
    active_adhikara: List[str] = []
    out: List[ScopedSutra] = []

    for s in rows:
        tags = set(s.tags)
        if "adhikara_reset" in tags:
            active_adhikara = []

        if s.adhikara:
            if "adhikara_replace" in tags:
                active_adhikara = list(s.adhikara)
            elif "adhikara_end" in tags:
                for a in s.adhikara:
                    if a in active_adhikara:
                        active_adhikara.remove(a)
            else:
                for a in s.adhikara:
                    if a not in active_adhikara:
                        active_adhikara.append(a)

        inherited_terms: List[str] = []
        for src in s.anuvritti_from:
            if src in emitted:
                inherited_terms.extend(emitted[src])

        local_terms = list(s.anuvritti_emit)
        eff_terms: List[str] = []
        for t in inherited_terms + local_terms:
            if t not in eff_terms:
                eff_terms.append(t)

        emitted[s.code] = tuple(eff_terms)
        out.append(
            ScopedSutra(
                sutra=s,
                effective_adhikara=tuple(active_adhikara),
                effective_anuvritti=tuple(eff_terms),
            )
        )

        # If rule marks closure at itself, apply after emission.
        if "adhikara_close_after" in tags:
            for a in s.adhikara:
                if a in active_adhikara:
                    active_adhikara.remove(a)

    return tuple(out)


def scoped_index(scoped: Iterable[ScopedSutra]) -> Dict[str, ScopedSutra]:
    return {x.sutra.code: x for x in scoped}

