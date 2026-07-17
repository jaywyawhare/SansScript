"""Conflict-resolution policies for derivation search."""

from __future__ import annotations

from typing import Callable, Dict, Iterable, List, Sequence

from .corpus import Sutra
from .rule_engine import Candidate


CandidateSelector = Callable[[Sequence[str], int, List[Candidate]], List[Candidate]]


def make_vipratisedha_selector(sutras: Iterable[Sutra]) -> CandidateSelector:
    """
    Later/more-specific sutra preference:
    - higher precedence first
    - then later code (lexicographic descending) as proxy for 'later rule'
    - then leftmost match
    """
    sutra_list = list(sutras)
    idx: Dict[str, Sutra] = {s.rule.name: s for s in sutra_list}
    code_rank = {s.code: i for i, s in enumerate(sorted(sutra_list, key=lambda x: x.code), start=1)}

    def select(_state: Sequence[str], _depth: int, cands: List[Candidate]) -> List[Candidate]:
        def score(c: Candidate):
            s = idx.get(c.rule.name)
            if s is None:
                return (-c.rule.priority, 0, c.start)
            # higher precedence first, then later code first, then leftmost match.
            return (-s.precedence, -code_rank.get(s.code, 0), c.start)

        return sorted(cands, key=score)

    return select


def make_utsarga_apavada_selector(sutras: Iterable[Sutra]) -> CandidateSelector:
    """
    If any apavada candidates exist at current step, keep only apavada.
    Otherwise keep all candidates.
    """
    idx: Dict[str, Sutra] = {s.rule.name: s for s in sutras}

    def is_apavada(c: Candidate) -> bool:
        s = idx.get(c.rule.name)
        return s is not None and "apavada" in s.tags

    def select(_state: Sequence[str], _depth: int, cands: List[Candidate]) -> List[Candidate]:
        ap = [c for c in cands if is_apavada(c)]
        return ap if ap else list(cands)

    return select


def make_paninian_selector(
    sutras: Iterable[Sutra],
    asiddha_zones_enabled: Sequence[str] = (),
) -> CandidateSelector:
    """
    Composite selector:
    1) Filter by enabled asiddha zones.
    2) Prefer nitya rules.
    3) Prefer apavada over utsarga when both applicable.
    4) Apply vipratisedha-style tie-break:
       higher precedence, then later code, then leftmost.
    """
    sutra_list = list(sutras)
    idx: Dict[str, Sutra] = {s.rule.name: s for s in sutra_list}
    code_rank = {s.code: i for i, s in enumerate(sorted(sutra_list, key=lambda x: x.code), start=1)}
    enabled = set(asiddha_zones_enabled)

    def _meta(c: Candidate) -> Sutra:
        return idx.get(c.rule.name, Sutra("", "", "", c.rule.priority, c.rule))

    def select(_state: Sequence[str], _depth: int, cands: List[Candidate]) -> List[Candidate]:
        scoped = []
        for c in cands:
            m = _meta(c)
            if m.asiddha_zone and m.asiddha_zone not in enabled:
                continue
            scoped.append(c)
        if not scoped:
            return []

        if any(_meta(c).nitya for c in scoped):
            scoped = [c for c in scoped if _meta(c).nitya]

        has_apavada = any("apavada" in _meta(c).tags for c in scoped)
        has_utsarga = any("utsarga" in _meta(c).tags for c in scoped)
        if has_apavada and has_utsarga:
            scoped = [c for c in scoped if "apavada" in _meta(c).tags]

        def score(c: Candidate):
            m = _meta(c)
            return (-m.precedence, -code_rank.get(m.code, 0), c.start)

        return sorted(scoped, key=score)

    return select
