"""SansScript v2 Panini Bridge — connects compiler/interpreter to panini/ grammar engine.

Provides vibhakti extraction, kāraka validation, sandhi processing,
verb form recognition, and samāsa compound analysis.
All features are opt-in; existing programs work unchanged.
"""

from __future__ import annotations

import sys
import os
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

# Add parent directory to path so panini/ can be imported
_project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

try:
    from panini.karaka import VIBHAKTI_BY_KARAKA, KarakaArg
    from panini.samasa import top_samasa_candidates
    from panini.valency import phase16_resources, validate_verb_frame
    from panini.reverse_sandhi import reverse_external_sandhi_text
    from panini.sandhi import apply_external_sandhi_words
    from panini.paradigms import phase13_resources
    PANINI_AVAILABLE = True
except ImportError:
    PANINI_AVAILABLE = False


# ── Vibhakti (case suffix) extraction ──

# Suffix → vibhakti name mapping, ordered longest-first for greedy matching
VIBHAKTI_SUFFIXES: List[Tuple[str, str]] = [
    ('एन', 'तृतीया'),     # instrumental (ena)
    ('ना', 'तृतीया'),     # instrumental alt (nā)
    ('आय', 'चतुर्थी'),    # dative (āya)
    ('आत्', 'पञ्चमी'),    # ablative (āt)
    ('स्य', 'षष्ठी'),     # genitive (sya) — also handled by स्य token
    ('ः', 'प्रथमा'),      # nominative (visarga)
    ('म्', 'द्वितीया'),    # accusative (m)
    ('ए', 'सप्तमी'),      # locative (e)
    ('इ', 'सप्तमी'),      # locative alt (i)
]


@dataclass
class VibhaktiResult:
    stem: str
    vibhakti: str


def extract_vibhakti(word: str) -> VibhaktiResult:
    """Detect case suffix in a Devanagari word and return (stem, vibhakti).

    Returns VibhaktiResult with empty vibhakti if no suffix recognized.
    """
    for suffix, vibhakti in VIBHAKTI_SUFFIXES:
        if word.endswith(suffix) and len(word) > len(suffix):
            stem = word[:-len(suffix)]
            return VibhaktiResult(stem=stem, vibhakti=vibhakti)
    return VibhaktiResult(stem=word, vibhakti='')


# ── Kāraka-vibhakti validation ──

# Reverse map: vibhakti → expected kārakas
KARAKA_BY_VIBHAKTI: Dict[str, List[str]] = {}
if PANINI_AVAILABLE:
    for karaka, vibs in VIBHAKTI_BY_KARAKA.items():
        for v in vibs:
            KARAKA_BY_VIBHAKTI.setdefault(v, []).append(karaka)


def validate_karaka_match(vibhakti: str, karaka: str) -> bool:
    """Check if a vibhakti is valid for a given kāraka role.

    Returns True if the match is valid or if panini module is unavailable.
    """
    if not PANINI_AVAILABLE:
        return True
    allowed = VIBHAKTI_BY_KARAKA.get(karaka)
    if allowed is None:
        return False
    return vibhakti in allowed


def validate_params_karaka(params: list) -> List[str]:
    """Validate kāraka-vibhakti consistency for a list of Param nodes.

    Returns list of warning messages (empty if all valid).
    """
    warnings = []
    if not PANINI_AVAILABLE:
        return warnings
    for p in params:
        if p.karaka and p.vibhakti:
            if not validate_karaka_match(p.vibhakti, p.karaka):
                expected = VIBHAKTI_BY_KARAKA.get(p.karaka, ())
                warnings.append(
                    f"कारक चेतावनी: '{p.name}' — कारक '{p.karaka}' expects "
                    f"vibhakti {', '.join(expected)}, got '{p.vibhakti}'"
                )
    return warnings


# ── Sandhi support ──

def apply_sandhi_to_source(source: str) -> str:
    """Apply reverse sandhi to split fused Devanagari tokens in source.

    Only processes Devanagari sequences that aren't inside string literals.
    Returns source with sandhi-fused tokens split for normal tokenization.
    """
    if not PANINI_AVAILABLE:
        return source

    result = []
    i = 0
    in_string = False

    while i < len(source):
        ch = source[i]

        # Track string literal boundaries
        if ch == '"' and (i == 0 or source[i - 1] != '\\'):
            in_string = not in_string
            result.append(ch)
            i += 1
            continue

        if in_string:
            result.append(ch)
            i += 1
            continue

        # Skip comments
        if ch == '#':
            while i < len(source) and source[i] != '\n':
                result.append(source[i])
                i += 1
            continue

        # Look for Devanagari sequences to attempt reverse sandhi
        if _is_devanagari(ch):
            word = []
            start = i
            while i < len(source) and _is_devanagari(source[i]):
                word.append(source[i])
                i += 1
            token = ''.join(word)
            split = _try_reverse_sandhi(token)
            result.append(split)
            continue

        result.append(ch)
        i += 1

    return ''.join(result)


def _is_devanagari(ch: str) -> bool:
    cp = ord(ch)
    return 0x0900 <= cp <= 0x097F or cp == 0x200D


