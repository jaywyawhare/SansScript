/* SansScript VM: Devanagari text and grammar helpers */
#ifndef PANINI_H
#define PANINI_H

#include <stddef.h>
#include <stdint.h>

/* Joins two words with forward vowel sandhi; malloc'd result, or NULL if the
 * junction is outside the supported rules (caller then joins with a space). */
char *sandhi_forward(const char *w1, size_t l1, const char *w2, size_t l2, size_t *out_len);

/** Byte offsets where each akshara of s starts; returns how many (at most cap). */
size_t akshara_bounds(const char *s, size_t len, size_t *starts, size_t cap);

/** Case ending of a word: returns the vibhakti name ("" if none) and the stem length. */
const char *vibhakti_split(const char *w, size_t len, size_t *stem_len);

int verb_form_lookup(const char *w, size_t len, const char **lemma, const char **lakara);
int samasa_lookup(const char *w, size_t len, const char **left, const char **right, const char **type);

#endif
