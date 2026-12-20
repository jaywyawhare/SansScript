/* SansScript VM — Devanagari text and grammar helpers.
 *
 * Each table here has an identical twin in bootstrap/sans_builtins.py; the
 * conformance suite runs both and compares their output.
 */
#include "panini.h"
#include <stdlib.h>
#include <string.h>

static int utf8_char_bytes(unsigned char c) {
    if (c < 0x80) return 1;
    if ((c & 0xE0) == 0xC0) return 2;
    if ((c & 0xF0) == 0xE0) return 3;
    if ((c & 0xF8) == 0xF0) return 4;
    return 1;
}

#define SANDHI_MAX 512

static size_t sandhi_decode(const char *s, size_t len, uint32_t *cps, size_t cap) {
    size_t n = 0, i = 0;
    while (i < len && n < cap) {
        unsigned char c = (unsigned char)s[i];
        int nb = utf8_char_bytes(c);
        uint32_t cp;
        if (nb == 1) cp = c;
        else if (nb == 2) cp = c & 0x1F;
        else if (nb == 3) cp = c & 0x0F;
        else cp = c & 0x07;
        for (int k = 1; k < nb && i + (size_t)k < len; k++)
            cp = (cp << 6) | ((unsigned char)s[i + k] & 0x3F);
        cps[n++] = cp;
        i += nb;
    }
    return n;
}

static size_t sandhi_encode_cp(uint32_t cp, char *out) {
    if (cp < 0x80) { out[0] = (char)cp; return 1; }
    if (cp < 0x800) {
        out[0] = (char)(0xC0 | (cp >> 6));
        out[1] = (char)(0x80 | (cp & 0x3F));
        return 2;
    }
    if (cp < 0x10000) {
        out[0] = (char)(0xE0 | (cp >> 12));
        out[1] = (char)(0x80 | ((cp >> 6) & 0x3F));
        out[2] = (char)(0x80 | (cp & 0x3F));
        return 3;
    }
    out[0] = (char)(0xF0 | (cp >> 18));
    out[1] = (char)(0x80 | ((cp >> 12) & 0x3F));
    out[2] = (char)(0x80 | ((cp >> 6) & 0x3F));
    out[3] = (char)(0x80 | (cp & 0x3F));
    return 4;
}

static int sandhi_is_indep_vowel(uint32_t cp) {
    return cp == 0x905 || cp == 0x906 || cp == 0x907 || cp == 0x908 ||
           cp == 0x909 || cp == 0x90A || cp == 0x90B || cp == 0x90F ||
           cp == 0x910 || cp == 0x913 || cp == 0x914;
}

static int sandhi_is_consonant(uint32_t cp) { return cp >= 0x915 && cp <= 0x939; }

static uint32_t sandhi_matra_to_vowel(uint32_t m) {
    switch (m) {
        case 0x93E: return 0x906; case 0x93F: return 0x907; case 0x940: return 0x908;
        case 0x941: return 0x909; case 0x942: return 0x90A; case 0x943: return 0x90B;
        case 0x947: return 0x90F; case 0x948: return 0x910; case 0x94B: return 0x913;
        case 0x94C: return 0x914; default: return 0;
    }
}

static uint32_t sandhi_vowel_to_matra(uint32_t v) {
    switch (v) {
        case 0x906: return 0x93E; case 0x907: return 0x93F; case 0x908: return 0x940;
        case 0x909: return 0x941; case 0x90A: return 0x942; case 0x90B: return 0x943;
        case 0x90F: return 0x947; case 0x910: return 0x948; case 0x913: return 0x94B;
        case 0x914: return 0x94C; default: return 0;  /* अ or non-vowel → no mātrā */
    }
}

