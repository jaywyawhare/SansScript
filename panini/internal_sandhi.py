"""Phase 14: internal sandhi (within-word) rules."""

from __future__ import annotations

from typing import List, Sequence, Tuple

from .phonology import is_voiceless_consonant, is_vowel
from .rule_engine import Ref, Rule, RuleEngine, Var


INTERNAL_SANDHI_RULES: Tuple[Rule, ...] = (
    # Savarna dirgha subset.
    Rule("int a+a -> aa", lhs=("अ", "अ"), rhs=("आ",), priority=200),
    Rule("int i+i -> ii", lhs=("इ", "इ"), rhs=("ई",), priority=200),
    Rule("int u+u -> uu", lhs=("उ", "उ"), rhs=("ऊ",), priority=200),
    # Guna subset.
    Rule("int a+i -> e", lhs=("अ", "इ"), rhs=("ए",), priority=190),
    Rule("int a+u -> o", lhs=("अ", "उ"), rhs=("ओ",), priority=190),
    # iko yan aci subset.
    Rule("int i+vowel -> y+vowel", lhs=("इ", Var("v", predicate=is_vowel)), rhs=("य्", Ref("v")), priority=170),
    Rule("int u+vowel -> v+vowel", lhs=("उ", Var("v", predicate=is_vowel)), rhs=("व्", Ref("v")), priority=170),
    # Visarga subset.
    Rule(
        "int visarga+voiceless -> s+consonant",
        lhs=("ः", Var("c", predicate=is_voiceless_consonant)),
        rhs=("स्", Ref("c")),
        priority=160,
    ),
)


def tokenize_internal_text(text: str) -> List[str]:
    """Space-separated tokenization for internal sandhi experiments."""
    return [t for t in text.strip().split(" ") if t]


def apply_internal_sandhi_tokens(tokens: Sequence[str]) -> Tuple[List[str], list]:
    return RuleEngine(INTERNAL_SANDHI_RULES).rewrite(tokens)


def apply_internal_sandhi_text(text: str) -> Tuple[str, list]:
    out, trace = apply_internal_sandhi_tokens(tokenize_internal_text(text))
    return " ".join(out), trace

