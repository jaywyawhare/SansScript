"""Sandhi for SansScript: the #!सन्धिः source pass and the सन्धि() builtin.

Both are fixed algorithms with fixed tables, mirrored exactly by
compiler/compiler.sans (source pass) and vm/panini.c (सन्धि), so every
toolchain reads and computes the same thing.
"""

# ── #!सन्धिः: split known fused words before tokenizing ──

# Same table, same order, as सन्धि_मिश्रित/सन्धि_विभक्त in compiler/compiler.sans.
REVERSE_SANDHI = {
    'रामोऽत्र': 'रामः अत्र', 'देवश्च': 'देवः च', 'रामश्च': 'रामः च', 'तच्च': 'तत् च',
    'सोऽपि': 'सः अपि', 'कोऽपि': 'कः अपि', 'तदेव': 'तत् एव', 'महात्मा': 'महा आत्मा',
    'सूर्योदयः': 'सूर्य उदयः', 'देवालयः': 'देव आलयः', 'विद्यालयः': 'विद्या आलयः',
    'नरेन्द्रः': 'नर इन्द्रः', 'महेशः': 'महा ईशः', 'रामस्तत्र': 'रामः तत्र', 'देवोऽपि': 'देवः अपि',
}


def _is_devanagari(ch: str) -> bool:
    return 0x0900 <= ord(ch) <= 0x097F or ch == '\u200d'


def apply_sandhi_to_source(source: str) -> str:
    """Replace each fused word in REVERSE_SANDHI by its parts, outside strings and comments."""
    result = []
    i = 0
    n = len(source)
    in_string = False
    while i < n:
        ch = source[i]
        if in_string:
            result.append(ch)
            if ch == '\\' and i + 1 < n:
                result.append(source[i + 1])
                i += 1
            elif ch == '"':
                in_string = False
            i += 1
        elif ch == '"':
            in_string = True
            result.append(ch)
            i += 1
        elif ch == '#':
            while i < n and source[i] != '\n':
                result.append(source[i])
                i += 1
        elif _is_devanagari(ch):
            start = i
            while i < n and _is_devanagari(source[i]):
                i += 1
            word = source[start:i]
            result.append(REVERSE_SANDHI.get(word, word))
        else:
            result.append(ch)
            i += 1
    return ''.join(result)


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
# than guessed. The exact same algorithm is mirrored in vm/panini.c (OP_SANDHI)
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
    space-joins anything outside it; byte-identical with the VM's OP_SANDHI.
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
