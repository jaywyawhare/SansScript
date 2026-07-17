/* SansScript v2 VM — Value implementation */
#include "value.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* ── UTF-8 helpers ── */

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

/* ── String ── */

SansStr *sans_str_new(const char *data, size_t len) {
    SansStr *s = malloc(sizeof(SansStr) + len + 1);
    s->refcount = 1;
    s->len = len;
    s->char_len = sans_str_charlen(data, len);
    memcpy(s->data, data, len);
    s->data[len] = '\0';
    return s;
}

SansStr *sans_str_concat(SansStr *a, SansStr *b) {
    size_t total = a->len + b->len;
    SansStr *s = malloc(sizeof(SansStr) + total + 1);
    s->refcount = 1;
    s->len = total;
    memcpy(s->data, a->data, a->len);
    memcpy(s->data + a->len, b->data, b->len);
    s->data[total] = '\0';
    s->char_len = a->char_len + b->char_len;
    return s;
}

/* ── List ── */

SansList *sans_list_new(void) {
    SansList *l = malloc(sizeof(SansList));
    l->refcount = 1;
    l->count = 0;
    l->capacity = 8;
    l->items = malloc(sizeof(Value) * l->capacity);
    return l;
}

void sans_list_append(SansList *list, Value v) {
    if (list->count >= list->capacity) {
        list->capacity *= 2;
        list->items = realloc(list->items, sizeof(Value) * list->capacity);
    }
    val_incref(&v);
    list->items[list->count++] = v;
}

/* Append taking ownership of v (no incref). Use for freshly-constructed
 * temporaries, e.g. sans_list_append_owned(l, val_str(...)); this avoids the
 * leak of appending a refcount-1 temporary that the caller never decrefs. */
void sans_list_append_owned(SansList *list, Value v) {
    if (list->count >= list->capacity) {
        list->capacity *= 2;
        list->items = realloc(list->items, sizeof(Value) * list->capacity);
    }
    list->items[list->count++] = v;
}

extern long op_count;
extern void dump_trace(void);
Value sans_list_get(SansList *list, size_t idx) {
    if (idx >= list->count) {
        fprintf(stderr, "LIST_GET OOB: idx=%zu count=%zu op#%ld\n", idx, list->count, op_count);
        fflush(stderr);
        dump_trace();
        fflush(stderr);
        exit(1);
    }
    Value v = list->items[idx];
    val_incref(&v);
    return v;
}

void sans_list_set(SansList *list, size_t idx, Value v) {
    if (idx >= list->count) {
        fprintf(stderr, "LIST_SET OOB: idx=%zu count=%zu op#%ld\n", idx, list->count, op_count);
        dump_trace();
        fflush(stderr);
        exit(1);
    }
    val_decref(&list->items[idx]);
    val_incref(&v);
    list->items[idx] = v;
}

/* ── Constructors ── */

Value val_int(int64_t v) { return (Value){.type = VAL_INT, .as.i = v}; }
Value val_bool(bool v) { return (Value){.type = VAL_BOOL, .as.b = v}; }

Value val_str(const char *data, size_t len) {
    return (Value){.type = VAL_STR, .as.str = sans_str_new(data, len)};
}

Value val_str_take(SansStr *s) {
    return (Value){.type = VAL_STR, .as.str = s};
}

Value val_list_new(void) {
    return (Value){.type = VAL_LIST, .as.list = sans_list_new()};
}

Value val_func(uint32_t idx) { return (Value){.type = VAL_FUNC, .as.func_idx = idx}; }
Value val_none(void) { return (Value){.type = VAL_NONE}; }

/* ── Refcounting ── */

void val_incref(Value *v) {
    if (v->type == VAL_STR) v->as.str->refcount++;
    else if (v->type == VAL_LIST) v->as.list->refcount++;
}

extern long op_count;
extern void dump_trace(void);
void val_decref(Value *v) {
    if (v->type == VAL_STR) {
        if (v->as.str->refcount <= 0) {
            fprintf(stderr, "DOUBLE-FREE at op#%ld: ptr=%p refcount=%d\n",
                    op_count, (void*)v->as.str, v->as.str->refcount);
            dump_trace();
            abort();
        }
        if (--v->as.str->refcount <= 0) {
            free(v->as.str);
        }
    } else if (v->type == VAL_LIST) {
        SansList *l = v->as.list;
        if (--l->refcount <= 0) {
            for (size_t i = 0; i < l->count; i++)
                val_decref(&l->items[i]);
            free(l->items);
            free(l);
        }
    }
}

/* ── Utility ── */

bool val_truthy(Value *v) {
    switch (v->type) {
    case VAL_INT:  return v->as.i != 0;
    case VAL_BOOL: return v->as.b;
    case VAL_STR:  return v->as.str->len > 0;
    case VAL_LIST: return v->as.list->count > 0;
    case VAL_NONE: return false;
    case VAL_FUNC: return true;
    }
    return false;
}

bool val_equal(Value *a, Value *b) {
    if (a->type != b->type) return false;
    switch (a->type) {
    case VAL_INT:  return a->as.i == b->as.i;
    case VAL_BOOL: return a->as.b == b->as.b;
    case VAL_STR:  return a->as.str->len == b->as.str->len &&
                          memcmp(a->as.str->data, b->as.str->data, a->as.str->len) == 0;
    case VAL_NONE: return true;
    default: return false;
    }
}

void val_print(Value *v) {
    switch (v->type) {
    case VAL_INT:
        printf("%ld\n", (long)v->as.i);
        break;
    case VAL_BOOL:
        printf("%s\n", v->as.b ? "सत्य" : "असत्य");
        break;
    case VAL_STR:
        printf("%.*s\n", (int)v->as.str->len, v->as.str->data);
        break;
    case VAL_LIST: {
        printf("[");
        SansList *l = v->as.list;
        for (size_t i = 0; i < l->count; i++) {
            if (i > 0) printf(", ");
            Value *item = &l->items[i];
            if (item->type == VAL_STR)
                printf("%.*s", (int)item->as.str->len, item->as.str->data);
            else if (item->type == VAL_INT)
                printf("%ld", (long)item->as.i);
            else if (item->type == VAL_BOOL)
                printf("%s", item->as.b ? "सत्य" : "असत्य");
        }
        printf("]\n");
        break;
    }
    case VAL_FUNC:
        printf("<क्रिया #%u>\n", v->as.func_idx);
        break;
    case VAL_NONE:
        printf("शून्य\n");
        break;
    }
}

char *val_to_cstr(Value *v) {
    char buf[64];
    switch (v->type) {
    case VAL_INT:
        snprintf(buf, sizeof(buf), "%ld", (long)v->as.i);
        return strdup(buf);
    case VAL_BOOL:
        return strdup(v->as.b ? "सत्य" : "असत्य");
    case VAL_STR: {
        char *s = malloc(v->as.str->len + 1);
        memcpy(s, v->as.str->data, v->as.str->len);
        s[v->as.str->len] = '\0';
        return s;
    }
    default:
        return strdup("?");
    }
}
