"""Phase 1 Panini-style declarative rewrite engine."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple, Union


Token = str
Predicate = Callable[[Token], bool]


@dataclass(frozen=True)
class Var:
    """A variable in a rule's LHS pattern."""

    name: str
    predicate: Optional[Predicate] = None


@dataclass(frozen=True)
class Ref:
    """Reference to a previously bound variable in RHS."""

    name: str


PatternAtom = Union[Token, Var]
RhsAtom = Union[Token, Ref]
Condition = Callable[[Dict[str, Token]], bool]


@dataclass(frozen=True)
class Rule:
    """One Panini-style transformation rule."""

    name: str
    lhs: Tuple[PatternAtom, ...]
    rhs: Tuple[RhsAtom, ...]
    priority: int = 0
    condition: Optional[Condition] = None


@dataclass(frozen=True)
class Application:
    """One concrete rule application in a rewrite trace."""

    rule_name: str
    start: int
    end: int
    before: Tuple[Token, ...]
    after: Tuple[Token, ...]
    bindings: Dict[str, Token]


@dataclass(frozen=True)
class Candidate:
    """A possible rule application at a given location."""

    rule: Rule
    start: int
    end: int
    bindings: Dict[str, Token]


class RuleEngine:
    """Greedy rewrite engine using priority-first then leftmost matching."""

    def __init__(self, rules: Iterable[Rule]):
        self.rules = sorted(tuple(rules), key=lambda r: -r.priority)

    def _match_atom(self, atom: PatternAtom, token: Token, bindings: Dict[str, Token]) -> bool:
        if isinstance(atom, str):
            return token == atom

        existing = bindings.get(atom.name)
        if existing is not None:
            return existing == token

        if atom.predicate is not None and not atom.predicate(token):
            return False

        bindings[atom.name] = token
        return True

    def _match_at(
        self, seq: Sequence[Token], lhs: Sequence[PatternAtom], start: int
    ) -> Optional[Dict[str, Token]]:
        if start + len(lhs) > len(seq):
            return None

        bindings: Dict[str, Token] = {}
        for idx, atom in enumerate(lhs):
            if not self._match_atom(atom, seq[start + idx], bindings):
                return None
        return bindings

    def _build_rhs(self, rhs: Sequence[RhsAtom], bindings: Dict[str, Token]) -> List[Token]:
        out: List[Token] = []
        for atom in rhs:
            if isinstance(atom, str):
                out.append(atom)
            else:
                if atom.name not in bindings:
                    raise ValueError(f"Unbound RHS reference: {atom.name}")
                out.append(bindings[atom.name])
        return out

    def find_candidates(self, tokens: Sequence[Token]) -> List[Candidate]:
        candidates: List[Candidate] = []
        for rule in self.rules:
            for i in range(0, len(tokens) - len(rule.lhs) + 1):
                bindings = self._match_at(tokens, rule.lhs, i)
                if bindings is None:
                    continue
                if rule.condition is not None and not rule.condition(bindings):
                    continue
                candidates.append(
                    Candidate(
                        rule=rule,
                        start=i,
                        end=i + len(rule.lhs),
                        bindings=dict(bindings),
                    )
                )
        return candidates

    def apply_candidate(self, tokens: Sequence[Token], candidate: Candidate) -> Tuple[List[Token], Application]:
        rhs_tokens = self._build_rhs(candidate.rule.rhs, candidate.bindings)
        before = list(tokens[candidate.start : candidate.end])
        out = list(tokens[: candidate.start]) + rhs_tokens + list(tokens[candidate.end :])
        app = Application(
            rule_name=candidate.rule.name,
            start=candidate.start,
            end=candidate.end,
            before=tuple(before),
            after=tuple(rhs_tokens),
            bindings=dict(candidate.bindings),
        )
        return out, app

    def apply_once(self, tokens: Sequence[Token]) -> Tuple[List[Token], Optional[Application]]:
        cands = self.find_candidates(tokens)
        if cands:
            return self.apply_candidate(tokens, cands[0])
        return list(tokens), None

    def rewrite(
        self, tokens: Sequence[Token], max_steps: int = 256
    ) -> Tuple[List[Token], List[Application]]:
        current = list(tokens)
        trace: List[Application] = []
        for _ in range(max_steps):
            nxt, app = self.apply_once(current)
            if app is None:
                break
            current = nxt
            trace.append(app)
        return current, trace
