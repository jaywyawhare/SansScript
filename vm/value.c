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

Value val_int(int64_t v) { return (Value){.type = VAL_INT, .as.i = v}; }
Value val_bool(bool v) { return (Value){.type = VAL_BOOL, .as.b = v}; }
Value val_str(const char *data, size_t len) { return (Value){.type = VAL_STR, .as.str = sans_str_new(data, len)}; }
Value val_str_take(SansStr *s) { return (Value){.type = VAL_STR, .as.str = s}; }
Value val_list_take(SansList *l) { return (Value){.type = VAL_LIST, .as.list = l}; }
Value val_none(void) { return (Value){.type = VAL_NONE}; }

void val_incref(Value *v) {
    if (v->type == VAL_STR) v->as.str->refcount++;
    else if (v->type == VAL_LIST) v->as.list->refcount++;
    else if (v->type == VAL_FUNC) v->as.fn->refcount++;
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

bool val_truthy(Value *v) {
    switch (v->type) {
    case VAL_INT:  return v->as.i != 0;
    case VAL_BOOL: return v->as.b;
    case VAL_STR:  return v->as.str->len > 0;
    case VAL_LIST: return v->as.list->count > 0;
    case VAL_FUNC: return true;
    case VAL_NONE: return false;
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
    case VAL_LIST: {
        SansList *x = a->as.list, *y = b->as.list;
        if (x == y) return true;
        if (x->count != y->count) return false;
        for (size_t i = 0; i < x->count; i++)
            if (!val_equal(&x->items[i], &y->items[i])) return false;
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
    case VAL_BOOL: return "सत्यता";
    case VAL_STR:  return "पाठः";
    case VAL_LIST: return "सूची";
    case VAL_FUNC: return "क्रिया";
    case VAL_NONE: return "शून्यम्";
    }
    return "?";
}
