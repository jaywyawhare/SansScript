"""Phase 2 external sandhi rules and helpers."""

from __future__ import annotations

from typing import Iterable, List, Sequence, Tuple, Union

from .phonology import is_voiceless_consonant, is_vowel
from .rule_engine import Ref, Rule, RuleEngine, Var


BOUNDARY = "|"


EXTERNAL_SANDHI_RULES: Tuple[Rule, ...] = (
    # ── Savarna dirgha (akaha savarne dirghah, subset) ──────────────────────
    Rule("a+a -> aa", lhs=("अ", BOUNDARY, "अ"), rhs=("आ",), priority=200),
    Rule("a+aa -> aa", lhs=("अ", BOUNDARY, "आ"), rhs=("आ",), priority=200),
    Rule("aa+a -> aa", lhs=("आ", BOUNDARY, "अ"), rhs=("आ",), priority=200),
    Rule("aa+aa -> aa", lhs=("आ", BOUNDARY, "आ"), rhs=("आ",), priority=200),
    Rule("i+i -> ii", lhs=("इ", BOUNDARY, "इ"), rhs=("ई",), priority=200),
    Rule("i+ii -> ii", lhs=("इ", BOUNDARY, "ई"), rhs=("ई",), priority=200),
    Rule("ii+i -> ii", lhs=("ई", BOUNDARY, "इ"), rhs=("ई",), priority=200),
    Rule("ii+ii -> ii", lhs=("ई", BOUNDARY, "ई"), rhs=("ई",), priority=200),
    Rule("u+u -> uu", lhs=("उ", BOUNDARY, "उ"), rhs=("ऊ",), priority=200),
    Rule("u+uu -> uu", lhs=("उ", BOUNDARY, "ऊ"), rhs=("ऊ",), priority=200),
    Rule("uu+u -> uu", lhs=("ऊ", BOUNDARY, "उ"), rhs=("ऊ",), priority=200),
    Rule("uu+uu -> uu", lhs=("ऊ", BOUNDARY, "ऊ"), rhs=("ऊ",), priority=200),
    # ── Guna / vrddhi style (subset) ────────────────────────────────────────
    Rule("a+i -> e", lhs=("अ", BOUNDARY, "इ"), rhs=("ए",), priority=190),
    Rule("a+ii -> e", lhs=("अ", BOUNDARY, "ई"), rhs=("ए",), priority=190),
    Rule("aa+i -> e", lhs=("आ", BOUNDARY, "इ"), rhs=("ए",), priority=190),
    Rule("aa+ii -> e", lhs=("आ", BOUNDARY, "ई"), rhs=("ए",), priority=190),
    Rule("a+u -> o", lhs=("अ", BOUNDARY, "उ"), rhs=("ओ",), priority=190),
    Rule("a+uu -> o", lhs=("अ", BOUNDARY, "ऊ"), rhs=("ओ",), priority=190),
    Rule("aa+u -> o", lhs=("आ", BOUNDARY, "उ"), rhs=("ओ",), priority=190),
    Rule("aa+uu -> o", lhs=("आ", BOUNDARY, "ऊ"), rhs=("ओ",), priority=190),
    Rule("a+e -> ai", lhs=("अ", BOUNDARY, "ए"), rhs=("ऐ",), priority=185),
    Rule("a+ai -> ai", lhs=("अ", BOUNDARY, "ऐ"), rhs=("ऐ",), priority=185),
    Rule("aa+e -> ai", lhs=("आ", BOUNDARY, "ए"), rhs=("ऐ",), priority=185),
    Rule("aa+ai -> ai", lhs=("आ", BOUNDARY, "ऐ"), rhs=("ऐ",), priority=185),
    Rule("a+o -> au", lhs=("अ", BOUNDARY, "ओ"), rhs=("औ",), priority=185),
    Rule("a+au -> au", lhs=("अ", BOUNDARY, "औ"), rhs=("औ",), priority=185),
    Rule("aa+o -> au", lhs=("आ", BOUNDARY, "ओ"), rhs=("औ",), priority=185),
    Rule("aa+au -> au", lhs=("आ", BOUNDARY, "औ"), rhs=("औ",), priority=185),
    # ── iko yan aci (subset) ────────────────────────────────────────────────
    Rule(
        "i + vowel -> y + vowel",
        lhs=("इ", BOUNDARY, Var("v", predicate=is_vowel)),
        rhs=("य्", Ref("v")),
        priority=170,
    ),
    Rule(
        "ii + vowel -> y + vowel",
        lhs=("ई", BOUNDARY, Var("v", predicate=is_vowel)),
        rhs=("य्", Ref("v")),
        priority=170,
    ),
    Rule(
        "u + vowel -> v + vowel",
        lhs=("उ", BOUNDARY, Var("v", predicate=is_vowel)),
        rhs=("व्", Ref("v")),
        priority=170,
    ),
    Rule(
        "uu + vowel -> v + vowel",
        lhs=("ऊ", BOUNDARY, Var("v", predicate=is_vowel)),
        rhs=("व्", Ref("v")),
        priority=170,
    ),
    Rule(
        "r-vowel + vowel -> r + vowel",
        lhs=("ऋ", BOUNDARY, Var("v", predicate=is_vowel)),
        rhs=("र्", Ref("v")),
        priority=170,
    ),
    Rule(
        "rr-vowel + vowel -> r + vowel",
        lhs=("ॠ", BOUNDARY, Var("v", predicate=is_vowel)),
        rhs=("र्", Ref("v")),
        priority=170,
    ),
    Rule(
        "l-vowel + vowel -> l + vowel",
        lhs=("ऌ", BOUNDARY, Var("v", predicate=is_vowel)),
        rhs=("ल्", Ref("v")),
        priority=170,
    ),
    # ── Visarga behavior (simplified operational subset) ────────────────────
    Rule(
        "visarga + voiceless -> s + consonant",
        lhs=("ः", BOUNDARY, Var("c", predicate=is_voiceless_consonant)),
        rhs=("स्", Ref("c")),
        priority=160,
    ),
    Rule(
        "visarga + vowel -> r + vowel",
        lhs=("ः", BOUNDARY, Var("v", predicate=is_vowel)),
        rhs=("र्", Ref("v")),
        priority=155,
    ),
)


def tokenize_phoneme_text(text: str) -> List[str]:
    """Space-separated phoneme tokenization."""
    return [t for t in text.strip().split(" ") if t]


def apply_external_sandhi_tokens(tokens: Sequence[str]) -> Tuple[List[str], list]:
    engine = RuleEngine(EXTERNAL_SANDHI_RULES)
    return engine.rewrite(tokens)


def apply_external_sandhi_text(text: str) -> Tuple[str, list]:
    tokens, trace = apply_external_sandhi_tokens(tokenize_phoneme_text(text))
    return " ".join(tokens), trace


def apply_external_sandhi_words(words: Sequence[Union[str, Sequence[str]]]) -> Tuple[List[str], list]:
    """Apply sandhi across multiple words represented as phoneme token sequences."""
    stream: List[str] = []
    for idx, word in enumerate(words):
        wtoks = tokenize_phoneme_text(word) if isinstance(word, str) else list(word)
        stream.extend(wtoks)
        if idx + 1 < len(words):
            stream.append(BOUNDARY)
    out, trace = apply_external_sandhi_tokens(stream)
    return out, trace