def _try_reverse_sandhi(token: str) -> str:
    """Try to reverse sandhi on a token. Returns original if no split found."""
    # First try common known patterns (fast path)
    split = _common_sandhi_splits.get(token)
    if split is not None:
        return split

    try:
        candidates = reverse_external_sandhi_text(token, max_candidates=10)
        if candidates:
            # Try each candidate, prefer ones that produce a boundary split
            for cand in candidates:
                parts = ''.join(cand.tokens).replace('|', ' ')
                if parts != token and ' ' in parts:
                    # Validate: each part should be at least 1 char
                    words = parts.split()
                    if all(len(w) > 0 for w in words):
                        return parts
    except Exception:
        pass
    return token


# Common sandhi splits for known patterns (fast path, no engine needed)
_common_sandhi_splits = {
    'रामोऽत्र': 'रामः अत्र',
    'देवश्च': 'देवः च',
    'रामश्च': 'रामः च',
    'तच्च': 'तत् च',
    'सोऽपि': 'सः अपि',
    'कोऽपि': 'कः अपि',
    'तदेव': 'तत् एव',
    'नमस्ते': 'नमस्ते',       # not sandhi — proper word
    'रामेण': 'रामेण',          # inflected form, not sandhi
    'तत्र': 'तत्र',            # adverb, not sandhi
    'अत्र': 'अत्र',            # adverb, not sandhi
    'यत्र': 'यत्र',            # adverb, not sandhi
    'सर्वत्र': 'सर्वत्र',        # adverb, not sandhi
    'महात्मा': 'महा आत्मा',
    'सूर्योदयः': 'सूर्य उदयः',
    'देवालयः': 'देव आलयः',
    'विद्यालयः': 'विद्या आलयः',
    'रामायणम्': 'रामायणम्',     # proper noun, not sandhi
}


# ── Forward (external) vowel-junction sandhi ──
#
# Implements the well-defined ac-sandhi subset over the word boundary:
#   * savarṇa-dīrgha  (like + like vowel → long): अ+अ→आ, इ+इ→ई, उ+उ→ऊ
#   * guṇa            (a + i/u → e/o):            अ+इ→ए, अ+उ→ओ
#   * vṛddhi          (a + e/ai/o/au → ai/au):    अ+ए→ऐ, अ+ओ→औ
#   * iko yaṇ aci     (i/u/ṛ + dissimilar vowel → य्/व्/र् + vowel)
#
# Everything outside this subset (visarga, anusvāra, consonant junctions,
# bare-consonant endings) is left space-joined — honestly declined rather
# than guessed. The exact same algorithm is mirrored in vm/vm.c (OP_SANDHI)
# so the interpreter and the compiled VM produce byte-identical output.

# Independent vowel → dependent sign (mātrā). अ has no mātrā (inherent).
_MATRA = {
    'अ': '', 'आ': 'ा', 'इ': 'ि', 'ई': 'ी', 'उ': 'ु', 'ऊ': 'ू',
    'ऋ': 'ृ', 'ए': 'े', 'ऐ': 'ै', 'ओ': 'ो', 'औ': 'ौ',
}
_MATRA_TO_VOWEL = {
    'ा': 'आ', 'ि': 'इ', 'ी': 'ई', 'ु': 'उ', 'ू': 'ऊ',
    'ृ': 'ऋ', 'े': 'ए', 'ै': 'ऐ', 'ो': 'ओ', 'ौ': 'औ',
}
_INDEP_VOWELS = set('अआइईउऊऋएऐओऔ')
_A_CLASS = {'अ', 'आ'}
_I_CLASS = {'इ', 'ई'}
_U_CLASS = {'उ', 'ऊ'}

# (final vowel of word1, initial vowel of word2) → single coalesced vowel.
_COALESCE = {}
for _a in _A_CLASS:
    for _b in _A_CLASS:
        _COALESCE[(_a, _b)] = 'आ'
    for _b in _I_CLASS:
        _COALESCE[(_a, _b)] = 'ए'
    for _b in _U_CLASS:
        _COALESCE[(_a, _b)] = 'ओ'
    _COALESCE[(_a, 'ए')] = 'ऐ'
    _COALESCE[(_a, 'ऐ')] = 'ऐ'
    _COALESCE[(_a, 'ओ')] = 'औ'
    _COALESCE[(_a, 'औ')] = 'औ'
for _a in _I_CLASS:
    for _b in _I_CLASS:
        _COALESCE[(_a, _b)] = 'ई'
for _a in _U_CLASS:
    for _b in _U_CLASS:
        _COALESCE[(_a, _b)] = 'ऊ'

# iko yaṇ: dissimilar-vowel semivowel substitution.
_SEMIVOWEL = {'इ': 'य', 'ई': 'य', 'उ': 'व', 'ऊ': 'व', 'ऋ': 'र'}


def _is_consonant(ch: str) -> bool:
    return 'क' <= ch <= 'ह'


