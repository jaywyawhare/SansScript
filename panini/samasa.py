"""Phase 11 samasa scaffolding: compound split candidates and ranking."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List, Sequence, Tuple

from .lexicon import Lexicon


SAMASA_TYPES: Tuple[str, ...] = ("तत्पुरुष", "कर्मधारय", "द्वन्द्व", "बहुव्रीहि", "अव्ययीभाव")


@dataclass(frozen=True)
class SamasaCandidate:
    surface: str
    left: str
    right: str
    samasa_type: str
    score: float


def _default_type(left: str, right: str) -> str:
    if left == right:
        return "द्वन्द्व"
    if left.endswith("ा") and right.endswith("ः"):
        return "कर्मधारय"
    return "तत्पुरुष"


def _lex_score(left: str, right: str, lexicon: Lexicon | None) -> float:
    if lexicon is None:
        return 0.0
    return float(lexicon.stem_frequency.get(left, 0) + lexicon.stem_frequency.get(right, 0))


def generate_samasa_candidates(
    surface: str,
    lexicon: Lexicon | None = None,
    min_part_len: int = 1,
) -> List[SamasaCandidate]:
    """
    Generate baseline compound split candidates by all bipartitions.
    """
    s = surface.strip()
    out: List[SamasaCandidate] = []
    if len(s) < max(2, min_part_len * 2):
        return out

    for i in range(min_part_len, len(s) - min_part_len + 1):
        left = s[:i]
        right = s[i:]
        stype = _default_type(left, right)
        score = _lex_score(left, right, lexicon)
        # mild preference for balanced splits
        score -= abs(len(left) - len(right)) * 0.1
        out.append(
            SamasaCandidate(
                surface=s,
                left=left,
                right=right,
                samasa_type=stype,
                score=score,
            )
        )

    out.sort(key=lambda c: c.score, reverse=True)
    return out


def top_samasa_candidates(
    surface: str,
    lexicon: Lexicon | None = None,
    top_k: int = 5,
) -> Tuple[SamasaCandidate, ...]:
    cands = generate_samasa_candidates(surface, lexicon=lexicon)
    return tuple(cands[:top_k])

