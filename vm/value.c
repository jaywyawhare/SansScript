/* SansScript VM — Value implementation */
#include "value.h"
#include <stdlib.h>
#include <string.h>

static int utf8_char_bytes(unsigned char c) {
    if (c < 0x80) return 1;
    if ((c & 0xE0) == 0xC0) return 2;
    if ((c & 0xF0) == 0xE0) return 3;
    if ((c & 0xF8) == 0xF0) return 4;
    return 1;
}

size_t sans_str_charlen(const char *data, size_t byte_len) {
    size_t count = 0;
    size_t i = 0;
    while (i < byte_len) {
        i += utf8_char_bytes((unsigned char)data[i]);
        count++;
    }
    return count;
}

SansStr *sans_str_new(const char *data, size_t len) {
    SansStr *s = malloc(sizeof(SansStr) + len + 1);
    s->refcount = 1;
    s->len = len;
    s->char_len = sans_str_charlen(data, len);
    memcpy(s->data, data, len);
    s->data[len] = '\0';
    return s;
}

SansList *sans_list_new(void) {
    SansList *l = malloc(sizeof(SansList));
    l->refcount = 1;
    l->count = 0;
    l->capacity = 8;
    l->items = malloc(sizeof(Value) * l->capacity);
    return l;
}

/* Append taking ownership of v (no incref). */
void sans_list_append_owned(SansList *list, Value v) {
    if (list->count >= list->capacity) {
        list->capacity *= 2;
        list->items = realloc(list->items, sizeof(Value) * list->capacity);
    }
    list->items[list->count++] = v;
}

void sans_list_append(SansList *list, Value v) {
    val_incref(&v);
    sans_list_append_owned(list, v);
}

SansFunc *sans_func_new(uint32_t func_idx, uint16_t ncap) {
    SansFunc *f = malloc(sizeof(SansFunc) + sizeof(Value) * ncap);
    f->refcount = 1;
    f->func_idx = func_idx;
    f->ncap = ncap;
    return f;
}

/* ── Maps ── */

static uint64_t key_hash(Value *k) {
    uint64_t h;
    if (k->type == VAL_INT) {
        h = (uint64_t)k->as.i + 0x9E3779B97F4A7C15ull;
        h = (h ^ (h >> 30)) * 0xBF58476D1CE4E5B9ull;
        h = (h ^ (h >> 27)) * 0x94D049BB133111EBull;
        return h ^ (h >> 31);
    }
    h = 0xCBF29CE484222325ull;
    for (size_t i = 0; i < k->as.str->len; i++)
        h = (h ^ (uint8_t)k->as.str->data[i]) * 0x100000001B3ull;
    return h ^ 0x5555;
}

static bool key_equal(Value *a, Value *b) {
    if (a->type != b->type) return false;
    if (a->type == VAL_INT) return a->as.i == b->as.i;
    return a->as.str->len == b->as.str->len && memcmp(a->as.str->data, b->as.str->data, a->as.str->len) == 0;
}

static void map_reindex(SansMap *m, size_t cap) {
    free(m->index);
    m->index_cap = cap;
    m->index = malloc(sizeof(int32_t) * cap);
    for (size_t i = 0; i < cap; i++) m->index[i] = -1;
    for (size_t e = 0; e < m->count; e++) {
        size_t b = (size_t)key_hash(&m->keys[e]) & (cap - 1);
        while (m->index[b] >= 0) b = (b + 1) & (cap - 1);
        m->index[b] = (int32_t)e;
    }
}

SansMap *sans_map_new(void) {
    SansMap *m = malloc(sizeof(SansMap));
    m->refcount = 1;
    m->count = 0;
    m->capacity = 8;
    m->keys = malloc(sizeof(Value) * m->capacity);
    m->vals = malloc(sizeof(Value) * m->capacity);
    m->index = NULL;
    map_reindex(m, 16);
    return m;
}

long sans_map_find(SansMap *m, Value *key) {
    size_t b = (size_t)key_hash(key) & (m->index_cap - 1);
    while (m->index[b] >= 0) {
        if (key_equal(&m->keys[m->index[b]], key)) return m->index[b];
        b = (b + 1) & (m->index_cap - 1);
    }
    return -1;
}

void sans_map_set(SansMap *m, Value key, Value val) {
    long pos = sans_map_find(m, &key);
    if (pos >= 0) {
        val_decref(&key);
        val_decref(&m->vals[pos]);
        m->vals[pos] = val;
        return;
    }
    if (m->count >= m->capacity) {
        m->capacity *= 2;
        m->keys = realloc(m->keys, sizeof(Value) * m->capacity);
        m->vals = realloc(m->vals, sizeof(Value) * m->capacity);
    }
    m->keys[m->count] = key;
    m->vals[m->count] = val;
    m->count++;
    if (m->count * 2 >= m->index_cap) map_reindex(m, m->index_cap * 2);
    else {
        size_t b = (size_t)key_hash(&key) & (m->index_cap - 1);
        while (m->index[b] >= 0) b = (b + 1) & (m->index_cap - 1);
        m->index[b] = (int32_t)(m->count - 1);
    }
}