def forward_sandhi(word1: str, word2: str) -> str:
    """Apply forward (external) sandhi at the boundary of two words.

    Handles the ac-sandhi subset (savarṇa-dīrgha, guṇa, vṛddhi, iko yaṇ) and
    space-joins anything outside it. Pure algorithm — no panini/ dependency —
    kept byte-identical with the C VM's OP_SANDHI.
    """
    joined = word1 + " " + word2
    if not word1 or not word2:
        return joined

    # Initial vowel of word2 must be an independent vowel to trigger ac-sandhi.
    v2 = word2[0]
    if v2 not in _INDEP_VOWELS:
        return joined
    rest2 = word2[1:]

    # Final vowel of word1 and the stem that carries it.
    last = word1[-1]
    if last in _INDEP_VOWELS:
        v1, base, carrier = last, word1[:-1], 'indep'
    elif last in _MATRA_TO_VOWEL:
        v1, base, carrier = _MATRA_TO_VOWEL[last], word1[:-1], 'cons'
    elif _is_consonant(last):
        v1, base, carrier = 'अ', word1, 'cons'
    else:
        return joined  # virama / visarga / anusvāra / non-vowel ending

    # Simple vowel coalescence (single resulting vowel).
    vres = _COALESCE.get((v1, v2))
    if vres is not None:
        if carrier == 'cons':
            return base + _MATRA[vres] + rest2
        return base + vres + rest2

    # iko yaṇ aci — only meaningful when a consonant carries the i/u/ṛ vowel.
    if carrier == 'cons' and v1 in _SEMIVOWEL:
        return base + '्' + _SEMIVOWEL[v1] + _MATRA[v2] + rest2

    return joined


# ── Verb form recognition ──

# Cache for verb conjugation lookup tables
_verb_lookup_cache: Optional[Dict[str, Dict]] = None


def build_verb_lookup() -> Dict[str, Dict]:
    """Build lookup table mapping conjugated verb forms to their analysis.

    Returns dict mapping surface form → {lemma, lakara, purusha, vachana}.
    """
    global _verb_lookup_cache
    if _verb_lookup_cache is not None:
        return _verb_lookup_cache

    lookup: Dict[str, Dict] = {}
    if not PANINI_AVAILABLE:
        _verb_lookup_cache = lookup
        return lookup

    try:
        res = phase13_resources()
        for (dhatu, lakara), paradigm in res.ting_paradigms.items():
            for slot, form in paradigm.forms.items():
                if form and form not in lookup:
                    # Parse slot like "प्रथम-एक"
                    parts = slot.split('-')
                    purusha = parts[0] if parts else ''
                    vachana = parts[1] if len(parts) > 1 else ''
                    lookup[form] = {
                        'lemma': dhatu,
                        'lakara': lakara,
                        'purusha': purusha,
                        'vachana': vachana,
                    }
    except Exception:
        pass

    _verb_lookup_cache = lookup
    return lookup


def recognize_verb_form(word: str) -> Optional[Dict]:
    """Recognize a conjugated verb form and return its analysis.

    Returns dict with {lemma, lakara, purusha, vachana} or None.
    """
    lookup = build_verb_lookup()
    return lookup.get(word)


# ── Samāsa (compound) diagnostics ──

def analyze_compound(word: str, top_k: int = 3) -> List[Tuple[str, str, str]]:
    """Analyze a word as a potential compound (samāsa).

    Returns list of (left_part, right_part, compound_type) tuples.
    """
    if not PANINI_AVAILABLE:
        return []

    try:
        candidates = top_samasa_candidates(word, top_k=top_k)
        return [(c.left, c.right, c.samasa_type) for c in candidates]
    except Exception:
        return []


def format_compound_suggestion(word: str) -> Optional[str]:
    """Format a compound analysis suggestion for error messages.

    Returns formatted string or None if no analysis found.
    """
    analyses = analyze_compound(word, top_k=1)
    if not analyses:
        return None
    left, right, stype = analyses[0]
    return f"सूचना: समास विश्लेषण: {left} + {right} ({stype})"


# ── Valency frame validation ──

_valency_resources: Optional[object] = None


def _get_valency_resources():
    """Lazily load valency resources."""
    global _valency_resources
    if _valency_resources is not None:
        return _valency_resources
    if not PANINI_AVAILABLE:
        return None
    try:
        _valency_resources = phase16_resources()
        return _valency_resources
    except Exception:
        return None


def validate_call_frame(verb_name: str, args_with_karaka: list) -> List[str]:
    """Validate a function call against its kāraka valency frame.

    args_with_karaka: list of Param nodes with .karaka set
    Returns list of warning messages.
    """
    res = _get_valency_resources()
    if res is None:
        return []

    karaka_args = []
    for arg in args_with_karaka:
        if hasattr(arg, 'karaka') and arg.karaka:
            karaka_args.append(KarakaArg(
                name=arg.name if hasattr(arg, 'name') else '',
                karaka=arg.karaka,
                vibhakti=arg.vibhakti if hasattr(arg, 'vibhakti') else '',
            ))

    if not karaka_args:
        return []

    try:
        errors = validate_verb_frame(verb_name, karaka_args, res)
        return [e.message for e in errors]
    except Exception:
        return []