static uint32_t sandhi_coalesce(uint32_t v1, uint32_t v2) {
    int a1 = (v1 == 0x905 || v1 == 0x906);
    int i1 = (v1 == 0x907 || v1 == 0x908);
    int u1 = (v1 == 0x909 || v1 == 0x90A);
    int a2 = (v2 == 0x905 || v2 == 0x906);
    int i2 = (v2 == 0x907 || v2 == 0x908);
    int u2 = (v2 == 0x909 || v2 == 0x90A);
    if (a1) {
        if (a2) return 0x906;                     /* आ */
        if (i2) return 0x90F;                     /* ए */
        if (u2) return 0x913;                     /* ओ */
        if (v2 == 0x90F || v2 == 0x910) return 0x910;  /* ऐ */
        if (v2 == 0x913 || v2 == 0x914) return 0x914;  /* औ */
    }
    if (i1 && i2) return 0x908;                   /* ई */
    if (u1 && u2) return 0x90A;                   /* ऊ */
    return 0;
}

static uint32_t sandhi_semivowel(uint32_t v1) {
    if (v1 == 0x907 || v1 == 0x908) return 0x92F; /* य */
    if (v1 == 0x909 || v1 == 0x90A) return 0x935; /* व */
    if (v1 == 0x90B) return 0x930;                /* र */
    return 0;
}

/* Apply forward sandhi to two words. Returns a malloc'd UTF-8 string (and sets
 * *out_len) when the ac-sandhi subset applies, or NULL to signal the caller
 * should space-join. */
char *sandhi_forward(const char *w1, size_t l1, const char *w2, size_t l2, size_t *out_len) {
    uint32_t a[SANDHI_MAX], b[SANDHI_MAX];
    size_t na = sandhi_decode(w1, l1, a, SANDHI_MAX);
    size_t nb = sandhi_decode(w2, l2, b, SANDHI_MAX);
    if (na == 0 || nb == 0 || na >= SANDHI_MAX || nb >= SANDHI_MAX) return NULL;

    uint32_t v2 = b[0];
    if (!sandhi_is_indep_vowel(v2)) return NULL;

    uint32_t last = a[na - 1], v1;
    size_t base_n;
    int carrier_cons;
    if (sandhi_is_indep_vowel(last)) { v1 = last; base_n = na - 1; carrier_cons = 0; }
    else if (sandhi_matra_to_vowel(last)) { v1 = sandhi_matra_to_vowel(last); base_n = na - 1; carrier_cons = 1; }
    else if (sandhi_is_consonant(last)) { v1 = 0x905; base_n = na; carrier_cons = 1; }
    else return NULL;

    uint32_t out[SANDHI_MAX * 2 + 4];
    size_t no = 0;
    for (size_t k = 0; k < base_n; k++) out[no++] = a[k];

    uint32_t vres = sandhi_coalesce(v1, v2);
    if (vres) {
        if (carrier_cons) { uint32_t m = sandhi_vowel_to_matra(vres); if (m) out[no++] = m; }
        else out[no++] = vres;
    } else if (carrier_cons) {
        uint32_t sv = sandhi_semivowel(v1);
        if (!sv) return NULL;
        out[no++] = 0x94D;  /* virāma */
        out[no++] = sv;
        uint32_t m = sandhi_vowel_to_matra(v2);
        if (m) out[no++] = m;
    } else {
        return NULL;
    }
    for (size_t k = 1; k < nb; k++) out[no++] = b[k];

    char *buf = malloc(no * 4 + 1);
    size_t bl = 0;
    for (size_t k = 0; k < no; k++) bl += sandhi_encode_cp(out[k], buf + bl);
    buf[bl] = '\0';
    *out_len = bl;
    return buf;
}

/* ── Aksharas (written syllables) ──
 * A new akshara starts at every code point except a combining sign, and except
 * a consonant written after a virāma (it joins the conjunct). */

static int is_combining(uint32_t cp) {
    return (cp >= 0x0900 && cp <= 0x0903) || (cp >= 0x093A && cp <= 0x093C) ||
           (cp >= 0x093E && cp <= 0x094F) || (cp >= 0x0951 && cp <= 0x0957) ||
           (cp >= 0x0962 && cp <= 0x0963) || cp == 0x200C || cp == 0x200D;
}

