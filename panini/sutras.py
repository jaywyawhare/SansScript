"""Phase 1 core sutras implemented as rewrite rules."""

from __future__ import annotations

from typing import List, Sequence, Tuple

from .phonology import is_vowel, is_voiceless_consonant
from .rule_engine import Ref, Rule, RuleEngine, Var


CORE_SUTRAS: Tuple[Rule, ...] = (
    # Savarna dirgha (minimal subset).
    Rule("अ + अ -> आ", lhs=("अ", "अ"), rhs=("आ",), priority=100),
    Rule("इ + इ -> ई", lhs=("इ", "इ"), rhs=("ई",), priority=100),
    Rule("उ + उ -> ऊ", lhs=("उ", "उ"), rhs=("ऊ",), priority=100),
    # Guna-style merges (minimal subset).
    Rule("इ + अ -> ए", lhs=("इ", "अ"), rhs=("ए",), priority=90),
    Rule("उ + अ -> ओ", lhs=("उ", "अ"), rhs=("ओ",), priority=90),
    # Visarga before voiceless simplified as sibilant insertion.
    Rule(
        "ः + voiceless -> स् + voiceless",
        lhs=("ः", Var("c", predicate=is_voiceless_consonant)),
        rhs=("स्", Ref("c")),
        priority=80,
    ),
    # Generic contraction for duplicate vowels via variable binding.
    Rule(
        "vowel duplication contraction",
        lhs=(Var("v", predicate=is_vowel), Var("v", predicate=is_vowel)),
        rhs=(Ref("v"),),
        priority=10,
    ),
)


def _tokenize(source: str) -> List[str]:
    # Phase 1: tokenized input is space-separated.
    # If user passes no spaces, treat each codepoint as a token.
    s = source.strip()
    if not s:
        return []
    if " " in s:
        return [t for t in s.split(" ") if t]
    return list(s)


def apply_core_sutras(source: Sequence[str] | str) -> Tuple[List[str], list]:
    engine = RuleEngine(CORE_SUTRAS)
    tokens = _tokenize(source) if isinstance(source, str) else list(source)
    return engine.rewrite(tokens)
