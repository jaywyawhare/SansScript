"""Non-greedy derivation graph search for Panini rules."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

from .rule_engine import Application, Candidate, Rule, RuleEngine


@dataclass(frozen=True)
class DerivationStep:
    parent_state: Tuple[str, ...]
    child_state: Tuple[str, ...]
    application: Application


@dataclass(frozen=True)
class DerivationResult:
    finals: Tuple[Tuple[str, ...], ...]
    steps: Tuple[DerivationStep, ...]
    explored: int


class DerivationEngine:
    """Breadth-first derivation with optional beam pruning."""

    def __init__(self, rules: Iterable[Rule]):
        self.engine = RuleEngine(tuple(rules))

    def derive(
        self,
        start: Sequence[str],
        max_depth: int = 8,
        beam_width: int = 128,
        candidate_selector: Optional[Callable[[Sequence[str], int, List[Candidate]], List[Candidate]]] = None,
    ) -> DerivationResult:
        start_state = tuple(start)
        frontier: List[Tuple[Tuple[str, ...], int]] = [(start_state, 0)]
        seen: Dict[Tuple[str, ...], int] = {start_state: 0}
        finals: List[Tuple[str, ...]] = []
        edges: List[DerivationStep] = []
        explored = 0

        while frontier:
            state, depth = frontier.pop(0)
            explored += 1
            cands = self.engine.find_candidates(state)
            if not cands or depth >= max_depth:
                finals.append(state)
                continue

            if candidate_selector is not None:
                cands = candidate_selector(state, depth, cands)

            # Stable ordering already follows rule ordering then left-to-right.
            for cand in cands[:beam_width]:
                child, app = self.engine.apply_candidate(state, cand)
                child_t = tuple(child)
                edges.append(DerivationStep(parent_state=state, child_state=child_t, application=app))
                prev_depth = seen.get(child_t)
                if prev_depth is None or depth + 1 < prev_depth:
                    seen[child_t] = depth + 1
                    frontier.append((child_t, depth + 1))

        uniq_finals = tuple(dict.fromkeys(finals))
        return DerivationResult(finals=uniq_finals, steps=tuple(edges), explored=explored)

    @staticmethod
    def shortest_trace(
        result: DerivationResult,
        target: Sequence[str],
    ) -> Optional[List[DerivationStep]]:
        target_t = tuple(target)
        if target_t not in result.finals:
            return None

        by_child: Dict[Tuple[str, ...], List[DerivationStep]] = {}
        for s in result.steps:
            by_child.setdefault(s.child_state, []).append(s)

        trail: List[DerivationStep] = []
        cur = target_t
        visited = set()
        while cur in by_child:
            if cur in visited:
                return None
            visited.add(cur)
            step = by_child[cur][0]
            trail.append(step)
            cur = step.parent_state
        trail.reverse()
        return trail