static int is_deva_consonant(uint32_t cp) {
    return (cp >= 0x0915 && cp <= 0x0939) || (cp >= 0x0958 && cp <= 0x095F);
}

size_t akshara_bounds(const char *s, size_t len, size_t *starts, size_t cap) {
    size_t n = 0, i = 0;
    uint32_t prev = 0;
    while (i < len) {
        int nb = utf8_char_bytes((unsigned char)s[i]);
        uint32_t cp;
        sandhi_decode(s + i, len - i, &cp, 1);
        int joins = is_combining(cp) || (prev == 0x094D && is_deva_consonant(cp));
        if ((!joins || n == 0) && n < cap) starts[n++] = i;
        prev = cp;
        i += (size_t)nb;
    }
    return n;
}

/* ── Vibhakti (case ending) ── */

static const struct { const char *suffix; const char *vibhakti; } VIBHAKTI[] = {
    {"ेन", "तृतीया"}, {"ना", "तृतीया"}, {"ाय", "चतुर्थी"}, {"ात्", "पञ्चमी"},
    {"स्य", "षष्ठी"}, {"ः", "प्रथमा"}, {"म्", "द्वितीया"}, {"े", "सप्तमी"}, {"ि", "सप्तमी"},
    {NULL, NULL}
};

const char *vibhakti_split(const char *w, size_t len, size_t *stem_len) {
    for (int i = 0; VIBHAKTI[i].suffix; i++) {
        size_t sl = strlen(VIBHAKTI[i].suffix);
        if (len > sl && memcmp(w + len - sl, VIBHAKTI[i].suffix, sl) == 0) {
            *stem_len = len - sl;
            return VIBHAKTI[i].vibhakti;
        }
    }
    *stem_len = len;
    return "";
}

/* ── Verb forms (lemma, lakāra) ── */

static const struct { const char *form, *lemma, *lakara; } VERB_FORMS[] = {
    {"भवति", "भू", "लट्"}, {"भवतः", "भू", "लट्"}, {"भवन्ति", "भू", "लट्"},
    {"गच्छति", "गम्", "लट्"}, {"पठति", "पठ्", "लट्"}, {"करोति", "कृ", "लट्"},
    {"ददाति", "दा", "लट्"}, {"नयति", "नी", "लट्"}, {"वदति", "वद्", "लट्"},
    {"लिखति", "लिख्", "लट्"}, {"पश्यति", "दृश्", "लट्"},
    {NULL, NULL, NULL}
};

int verb_form_lookup(const char *w, size_t len, const char **lemma, const char **lakara) {
    for (int i = 0; VERB_FORMS[i].form; i++)
        if (strlen(VERB_FORMS[i].form) == len && memcmp(w, VERB_FORMS[i].form, len) == 0) {
            *lemma = VERB_FORMS[i].lemma;
            *lakara = VERB_FORMS[i].lakara;
            return 1;
        }
    return 0;
}

/* ── Samāsa (compounds) ── */

static const struct { const char *compound, *left, *right, *type; } COMPOUNDS[] = {
    {"राजपुत्रः", "राज", "पुत्र", "तत्पुरुष"},
    {"महात्मा", "महा", "आत्मा", "कर्मधारय"},
    {"विद्यालयः", "विद्या", "आलय", "तत्पुरुष"},
    {"देवालयः", "देव", "आलय", "तत्पुरुष"},
    {"सूर्योदयः", "सूर्य", "उदय", "तत्पुरुष"},
    {"नीलकमलम्", "नील", "कमल", "कर्मधारय"},
    {NULL, NULL, NULL, NULL}
};

int samasa_lookup(const char *w, size_t len, const char **left, const char **right, const char **type) {
    for (int i = 0; COMPOUNDS[i].compound; i++)
        if (strlen(COMPOUNDS[i].compound) == len && memcmp(w, COMPOUNDS[i].compound, len) == 0) {
            *left = COMPOUNDS[i].left;
            *right = COMPOUNDS[i].right;
            *type = COMPOUNDS[i].type;
            return 1;
        }
    return 0;
}
