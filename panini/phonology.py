"""Phonological classes for Panini Phase 2."""

from __future__ import annotations

from typing import Set


VOWELS: Set[str] = {
    "अ",
    "आ",
    "इ",
    "ई",
    "उ",
    "ऊ",
    "ऋ",
    "ॠ",
    "ऌ",
    "ए",
    "ऐ",
    "ओ",
    "औ",
}

SEMIVOWELS: Set[str] = {"य्", "र्", "ल्", "व्"}
SIBILANTS: Set[str] = {"श", "ष", "स"}
STOPS_VOICELESS: Set[str] = {"क", "ख", "च", "छ", "ट", "ठ", "त", "थ", "प", "फ"}


def is_vowel(tok: str) -> bool:
    return tok in VOWELS


def is_semivowel(tok: str) -> bool:
    return tok in SEMIVOWELS


def is_sibilant(tok: str) -> bool:
    return tok in SIBILANTS


def is_voiceless_consonant(tok: str) -> bool:
    return tok in STOPS_VOICELESS or tok in SIBILANTS

