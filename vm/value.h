/* SansScript v2 VM — Value type system with refcounting */
#ifndef VALUE_H
#define VALUE_H

#include <stdint.h>
#include <stddef.h>
#include <stdbool.h>

typedef enum {
    VAL_INT,
    VAL_BOOL,
    VAL_STR,
    VAL_LIST,
    VAL_FUNC,   /* function index */
    VAL_NONE,
} ValType;

typedef struct SansStr {
    int refcount;
    size_t len;       /* byte length */
    size_t char_len;  /* UTF-8 character count */
    char data[];      /* flexible array */
} SansStr;

typedef struct SansList {
    int refcount;
    size_t count;
    size_t capacity;
    struct Value *items;
} SansList;

typedef struct Value {
    ValType type;
    union {
        int64_t i;
        bool b;
        SansStr *str;
        SansList *list;
        uint32_t func_idx;
    } as;
} Value;

/* Constructors */
Value val_int(int64_t v);
Value val_bool(bool v);
Value val_str(const char *data, size_t len);
Value val_str_take(SansStr *s);
Value val_list_new(void);
Value val_func(uint32_t idx);
Value val_none(void);

/* Refcounting */
void val_incref(Value *v);
void val_decref(Value *v);

/* String operations */
SansStr *sans_str_new(const char *data, size_t len);
SansStr *sans_str_concat(SansStr *a, SansStr *b);
size_t sans_str_charlen(const char *data, size_t byte_len);

/* List operations */
SansList *sans_list_new(void);
void sans_list_append(SansList *list, Value v);
void sans_list_append_owned(SansList *list, Value v);
Value sans_list_get(SansList *list, size_t idx);
void sans_list_set(SansList *list, size_t idx, Value v);

/* Utility */
bool val_truthy(Value *v);
bool val_equal(Value *a, Value *b);
void val_print(Value *v);
char *val_to_cstr(Value *v);  /* caller must free */

#endif