void sans_map_remove(SansMap *m, size_t pos) {
    val_decref(&m->keys[pos]);
    val_decref(&m->vals[pos]);
    memmove(&m->keys[pos], &m->keys[pos + 1], sizeof(Value) * (m->count - pos - 1));
    memmove(&m->vals[pos], &m->vals[pos + 1], sizeof(Value) * (m->count - pos - 1));
    m->count--;
    map_reindex(m, m->index_cap);
}

Value val_map_take(SansMap *m) { return (Value){.type = VAL_MAP, .as.map = m}; }

Value val_int(int64_t v) { return (Value){.type = VAL_INT, .as.i = v}; }
Value val_dec(double v) { return (Value){.type = VAL_DEC, .as.d = v}; }
Value val_bool(bool v) { return (Value){.type = VAL_BOOL, .as.b = v}; }
Value val_str(const char *data, size_t len) { return (Value){.type = VAL_STR, .as.str = sans_str_new(data, len)}; }
Value val_str_take(SansStr *s) { return (Value){.type = VAL_STR, .as.str = s}; }
Value val_list_take(SansList *l) { return (Value){.type = VAL_LIST, .as.list = l}; }
Value val_none(void) { return (Value){.type = VAL_NONE}; }

void val_incref(Value *v) {
    if (v->type == VAL_STR) v->as.str->refcount++;
    else if (v->type == VAL_LIST) v->as.list->refcount++;
    else if (v->type == VAL_FUNC) v->as.fn->refcount++;
    else if (v->type == VAL_MAP) v->as.map->refcount++;
}

void val_decref(Value *v) {
    if (v->type == VAL_STR) {
        if (--v->as.str->refcount <= 0) free(v->as.str);
    } else if (v->type == VAL_LIST) {
        SansList *l = v->as.list;
        if (--l->refcount <= 0) {
            for (size_t i = 0; i < l->count; i++)
                val_decref(&l->items[i]);
            free(l->items);
            free(l);
        }
    } else if (v->type == VAL_MAP) {
        SansMap *m = v->as.map;
        if (--m->refcount <= 0) {
            for (size_t i = 0; i < m->count; i++) {
                val_decref(&m->keys[i]);
                val_decref(&m->vals[i]);
            }
            free(m->keys);
            free(m->vals);
            free(m->index);
            free(m);
        }
    } else if (v->type == VAL_FUNC) {
        SansFunc *f = v->as.fn;
        if (--f->refcount <= 0) {
            for (uint16_t i = 0; i < f->ncap; i++)
                val_decref(&f->caps[i]);
            free(f);
        }
    }
    v->type = VAL_NONE;
}

bool val_equal(Value *a, Value *b) {
    if (a->type != b->type) return false;
    switch (a->type) {
    case VAL_INT:  return a->as.i == b->as.i;
    case VAL_DEC:  return a->as.d == b->as.d;
    case VAL_BOOL: return a->as.b == b->as.b;
    case VAL_STR:  return a->as.str->len == b->as.str->len &&
                          memcmp(a->as.str->data, b->as.str->data, a->as.str->len) == 0;
    case VAL_LIST: {
        SansList *x = a->as.list, *y = b->as.list;
        if (x == y) return true;
        if (x->count != y->count) return false;
        for (size_t i = 0; i < x->count; i++)
            if (!val_equal(&x->items[i], &y->items[i])) return false;
        return true;
    }
    case VAL_MAP: {
        SansMap *x = a->as.map, *y = b->as.map;
        if (x == y) return true;
        if (x->count != y->count) return false;
        for (size_t i = 0; i < x->count; i++) {
            long j = sans_map_find(y, &x->keys[i]);
            if (j < 0 || !val_equal(&x->vals[i], &y->vals[j])) return false;
        }
        return true;
    }
    case VAL_FUNC: return a->as.fn == b->as.fn;
    case VAL_NONE: return true;
    }
    return false;
}

const char *val_type_name(ValType t) {
    switch (t) {
    case VAL_INT:  return "पूर्णाङ्कः";
    case VAL_DEC:  return "दशमलवः";
    case VAL_BOOL: return "सत्यता";
    case VAL_STR:  return "पाठः";
    case VAL_LIST: return "सूची";
    case VAL_FUNC: return "क्रिया";
    case VAL_MAP:  return "कोशः";
    case VAL_NONE: return "शून्यम्";
    }
    return "?";
}
