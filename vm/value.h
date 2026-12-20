/* SansScript VM — Value type system with refcounting */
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
    VAL_FUNC,
    VAL_NONE,   /* only ever an unset global slot */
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

typedef struct SansFunc SansFunc;

typedef struct Value {
    ValType type;
    union {
        int64_t i;
        bool b;
        SansStr *str;
        SansList *list;
        SansFunc *fn;
    } as;
} Value;

/* A function value: a function-table entry plus the values it captured. */
struct SansFunc {
    int refcount;
    uint32_t func_idx;
    uint16_t ncap;
    Value caps[];
};

Value val_int(int64_t v);
Value val_bool(bool v);
Value val_str(const char *data, size_t len);
Value val_str_take(SansStr *s);
Value val_list_take(SansList *l);
Value val_none(void);
SansFunc *sans_func_new(uint32_t func_idx, uint16_t ncap);

void val_incref(Value *v);
void val_decref(Value *v);

SansStr *sans_str_new(const char *data, size_t len);
size_t sans_str_charlen(const char *data, size_t byte_len);

SansList *sans_list_new(void);
void sans_list_append(SansList *list, Value v);
void sans_list_append_owned(SansList *list, Value v);

bool val_truthy(Value *v);
bool val_equal(Value *a, Value *b);
const char *val_type_name(ValType t);

#endif
