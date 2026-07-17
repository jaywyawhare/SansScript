"""Phase 7 reverse sandhi candidate generation + baseline ranking."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from .internal_sandhi import INTERNAL_SANDHI_RULES, tokenize_internal_text
from .lexicon import Lexicon
from .rule_engine import Ref, Rule, Var
from .sandhi import BOUNDARY, EXTERNAL_SANDHI_RULES, tokenize_phoneme_text


LONG_VOWELS = {"आ", "ई", "ऊ", "ॠ", "ऐ", "औ"}


@dataclass(frozen=True)
class ReverseCandidate:
    rule_name: str
    start: int
    end: int
    tokens: Tuple[str, ...]
    score: int
    bindings: Dict[str, str]


def _var_defs(rule: Rule) -> Dict[str, Var]:
    defs: Dict[str, Var] = {}
    for atom in rule.lhs:
        if isinstance(atom, Var):
            defs[atom.name] = atom
    return defs


def _match_rhs(
    rule: Rule, window: Sequence[str]
) -> Dict[str, str] | None:
    if len(window) != len(rule.rhs):
        return None

    bindings: Dict[str, str] = {}
    vdefs = _var_defs(rule)
    for atom, tok in zip(rule.rhs, window):
        if isinstance(atom, str):
            if atom != tok:
                return None
        elif isinstance(atom, Ref):
            if atom.name in bindings:
                if bindings[atom.name] != tok:
                    return None
            else:
                # bind and immediately validate against lhs var predicate if available
                bindings[atom.name] = tok
                v = vdefs.get(atom.name)
                if v is not None and v.predicate is not None and not v.predicate(tok):
                    return None
        else:
            return None

    # Any prebound vars still must satisfy predicates.
    for name, val in bindings.items():
        v = vdefs.get(name)
        if v is not None and v.predicate is not None and not v.predicate(val):
            return None
    return bindings


def _instantiate_lhs(rule: Rule, bindings: Dict[str, str]) -> List[str] | None:
    out: List[str] = []
    for atom in rule.lhs:
        if isinstance(atom, str):
            out.append(atom)
        elif isinstance(atom, Var):
            if atom.name not in bindings:
                return None
            out.append(bindings[atom.name])
        else:
            return None
    return out


def _lexicon_boost(tokens: Sequence[str], lexicon: Optional[Lexicon]) -> int:
    if lexicon is None:
        return 0
    if BOUNDARY not in tokens:
        form = "".join(tokens)
        return min(200, lexicon.stem_frequency.get(form, 0))
    b = tokens.index(BOUNDARY)
    left = "".join(tokens[:b])
    right = "".join(tokens[b + 1 :])
    return min(200, lexicon.stem_frequency.get(left, 0) + lexicon.stem_frequency.get(right, 0))


def _rank(rule: Rule, lhs_tokens: Sequence[str], out_tokens: Sequence[str], lexicon: Optional[Lexicon]) -> int:
    score = rule.priority * 10
    if BOUNDARY in lhs_tokens:
        score += 5
    score -= sum(1 for t in lhs_tokens if t in LONG_VOWELS)
    # prefer compact final analyses mildly
    score -= max(0, len(out_tokens) - 8)
    score += _lexicon_boost(out_tokens, lexicon)
    return score


def reverse_rules_tokens(
    tokens: Sequence[str],
    rules: Iterable[Rule],
    max_candidates: int = 32,
    lexicon: Optional[Lexicon] = None,
) -> List[ReverseCandidate]:
    cands: List[ReverseCandidate] = []
    seq = list(tokens)
    for rule in rules:
        rhs_len = len(rule.rhs)
        if rhs_len == 0:
            continue
        for i in range(0, len(seq) - rhs_len + 1):
            win = seq[i : i + rhs_len]
            bindings = _match_rhs(rule, win)
            if bindings is None:
                continue
            lhs_inst = _instantiate_lhs(rule, bindings)
            if lhs_inst is None:
                continue
            out = tuple(seq[:i] + lhs_inst + seq[i + rhs_len :])
            cands.append(
                ReverseCandidate(
                    rule_name=rule.name,
                    start=i,
                    end=i + rhs_len,
                    tokens=out,
                    score=_rank(rule, lhs_inst, out, lexicon),
                    bindings=dict(bindings),
                )
            )

    # Dedupe by output analysis, keep highest-scoring witness.
    best: Dict[Tuple[str, ...], ReverseCandidate] = {}
    for c in cands:
        prev = best.get(c.tokens)
        if prev is None or c.score > prev.score:
            best[c.tokens] = c

    ranked = sorted(best.values(), key=lambda c: (-c.score, c.start, c.rule_name, c.tokens))
    return ranked[:max_candidates]


def reverse_external_sandhi_tokens(
    tokens: Sequence[str], max_candidates: int = 32, lexicon: Optional[Lexicon] = None
) -> List[ReverseCandidate]:
    rules = [r for r in EXTERNAL_SANDHI_RULES if BOUNDARY in r.lhs]
    return reverse_rules_tokens(tokens, rules=rules, max_candidates=max_candidates, lexicon=lexicon)


def reverse_external_sandhi_text(
    text: str, max_candidates: int = 32, lexicon: Optional[Lexicon] = None
) -> List[ReverseCandidate]:
    return reverse_external_sandhi_tokens(
        tokenize_phoneme_text(text),
        max_candidates=max_candidates,
        lexicon=lexicon,
    )


def reverse_internal_sandhi_tokens(
    tokens: Sequence[str], max_candidates: int = 32, lexicon: Optional[Lexicon] = None
) -> List[ReverseCandidate]:
    rules = [r for r in INTERNAL_SANDHI_RULES if BOUNDARY not in r.lhs]
    return reverse_rules_tokens(tokens, rules=rules, max_candidates=max_candidates, lexicon=lexicon)


def reverse_internal_sandhi_text(
    text: str, max_candidates: int = 32, lexicon: Optional[Lexicon] = None
) -> List[ReverseCandidate]:
    return reverse_internal_sandhi_tokens(
        tokenize_internal_text(text),
        max_candidates=max_candidates,
        lexicon=lexicon,
    )
