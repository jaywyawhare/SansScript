"""Phase 9 probabilistic-style ranking over derivation paths."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

from .corpus import Sutra
from .lexicon import Lexicon
from .reverse_sandhi import reverse_external_sandhi_text, reverse_internal_sandhi_text
from .rule_engine import Candidate, Rule, RuleEngine
from .sandhi import BOUNDARY


@dataclass(frozen=True)
class ScoredAnalysis:
    tokens: Tuple[str, ...]
    score: float
    trace: Tuple[str, ...]


def _state_lexical_score(tokens: Sequence[str], lexicon: Optional[Lexicon]) -> float:
    if lexicon is None:
        return 0.0
    if BOUNDARY in tokens:
        b = list(tokens).index(BOUNDARY)
        left = "".join(tokens[:b])
        right = "".join(tokens[b + 1 :])
        return float(lexicon.stem_frequency.get(left, 0) + lexicon.stem_frequency.get(right, 0))
    return float(lexicon.stem_frequency.get("".join(tokens), 0))


def _step_score(rule_name: str, sutra_idx: Dict[str, Sutra]) -> float:
    s = sutra_idx.get(rule_name)
    if s is None:
        return 1.0
    score = float(s.precedence) / 100.0
    if s.nitya:
        score += 3.0
    if "apavada" in s.tags:
        score += 1.0
    if "utsarga" in s.tags:
        score -= 0.25
    return score


def rank_derivations(
    start: Sequence[str],
    rules: Iterable[Rule],
    sutras: Iterable[Sutra] = (),
    lexicon: Optional[Lexicon] = None,
    max_depth: int = 6,
    beam_width: int = 64,
    top_k: int = 10,
    candidate_selector: Optional[Callable[[Sequence[str], int, List[Candidate]], List[Candidate]]] = None,
) -> Tuple[ScoredAnalysis, ...]:
    """
    Beam search over derivations with cumulative weighted score.
    Returns top-k terminal analyses.
    """
    engine = RuleEngine(tuple(rules))
    sutra_idx = {s.rule.name: s for s in sutras}

    # frontier items: (tokens, depth, score, trace)
    frontier: List[Tuple[Tuple[str, ...], int, float, Tuple[str, ...]]] = [
        (tuple(start), 0, _state_lexical_score(start, lexicon), tuple())
    ]
    finals: List[ScoredAnalysis] = []

    # Keep best score per state/depth to avoid exploding loops.
    best_seen: Dict[Tuple[Tuple[str, ...], int], float] = {}

    for _ in range(max_depth + 1):
        if not frontier:
            break
        next_frontier: List[Tuple[Tuple[str, ...], int, float, Tuple[str, ...]]] = []
        for state, depth, score, trace in frontier:
            cands = engine.find_candidates(state)
            if candidate_selector is not None:
                cands = candidate_selector(state, depth, cands)

            if not cands or depth >= max_depth:
                finals.append(ScoredAnalysis(tokens=state, score=score, trace=trace))
                continue

            for cand in cands[:beam_width]:
                child, app = engine.apply_candidate(state, cand)
                child_t = tuple(child)
                new_score = score
                new_score += _step_score(app.rule_name, sutra_idx)
                new_score += _state_lexical_score(child_t, lexicon) * 0.01
                new_trace = trace + (app.rule_name,)

                key = (child_t, depth + 1)
                prev = best_seen.get(key)
                if prev is None or new_score > prev:
                    best_seen[key] = new_score
                    next_frontier.append((child_t, depth + 1, new_score, new_trace))

        # Beam prune globally by score
        next_frontier.sort(key=lambda x: x[2], reverse=True)
        frontier = next_frontier[:beam_width]

    finals.sort(key=lambda x: x.score, reverse=True)

    # Deduplicate by surface tokens, keep highest score.
    best_by_surface: Dict[Tuple[str, ...], ScoredAnalysis] = {}
    for f in finals:
        prev = best_by_surface.get(f.tokens)
        if prev is None or f.score > prev.score:
            best_by_surface[f.tokens] = f
    ranked = sorted(best_by_surface.values(), key=lambda x: x.score, reverse=True)
    return tuple(ranked[:top_k])


def rank_reverse_sandhi_analyses(
    surface_text: str,
    lexicon: Optional[Lexicon] = None,
    include_external: bool = True,
    include_internal: bool = True,
    top_k: int = 10,
) -> Tuple[ScoredAnalysis, ...]:
    pool: Dict[Tuple[str, ...], ScoredAnalysis] = {}

    if include_external:
        for c in reverse_external_sandhi_text(surface_text, lexicon=lexicon):
            prev = pool.get(c.tokens)
            item = ScoredAnalysis(tokens=c.tokens, score=float(c.score), trace=(c.rule_name,))
            if prev is None or item.score > prev.score:
                pool[c.tokens] = item

    if include_internal:
        for c in reverse_internal_sandhi_text(surface_text, lexicon=lexicon):
            prev = pool.get(c.tokens)
            item = ScoredAnalysis(tokens=c.tokens, score=float(c.score), trace=(c.rule_name,))
            if prev is None or item.score > prev.score:
                pool[c.tokens] = item

    ranked = sorted(pool.values(), key=lambda x: x.score, reverse=True)
    return tuple(ranked[:top_k])
