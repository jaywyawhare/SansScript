/*
 * SansScript Interpreter in C
 * Line-based interpreter for the SansScript language (Devanagari-based).
 * Supports: integers, strings, lists, booleans, functions, recursion.
 * Memory management: reference counting for strings and lists.
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <stdbool.h>
#include <unistd.h>

/* ====================================================================
 * Section 1: Types and Memory
 * ==================================================================== */

typedef enum { VAL_INT, VAL_STR, VAL_LIST, VAL_BOOL, VAL_NONE } ValType;

typedef struct {
    uint32_t refcount;
    uint64_t len;
    uint64_t cap;
    char data[];
} RcString;

typedef struct Value Value;
typedef struct List List;

struct Value {
    ValType type;
    union {
        int64_t num;
        RcString *str;
        List *list;
    };
};

struct List {
    uint32_t refcount;
    uint64_t cap;
    uint64_t len;
    Value *data;
};

static Value VAL_NONE_VAL = { .type = VAL_NONE, .num = 0 };

static void val_incref(Value v);
static void val_decref(Value v);

static RcString *rcstr_new(const char *data, uint64_t len) {
    uint64_t cap = len < 32 ? 32 : len;
    RcString *s = malloc(sizeof(RcString) + cap + 1);
    if (!s) { fprintf(stderr, "OOM\n"); exit(1); }
    s->refcount = 1;
    s->len = len;
    s->cap = cap;
    memcpy(s->data, data, len);
    s->data[len] = '\0';
    return s;
}

static RcString *rcstr_empty(void) {
    return rcstr_new("", 0);
}

static Value make_int(int64_t n) {
    Value v;
    v.type = VAL_INT;
    v.num = n;
    return v;
}

static Value make_str(RcString *s) {
    Value v;
    v.type = VAL_STR;
    v.str = s;
    return v;
}

static List *list_new(void) {
    List *l = malloc(sizeof(List));
    if (!l) { fprintf(stderr, "OOM\n"); exit(1); }
    l->refcount = 1;
    l->cap = 8;
    l->len = 0;
    l->data = malloc(sizeof(Value) * l->cap);
    if (!l->data) { fprintf(stderr, "OOM\n"); exit(1); }
    return l;
}

static Value make_list(List *l) {
    Value v;
    v.type = VAL_LIST;
    v.list = l;
    return v;
}

static void list_append(List *l, Value v) {
    if (l->len >= l->cap) {
        l->cap *= 2;
        l->data = realloc(l->data, sizeof(Value) * l->cap);
        if (!l->data) { fprintf(stderr, "OOM\n"); exit(1); }
    }
    val_incref(v);
    l->data[l->len++] = v;
}

static Value list_get(List *l, int64_t idx) {
    if (idx < 0 || (uint64_t)idx >= l->len) return VAL_NONE_VAL;
    val_incref(l->data[idx]);
    return l->data[idx];
}

static void list_set(List *l, int64_t idx, Value v) {
    if (idx < 0 || (uint64_t)idx >= l->len) return;
    val_incref(v);
    val_decref(l->data[idx]);
    l->data[idx] = v;
}

static void val_incref(Value v) {
    if (v.type == VAL_STR && v.str) v.str->refcount++;
    else if (v.type == VAL_LIST && v.list) v.list->refcount++;
}

static void val_decref(Value v) {
    if (v.type == VAL_STR && v.str) {
        if (--v.str->refcount == 0) {
            free(v.str);
        }
    } else if (v.type == VAL_LIST && v.list) {
        if (--v.list->refcount == 0) {
            for (uint64_t i = 0; i < v.list->len; i++) {
                val_decref(v.list->data[i]);
            }
            free(v.list->data);
            free(v.list);
        }
    }
}

/* Is value truthy? */
static bool val_truthy(Value v) {
    switch (v.type) {
        case VAL_INT: return v.num != 0;
        case VAL_BOOL: return v.num != 0;
        case VAL_STR: return v.str && v.str->len > 0;
        case VAL_LIST: return v.list && v.list->len > 0;
        case VAL_NONE: return false;
    }
    return false;
}

/* Convert value to int64 */
static int64_t val_to_int(Value v) {
    switch (v.type) {
        case VAL_INT: return v.num;
        case VAL_BOOL: return v.num;
        case VAL_STR: return 0;
        case VAL_LIST: return 0;
        case VAL_NONE: return 0;
    }
    return 0;
}

/* String concatenation */
static RcString *rcstr_concat(RcString *a, RcString *b) {
    uint64_t newlen = a->len + b->len;
    RcString *s = malloc(sizeof(RcString) + newlen + 1);
    if (!s) { fprintf(stderr, "OOM\n"); exit(1); }
    s->refcount = 1;
    s->len = newlen;
    s->cap = newlen;
    memcpy(s->data, a->data, a->len);
    memcpy(s->data + a->len, b->data, b->len);
    s->data[newlen] = '\0';
    return s;
}

/* String equality */
static bool rcstr_eq(RcString *a, RcString *b) {
    if (a->len != b->len) return false;
    return memcmp(a->data, b->data, a->len) == 0;
}

/* Value to string representation */
static RcString *val_to_str(Value v) {
    if (v.type == VAL_STR) {
        v.str->refcount++;
        return v.str;
    }
    char buf[32];
    int n = snprintf(buf, sizeof(buf), "%ld", val_to_int(v));
    return rcstr_new(buf, n);
}

/* ====================================================================
 * Section 2: UTF-8 helpers
 * ==================================================================== */

/* Count UTF-8 characters in a byte string */
static uint64_t utf8_charcount(const char *s, uint64_t byte_len) {
    uint64_t count = 0;
    uint64_t i = 0;
    while (i < byte_len) {
        unsigned char c = (unsigned char)s[i];
        if (c < 0x80) i += 1;
        else if ((c & 0xE0) == 0xC0) i += 2;
        else if ((c & 0xF0) == 0xE0) i += 3;
        else if ((c & 0xF8) == 0xF0) i += 4;
        else i += 1;
        count++;
    }
    return count;
}

/* Convert character offset to byte offset */
static uint64_t utf8_char_to_byte(const char *s, uint64_t byte_len, int64_t char_idx) {
    if (char_idx <= 0) return 0;
    uint64_t byte_off = 0;
    int64_t chars = 0;
    while (byte_off < byte_len && chars < char_idx) {
        unsigned char c = (unsigned char)s[byte_off];
        if (c < 0x80) byte_off += 1;
        else if ((c & 0xE0) == 0xC0) byte_off += 2;
        else if ((c & 0xF0) == 0xE0) byte_off += 3;
        else if ((c & 0xF8) == 0xF0) byte_off += 4;
        else byte_off += 1;
        chars++;
    }
    return byte_off;
}

/* Substring by character indices (start inclusive, end exclusive) */
static RcString *rcstr_substr_chars(RcString *s, int64_t char_start, int64_t char_end) {
    if (char_start < 0) char_start = 0;
    if (char_end < char_start) char_end = char_start;
    uint64_t byte_start = utf8_char_to_byte(s->data, s->len, char_start);
    uint64_t byte_end = utf8_char_to_byte(s->data, s->len, char_end);
    if (byte_start > s->len) byte_start = s->len;
    if (byte_end > s->len) byte_end = s->len;
    return rcstr_new(s->data + byte_start, byte_end - byte_start);
}

/* Find substring, return character offset or -1 */
static int64_t rcstr_find_chars(RcString *haystack, RcString *needle) {
    if (needle->len == 0) return 0;
    if (needle->len > haystack->len) return -1;
    char *p = memmem(haystack->data, haystack->len, needle->data, needle->len);
    if (!p) return -1;
    /* Convert byte offset to character offset */
    uint64_t byte_off = p - haystack->data;
    return utf8_charcount(haystack->data, byte_off);
}

/* Decode one UTF-8 codepoint, return bytes consumed */
static int utf8_decode(const char *s, uint64_t len, uint32_t *cp) {
    if (len == 0) { *cp = 0; return 0; }
    unsigned char c = (unsigned char)s[0];
    if (c < 0x80) { *cp = c; return 1; }
    if ((c & 0xE0) == 0xC0 && len >= 2) {
        *cp = ((c & 0x1F) << 6) | (s[1] & 0x3F);
        return 2;
    }
    if ((c & 0xF0) == 0xE0 && len >= 3) {
        *cp = ((c & 0x0F) << 12) | ((s[1] & 0x3F) << 6) | (s[2] & 0x3F);
        return 3;
    }
    if ((c & 0xF8) == 0xF0 && len >= 4) {
        *cp = ((c & 0x07) << 18) | ((s[1] & 0x3F) << 12) | ((s[2] & 0x3F) << 6) | (s[3] & 0x3F);
        return 4;
    }
    *cp = c;
    return 1;
}

/* Encode one UTF-8 codepoint, return bytes written */
static int utf8_encode(uint32_t cp, char *buf) {
    if (cp < 0x80) { buf[0] = cp; return 1; }
    if (cp < 0x800) { buf[0] = 0xC0 | (cp >> 6); buf[1] = 0x80 | (cp & 0x3F); return 2; }
    if (cp < 0x10000) { buf[0] = 0xE0 | (cp >> 12); buf[1] = 0x80 | ((cp >> 6) & 0x3F); buf[2] = 0x80 | (cp & 0x3F); return 3; }
    buf[0] = 0xF0 | (cp >> 18); buf[1] = 0x80 | ((cp >> 12) & 0x3F); buf[2] = 0x80 | ((cp >> 6) & 0x3F); buf[3] = 0x80 | (cp & 0x3F); return 4;
}

/* ====================================================================
 * Section 3: Variable Scope (Hash Map)
 * ==================================================================== */

#define SCOPE_BUCKETS 256

typedef struct VarEntry {
    char *name;
    uint32_t name_len;
    Value val;
    struct VarEntry *next;
} VarEntry;

typedef struct Scope {
    VarEntry *buckets[SCOPE_BUCKETS];
    struct Scope *parent;  /* for global scope lookup */
} Scope;

static uint32_t hash_name(const char *name, uint32_t len) {
    uint32_t h = 5381;
    for (uint32_t i = 0; i < len; i++) h = h * 33 + (unsigned char)name[i];
    return h & (SCOPE_BUCKETS - 1);
}

static Scope *scope_new(Scope *parent) {
    Scope *s = calloc(1, sizeof(Scope));
    if (!s) { fprintf(stderr, "OOM\n"); exit(1); }
    s->parent = parent;
    return s;
}

static VarEntry *scope_find_local(Scope *s, const char *name, uint32_t len) {
    uint32_t h = hash_name(name, len);
    for (VarEntry *e = s->buckets[h]; e; e = e->next) {
        if (e->name_len == len && memcmp(e->name, name, len) == 0) return e;
    }
    return NULL;
}

static VarEntry *scope_find(Scope *s, const char *name, uint32_t len) {
    VarEntry *e = scope_find_local(s, name, len);
    if (e) return e;
    if (s->parent) return scope_find(s->parent, name, len);
    return NULL;
}

static Value scope_get(Scope *s, const char *name, uint32_t len) {
    VarEntry *e = scope_find(s, name, len);
    if (e) {
        val_incref(e->val);
        return e->val;
    }
    return make_int(0);
}

static void scope_set(Scope *s, const char *name, uint32_t len, Value val) {
    /* Check local first, then parent */
    VarEntry *e = scope_find_local(s, name, len);
    if (e) {
        val_incref(val);
        val_decref(e->val);
        e->val = val;
        return;
    }
    /* Check parent (for assignment to existing vars in enclosing scope) */
    if (s->parent) {
        e = scope_find(s->parent, name, len);
        if (e) {
            val_incref(val);
            val_decref(e->val);
            e->val = val;
            return;
        }
    }
    /* New local variable */
    uint32_t h = hash_name(name, len);
    e = malloc(sizeof(VarEntry));
    if (!e) { fprintf(stderr, "OOM\n"); exit(1); }
    e->name = malloc(len + 1);
    memcpy(e->name, name, len);
    e->name[len] = '\0';
    e->name_len = len;
    val_incref(val);
    e->val = val;
    e->next = s->buckets[h];
    s->buckets[h] = e;
}

static void scope_set_local(Scope *s, const char *name, uint32_t len, Value val) {
    VarEntry *e = scope_find_local(s, name, len);
    if (e) {
        val_incref(val);
        val_decref(e->val);
        e->val = val;
        return;
    }
    uint32_t h = hash_name(name, len);
    e = malloc(sizeof(VarEntry));
    if (!e) { fprintf(stderr, "OOM\n"); exit(1); }
    e->name = malloc(len + 1);
    memcpy(e->name, name, len);
    e->name[len] = '\0';
    e->name_len = len;
    val_incref(val);
    e->val = val;
    e->next = s->buckets[h];
    s->buckets[h] = e;
}

static void scope_free(Scope *s) {
    for (int i = 0; i < SCOPE_BUCKETS; i++) {
        VarEntry *e = s->buckets[i];
        while (e) {
            VarEntry *next = e->next;
            val_decref(e->val);
            free(e->name);
            free(e);
            e = next;
        }
    }
    free(s);
}

/* ====================================================================
 * Section 4: Function Table
 * ==================================================================== */

typedef struct {
    char *name;
    uint32_t name_len;
    /* Parameter names (list of strings) */
    char **params;
    uint32_t *param_lens;
    int param_count;
    /* Body lines: indices into the global lines array */
    int body_start;  /* first line of body in global lines */
    int body_end;    /* one past last line of body */
    int body_indent; /* indentation level of the body */
} FuncDef;

#define MAX_FUNCS 4096
static FuncDef funcs[MAX_FUNCS];
static int func_count = 0;

static int func_find(const char *name, uint32_t len) {
    /* Search from end so later defs override earlier ones */
    for (int i = func_count - 1; i >= 0; i--) {
        if (funcs[i].name_len == len && memcmp(funcs[i].name, name, len) == 0)
            return i;
    }
    return -1;
}

static void func_register(const char *name, uint32_t name_len,
                          char **params, uint32_t *param_lens, int param_count,
                          int body_start, int body_end, int body_indent) {
    if (func_count >= MAX_FUNCS) {
        fprintf(stderr, "Too many functions\n");
        exit(1);
    }
    /* Check if function already exists (redefine) */
    int existing = func_find(name, name_len);
    FuncDef *f;
    if (existing >= 0) {
        f = &funcs[existing];
        /* Free old params */
        for (int i = 0; i < f->param_count; i++) free(f->params[i]);
        free(f->params);
        free(f->param_lens);
    } else {
        f = &funcs[func_count++];
        f->name = malloc(name_len + 1);
        memcpy(f->name, name, name_len);
        f->name[name_len] = '\0';
        f->name_len = name_len;
    }
    f->params = params;
    f->param_lens = param_lens;
    f->param_count = param_count;
    f->body_start = body_start;
    f->body_end = body_end;
    f->body_indent = body_indent;
}

/* ====================================================================
 * Section 5: Line storage
 * ==================================================================== */

typedef struct {
    char *text;       /* trimmed line content */
    uint32_t text_len;
    int indent;       /* byte-counted indentation (spaces; tab=4) */
    int lineno;       /* 1-based line number */
} Line;

#define MAX_LINES 100000
static Line lines[MAX_LINES];
static int line_count = 0;

/* ====================================================================
 * Section 6: Devanagari keyword matching
 * ==================================================================== */

/* UTF-8 encoded keyword strings */
static const char KW_YADI[]       = "\xe0\xa4\xaf\xe0\xa4\xa6\xe0\xa4\xbf";  /* यदि */
static const char KW_ATHWA_YADI[] = "\xe0\xa4\x85\xe0\xa4\xa5\xe0\xa4\xb5\xe0\xa4\xbe_\xe0\xa4\xaf\xe0\xa4\xa6\xe0\xa4\xbf"; /* अथवा_यदि */
static const char KW_ANYATHA[]    = "\xe0\xa4\x85\xe0\xa4\xa8\xe0\xa5\x8d\xe0\xa4\xaf\xe0\xa4\xa5\xe0\xa4\xbe"; /* अन्यथा */
static const char KW_YAVAT[]      = "\xe0\xa4\xaf\xe0\xa4\xbe\xe0\xa4\xb5\xe0\xa4\xa4\xe0\xa5\x8d"; /* यावत् */
static const char KW_KARYAM[]     = "\xe0\xa4\x95\xe0\xa4\xbe\xe0\xa4\xb0\xe0\xa5\x8d\xe0\xa4\xaf\xe0\xa4\xae\xe0\xa5\x8d"; /* कार्यम् */
static const char KW_PRATIDADATI[]= "\xe0\xa4\xaa\xe0\xa5\x8d\xe0\xa4\xb0\xe0\xa4\xa4\xe0\xa4\xbf\xe0\xa4\xa6\xe0\xa4\xa6\xe0\xa4\xbe\xe0\xa4\xa4\xe0\xa4\xbf"; /* प्रतिददाति */
static const char KW_VIRAM[]      = "\xe0\xa4\xb5\xe0\xa4\xbf\xe0\xa4\xb0\xe0\xa4\xae"; /* विरम */
static const char KW_ANUVARTAY[]  = "\xe0\xa4\x85\xe0\xa4\xa8\xe0\xa5\x81\xe0\xa4\xb5\xe0\xa4\xb0\xe0\xa5\x8d\xe0\xa4\xa4\xe0\xa4\xaf"; /* अनुवर्तय */
static const char KW_NIRGAM[]     = "\xe0\xa4\xa8\xe0\xa4\xbf\xe0\xa4\xb0\xe0\xa5\x8d\xe0\xa4\x97\xe0\xa4\xae"; /* निर्गम */

/* Boolean literals */
static const char KW_SATYAM[]     = "\xe0\xa4\xb8\xe0\xa4\xa4\xe0\xa5\x8d\xe0\xa4\xaf\xe0\xa4\xae\xe0\xa5\x8d"; /* सत्यम् */
static const char KW_ASATYAM[]    = "\xe0\xa4\x85\xe0\xa4\xb8\xe0\xa4\xa4\xe0\xa5\x8d\xe0\xa4\xaf\xe0\xa4\xae\xe0\xa5\x8d"; /* असत्यम् */

/* Logical operators */
static const char KW_CHA[]        = "\xe0\xa4\x9a"; /* च */
static const char KW_VA[]         = "\xe0\xa4\xb5\xe0\xa4\xbe"; /* वा */
static const char KW_NA[]         = "\xe0\xa4\xa8"; /* न */

/* Built-in function names */
static const char BF_MUDRAY[]     = "\xe0\xa4\xae\xe0\xa5\x81\xe0\xa4\xa6\xe0\xa5\x8d\xe0\xa4\xb0\xe0\xa4\xaf"; /* मुद्रय */
static const char BF_NIRGAM[]     = "\xe0\xa4\xa8\xe0\xa4\xbf\xe0\xa4\xb0\xe0\xa5\x8d\xe0\xa4\x97\xe0\xa4\xae"; /* निर्गम */
static const char BF_DIRGHATA[]   = "\xe0\xa4\xa6\xe0\xa5\x80\xe0\xa4\xb0\xe0\xa5\x8d\xe0\xa4\x98\xe0\xa4\xa4\xe0\xa4\xbe"; /* दीर्घता */
static const char BF_YOJAY[]      = "\xe0\xa4\xaf\xe0\xa5\x8b\xe0\xa4\x9c\xe0\xa4\xaf"; /* योजय */
static const char BF_UPPATHA[]    = "\xe0\xa4\x89\xe0\xa4\xaa\xe0\xa4\xaa\xe0\xa4\xbe\xe0\xa4\xa0"; /* उपपाठ */
static const char BF_ANVESHAY[]   = "\xe0\xa4\x85\xe0\xa4\xa8\xe0\xa5\x8d\xe0\xa4\xb5\xe0\xa5\x87\xe0\xa4\xb7\xe0\xa4\xaf"; /* अन्वेषय */
static const char BF_VARNANK[]    = "\xe0\xa4\xb5\xe0\xa4\xb0\xe0\xa5\x8d\xe0\xa4\xa3\xe0\xa4\xbe\xe0\xa4\x99\xe0\xa5\x8d\xe0\xa4\x95"; /* वर्णाङ्क */
static const char BF_ANKAVARNA[]  = "\xe0\xa4\x85\xe0\xa4\x82\xe0\xa4\x95\xe0\xa4\xb5\xe0\xa4\xb0\xe0\xa5\x8d\xe0\xa4\xa3"; /* अंकवर्ण */
static const char BF_PATHYA[]     = "\xe0\xa4\xaa\xe0\xa4\xbe\xe0\xa4\xa0\xe0\xa5\x8d\xe0\xa4\xaf"; /* पाठ्य */
static const char BF_PURNANK[]    = "\xe0\xa4\xaa\xe0\xa5\x82\xe0\xa4\xb0\xe0\xa5\x8d\xe0\xa4\xa3\xe0\xa4\xbe\xe0\xa4\x99\xe0\xa5\x8d\xe0\xa4\x95"; /* पूर्णाङ्क */
static const char BF_PURNANK_PATH_SE[] = "\xe0\xa4\xaa\xe0\xa5\x82\xe0\xa4\xb0\xe0\xa5\x8d\xe0\xa4\xa3\xe0\xa4\xbe\xe0\xa4\x99\xe0\xa5\x8d\xe0\xa4\x95_\xe0\xa4\xaa\xe0\xa4\xbe\xe0\xa4\xa0_\xe0\xa4\xb8\xe0\xa5\x87"; /* पूर्णाङ्क_पाठ_से */
static const char BF_VIBHAJ[]     = "\xe0\xa4\xb5\xe0\xa4\xbf\xe0\xa4\xad\xe0\xa4\x9c"; /* विभज */
static const char BF_SANCHIKA_PATH[] = "\xe0\xa4\xb8\xe0\xa4\x9e\xe0\xa5\x8d\xe0\xa4\x9a\xe0\xa4\xbf\xe0\xa4\x95\xe0\xa4\xbe_\xe0\xa4\xaa\xe0\xa4\xa0"; /* सञ्चिका_पठ */

/* Helper: starts with prefix */
static bool starts_with(const char *s, uint32_t slen, const char *prefix) {
    uint32_t plen = strlen(prefix);
    if (slen < plen) return false;
    return memcmp(s, prefix, plen) == 0;
}

/* Helper: ends with suffix */
static bool ends_with(const char *s, uint32_t slen, const char *suffix) {
    uint32_t suflen = strlen(suffix);
    if (slen < suflen) return false;
    return memcmp(s + slen - suflen, suffix, suflen) == 0;
}

/* Check if this is the start of an identifier character */
static bool is_ident_start_at(const char *s, uint64_t len, uint64_t pos) {
    if (pos >= len) return false;
    unsigned char c = (unsigned char)s[pos];
    if (c == '_') return true;
    /* Devanagari U+0900-U+097F: 0xE0 0xA4 0x80 to 0xE0 0xA5 0xBF */
    if (c == 0xE0 && pos + 2 < len) {
        unsigned char c1 = (unsigned char)s[pos+1];
        if (c1 >= 0xA4 && c1 <= 0xA5) return true;
    }
    /* ASCII letters for internal use (compiler.san uses them for hex etc) */
    if ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z')) return true;
    return false;
}

/* Check if this is part of an identifier (start char or digit) */
static bool is_ident_part_at(const char *s, uint64_t len, uint64_t pos) {
    if (pos >= len) return false;
    if (is_ident_start_at(s, len, pos)) return true;
    unsigned char c = (unsigned char)s[pos];
    /* ASCII digits */
    if (c >= '0' && c <= '9') return true;
    /* Devanagari digits U+0966-U+096F: 0xE0 0xA5 0xA6-0xAF */
    if (c == 0xE0 && pos + 2 < len) {
        unsigned char c1 = (unsigned char)s[pos+1];
        unsigned char c2 = (unsigned char)s[pos+2];
        if (c1 == 0xA5 && c2 >= 0xA6 && c2 <= 0xAF) return true;
    }
    return false;
}

/* Get UTF-8 byte length of the character at position */
static int utf8_char_len(const char *s, uint64_t len, uint64_t pos) {
    if (pos >= len) return 0;
    unsigned char c = (unsigned char)s[pos];
    if (c < 0x80) return 1;
    if ((c & 0xE0) == 0xC0) return 2;
    if ((c & 0xF0) == 0xE0) return 3;
    if ((c & 0xF8) == 0xF0) return 4;
    return 1;
}

/* ====================================================================
 * Section 7: Expression Parser (recursive descent)
 * ==================================================================== */

/* Forward declarations */
typedef enum { EXEC_NORMAL, EXEC_RETURN, EXEC_BREAK, EXEC_CONTINUE, EXEC_EXIT } ExecResult;
typedef struct {
    ExecResult type;
    Value val;
} StmtResult;

static Value eval_expr(const char *expr, uint32_t len, Scope *scope);
static StmtResult exec_block(int start, int end, int base_indent, Scope *scope);

/* Parse context for recursive descent */
typedef struct {
    const char *src;
    uint32_t len;
    uint32_t pos;
    Scope *scope;
} ParseCtx;

static void skip_spaces(ParseCtx *ctx) {
    while (ctx->pos < ctx->len) {
        char c = ctx->src[ctx->pos];
        if (c == ' ' || c == '\t') ctx->pos++;
        else break;
    }
}

/* Check if a digit (ASCII or Devanagari) is at the given position */
static bool is_digit_at(const char *s, uint64_t len, uint64_t pos) {
    if (pos >= len) return false;
    unsigned char c = (unsigned char)s[pos];
    if (c >= '0' && c <= '9') return true;
    /* Devanagari digits */
    if (c == 0xE0 && pos + 2 < len) {
        unsigned char c1 = (unsigned char)s[pos+1];
        unsigned char c2 = (unsigned char)s[pos+2];
        if (c1 == 0xA5 && c2 >= 0xA6 && c2 <= 0xAF) return true;
    }
    return false;
}

/* Parse a digit and return its value 0-9 */
static int parse_digit(const char *s, uint64_t len, uint64_t pos, int *bytes) {
    unsigned char c = (unsigned char)s[pos];
    if (c >= '0' && c <= '9') { *bytes = 1; return c - '0'; }
    if (c == 0xE0 && pos + 2 < len) {
        unsigned char c1 = (unsigned char)s[pos+1];
        unsigned char c2 = (unsigned char)s[pos+2];
        if (c1 == 0xA5 && c2 >= 0xA6 && c2 <= 0xAF) {
            *bytes = 3;
            return c2 - 0xA6;
        }
    }
    *bytes = 1;
    return -1;
}

/* Parse arguments in a function call (depth-aware comma splitting) */
static int parse_args(const char *s, uint32_t len, Value *args, int max_args, Scope *scope) {
    if (len == 0) return 0;
    int argc = 0;
    int depth = 0;
    int quote = 0;
    uint32_t start = 0;
    for (uint32_t i = 0; i < len; i++) {
        char c = s[i];
        if (c == '"') quote = !quote;
        if (quote) continue;
        if (c == '(' || c == '[') depth++;
        else if (c == ')' || c == ']') depth--;
        else if (c == ',' && depth == 0) {
            if (argc >= max_args) break;
            /* Trim whitespace */
            uint32_t astart = start, aend = i;
            while (astart < aend && (s[astart] == ' ' || s[astart] == '\t')) astart++;
            while (aend > astart && (s[aend-1] == ' ' || s[aend-1] == '\t')) aend--;
            args[argc++] = eval_expr(s + astart, aend - astart, scope);
            start = i + 1;
        }
    }
    /* Last argument */
    if (argc < max_args) {
        uint32_t astart = start, aend = len;
        while (astart < aend && (s[astart] == ' ' || s[astart] == '\t')) astart++;
        while (aend > astart && (s[aend-1] == ' ' || s[aend-1] == '\t')) aend--;
        if (aend > astart) {
            args[argc++] = eval_expr(s + astart, aend - astart, scope);
        }
    }
    return argc;
}

/* Call a user-defined function */
static Value call_func(int fidx, Value *args, int argc, Scope *caller_scope) {
    FuncDef *f = &funcs[fidx];
    /* Create local scope with global as parent */
    Scope *global = caller_scope;
    while (global->parent) global = global->parent;
    Scope *local = scope_new(global);

    /* Bind parameters */
    for (int i = 0; i < f->param_count; i++) {
        Value arg = (i < argc) ? args[i] : make_int(0);
        scope_set_local(local, f->params[i], f->param_lens[i], arg);
    }

    /* Execute body */
    StmtResult res = exec_block(f->body_start, f->body_end, f->body_indent, local);

    Value ret = make_int(0);
    if (res.type == EXEC_RETURN || res.type == EXEC_EXIT) {
        ret = res.val;
        val_incref(ret);
    }

    scope_free(local);

    if (res.type == EXEC_EXIT) {
        exit(val_to_int(ret));
    }

    return ret;
}

/* Call a built-in function. Returns true if handled. */
static bool call_builtin(const char *name, uint32_t nlen, Value *args, int argc, Value *result) {
    /* मुद्रय */
    if (nlen == strlen(BF_MUDRAY) && memcmp(name, BF_MUDRAY, nlen) == 0) {
        if (argc >= 1) {
            Value v = args[0];
            if (v.type == VAL_STR) {
                fwrite(v.str->data, 1, v.str->len, stdout);
                fputc('\n', stdout);
            } else {
                printf("%ld\n", val_to_int(v));
            }
        }
        *result = make_int(0);
        return true;
    }
    /* निर्गम */
    if (nlen == strlen(BF_NIRGAM) && memcmp(name, BF_NIRGAM, nlen) == 0) {
        int64_t code = (argc >= 1) ? val_to_int(args[0]) : 0;
        exit(code);
    }
    /* दीर्घता */
    if (nlen == strlen(BF_DIRGHATA) && memcmp(name, BF_DIRGHATA, nlen) == 0) {
        if (argc >= 1) {
            Value v = args[0];
            if (v.type == VAL_LIST) {
                *result = make_int(v.list->len);
            } else if (v.type == VAL_STR) {
                *result = make_int(utf8_charcount(v.str->data, v.str->len));
            } else {
                *result = make_int(0);
            }
        } else {
            *result = make_int(0);
        }
        return true;
    }
    /* योजय */
    if (nlen == strlen(BF_YOJAY) && memcmp(name, BF_YOJAY, nlen) == 0) {
        if (argc >= 2 && args[0].type == VAL_LIST) {
            list_append(args[0].list, args[1]);
        }
        *result = make_int(0);
        return true;
    }
    /* उपपाठ */
    if (nlen == strlen(BF_UPPATHA) && memcmp(name, BF_UPPATHA, nlen) == 0) {
        if (argc >= 3 && args[0].type == VAL_STR) {
            int64_t start = val_to_int(args[1]);
            int64_t end = val_to_int(args[2]);
            RcString *sub = rcstr_substr_chars(args[0].str, start, end);
            *result = make_str(sub);
        } else if (argc >= 3 && args[0].type == VAL_LIST) {
            /* Sublist - used by compiler for list slicing */
            int64_t start = val_to_int(args[1]);
            int64_t end = val_to_int(args[2]);
            List *l = args[0].list;
            if (start < 0) start = 0;
            if ((uint64_t)end > l->len) end = l->len;
            List *nl = list_new();
            for (int64_t i = start; i < end; i++) {
                list_append(nl, l->data[i]);
            }
            *result = make_list(nl);
        } else {
            *result = make_str(rcstr_empty());
        }
        return true;
    }
    /* अन्वेषय */
    if (nlen == strlen(BF_ANVESHAY) && memcmp(name, BF_ANVESHAY, nlen) == 0) {
        if (argc >= 2 && args[0].type == VAL_STR && args[1].type == VAL_STR) {
            *result = make_int(rcstr_find_chars(args[0].str, args[1].str));
        } else {
            *result = make_int(-1);
        }
        return true;
    }
    /* वर्णाङ्क */
    if (nlen == strlen(BF_VARNANK) && memcmp(name, BF_VARNANK, nlen) == 0) {
        if (argc >= 1 && args[0].type == VAL_STR && args[0].str->len > 0) {
            uint32_t cp;
            utf8_decode(args[0].str->data, args[0].str->len, &cp);
            *result = make_int(cp);
        } else {
            *result = make_int(0);
        }
        return true;
    }
    /* अंकवर्ण */
    if (nlen == strlen(BF_ANKAVARNA) && memcmp(name, BF_ANKAVARNA, nlen) == 0) {
        if (argc >= 1) {
            uint32_t cp = (uint32_t)val_to_int(args[0]);
            char buf[4];
            int n = utf8_encode(cp, buf);
            *result = make_str(rcstr_new(buf, n));
        } else {
            *result = make_str(rcstr_empty());
        }
        return true;
    }
    /* पाठ्य (int to string) */
    if (nlen == strlen(BF_PATHYA) && memcmp(name, BF_PATHYA, nlen) == 0) {
        if (argc >= 1) {
            RcString *s = val_to_str(args[0]);
            *result = make_str(s);
        } else {
            *result = make_str(rcstr_empty());
        }
        return true;
    }
    /* पूर्णाङ्क */
    if (nlen == strlen(BF_PURNANK) && memcmp(name, BF_PURNANK, nlen) == 0) {
        if (argc >= 1) {
            *result = make_int(val_to_int(args[0]));
        } else {
            *result = make_int(0);
        }
        return true;
    }
    /* पूर्णाङ्क_पाठ_से */
    if (nlen == strlen(BF_PURNANK_PATH_SE) && memcmp(name, BF_PURNANK_PATH_SE, nlen) == 0) {
        if (argc >= 1 && args[0].type == VAL_STR) {
            /* Parse integer from string */
            const char *p = args[0].str->data;
            int64_t val = 0;
            int sign = 1;
            uint64_t i = 0;
            if (i < args[0].str->len && p[i] == '-') { sign = -1; i++; }
            while (i < args[0].str->len) {
                int bytes;
                int d = parse_digit(p, args[0].str->len, i, &bytes);
                if (d >= 0) {
                    val = val * 10 + d;
                    i += bytes;
                } else {
                    i++;
                }
            }
            *result = make_int(val * sign);
        } else {
            *result = make_int(0);
        }
        return true;
    }
    /* विभज */
    if (nlen == strlen(BF_VIBHAJ) && memcmp(name, BF_VIBHAJ, nlen) == 0) {
        if (argc >= 2 && args[0].type == VAL_STR && args[1].type == VAL_STR) {
            RcString *s = args[0].str;
            RcString *delim = args[1].str;
            List *l = list_new();
            if (delim->len == 0) {
                /* Split each byte? Just return list with original string */
                list_append(l, args[0]);
            } else {
                uint64_t pos = 0;
                while (pos <= s->len) {
                    char *found = memmem(s->data + pos, s->len - pos, delim->data, delim->len);
                    if (found) {
                        uint64_t end = found - s->data;
                        list_append(l, make_str(rcstr_new(s->data + pos, end - pos)));
                        pos = end + delim->len;
                    } else {
                        list_append(l, make_str(rcstr_new(s->data + pos, s->len - pos)));
                        break;
                    }
                }
            }
            *result = make_list(l);
        } else {
            *result = make_list(list_new());
        }
        return true;
    }
    /* सञ्चिका_पठ */
    if (nlen == strlen(BF_SANCHIKA_PATH) && memcmp(name, BF_SANCHIKA_PATH, nlen) == 0) {
        if (argc >= 1 && args[0].type == VAL_STR) {
            const char *path = args[0].str->data;
            FILE *fp = fopen(path, "rb");
            if (!fp) {
                fprintf(stderr, "Cannot open file: %s\n", path);
                *result = make_str(rcstr_empty());
                return true;
            }
            fseek(fp, 0, SEEK_END);
            long size = ftell(fp);
            fseek(fp, 0, SEEK_SET);
            char *buf = malloc(size + 1);
            if (!buf) { fclose(fp); fprintf(stderr, "OOM\n"); exit(1); }
            fread(buf, 1, size, fp);
            buf[size] = '\0';
            fclose(fp);
            RcString *s = rcstr_new(buf, size);
            free(buf);
            *result = make_str(s);
        } else {
            *result = make_str(rcstr_empty());
        }
        return true;
    }
    return false;
}

/* Find matching close bracket/paren at depth 0 */
static int find_matching_close(const char *s, uint32_t len, uint32_t start, char open, char close) {
    int depth = 1;
    int in_quote = 0;
    for (uint32_t i = start; i < len; i++) {
        char c = s[i];
        if (c == '"') in_quote = !in_quote;
        if (in_quote) continue;
        if (c == open) depth++;
        else if (c == close) {
            depth--;
            if (depth == 0) return i;
        }
    }
    return -1;
}

/* Parse primary expression */
static Value parse_primary(ParseCtx *ctx) {
    skip_spaces(ctx);
    if (ctx->pos >= ctx->len) return make_int(0);

    const char *s = ctx->src;
    uint32_t len = ctx->len;
    uint32_t pos = ctx->pos;

    /* Unary minus */
    if (s[pos] == '-') {
        ctx->pos++;
        Value v = parse_primary(ctx);
        if (v.type == VAL_INT || v.type == VAL_BOOL) return make_int(-val_to_int(v));
        return make_int(0);
    }

    /* Parenthesized expression */
    if (s[pos] == '(') {
        ctx->pos++;
        Value v = eval_expr(s + ctx->pos, len - ctx->pos, ctx->scope);
        /* Find the closing paren - need to skip over it in ctx */
        int depth = 1, in_q = 0;
        while (ctx->pos < len) {
            char c = s[ctx->pos];
            if (c == '"') in_q = !in_q;
            if (!in_q) {
                if (c == '(') depth++;
                else if (c == ')') { depth--; if (depth == 0) { ctx->pos++; break; } }
            }
            ctx->pos++;
        }
        return v;
    }

    /* न (not) - must be followed by space */
    uint32_t na_len = strlen(KW_NA);
    if (pos + na_len <= len && memcmp(s + pos, KW_NA, na_len) == 0) {
        /* Check it's "न " (followed by space) and not part of a longer identifier */
        if (pos + na_len < len && s[pos + na_len] == ' ') {
            ctx->pos = pos + na_len + 1;
            Value v = parse_primary(ctx);
            return make_int(!val_truthy(v));
        }
    }

    /* String literal */
    if (s[pos] == '"') {
        ctx->pos++;
        /* Find closing quote */
        uint32_t start = ctx->pos;
        while (ctx->pos < len && s[ctx->pos] != '"') ctx->pos++;
        RcString *rs = rcstr_new(s + start, ctx->pos - start);
        if (ctx->pos < len) ctx->pos++; /* skip closing quote */
        return make_str(rs);
    }

    /* List literal */
    if (s[pos] == '[') {
        ctx->pos++;
        /* Find matching ] */
        int close = find_matching_close(s, len, ctx->pos, '[', ']');
        if (close < 0) close = len;
        List *l = list_new();
        uint32_t inner_len = close - ctx->pos;
        if (inner_len > 0) {
            /* Parse comma-separated elements */
            const char *inner = s + ctx->pos;
            /* Check if it's empty (all whitespace) */
            bool all_space = true;
            for (uint32_t i = 0; i < inner_len; i++) {
                if (inner[i] != ' ' && inner[i] != '\t') { all_space = false; break; }
            }
            if (!all_space) {
                Value elems[256];
                int n = parse_args(inner, inner_len, elems, 256, ctx->scope);
                for (int i = 0; i < n; i++) {
                    list_append(l, elems[i]);
                    val_decref(elems[i]);
                }
            }
        }
        ctx->pos = (close < (int)len) ? close + 1 : len;
        return make_list(l);
    }

    /* Number (ASCII or Devanagari digits) */
    if (is_digit_at(s, len, pos)) {
        int64_t val = 0;
        while (ctx->pos < len && is_digit_at(s, len, ctx->pos)) {
            int bytes;
            int d = parse_digit(s, len, ctx->pos, &bytes);
            if (d >= 0) val = val * 10 + d;
            ctx->pos += bytes;
        }
        return make_int(val);
    }

    /* Identifier, function call, or boolean literal */
    if (is_ident_start_at(s, len, pos)) {
        uint32_t start = pos;
        ctx->pos += utf8_char_len(s, len, pos);
        /* Advance through multi-byte ident chars */
        while (ctx->pos < len && is_ident_part_at(s, len, ctx->pos)) {
            ctx->pos += utf8_char_len(s, len, ctx->pos);
        }
        uint32_t nlen = ctx->pos - start;
        const char *name = s + start;

        /* Check for boolean literals */
        if (nlen == strlen(KW_SATYAM) && memcmp(name, KW_SATYAM, nlen) == 0) return make_int(1);
        if (nlen == strlen(KW_ASATYAM) && memcmp(name, KW_ASATYAM, nlen) == 0) return make_int(0);

        skip_spaces(ctx);

        /* Function call: name( */
        if (ctx->pos < len && s[ctx->pos] == '(') {
            ctx->pos++; /* skip ( */
            int close = find_matching_close(s, len, ctx->pos, '(', ')');
            if (close < 0) close = len;
            uint32_t args_len = close - ctx->pos;

            /* Try built-in first */
            Value args[32];
            int argc = parse_args(s + ctx->pos, args_len, args, 32, ctx->scope);

            Value result;
            if (call_builtin(name, nlen, args, argc, &result)) {
                ctx->pos = (close < (int)len) ? close + 1 : len;
                for (int i = 0; i < argc; i++) val_decref(args[i]);
                return result;
            }

            /* User-defined function */
            int fidx = func_find(name, nlen);
            if (fidx >= 0) {
                result = call_func(fidx, args, argc, ctx->scope);
                ctx->pos = (close < (int)len) ? close + 1 : len;
                for (int i = 0; i < argc; i++) val_decref(args[i]);
                return result;
            }

            /* Unknown function - return 0 */
            ctx->pos = (close < (int)len) ? close + 1 : len;
            for (int i = 0; i < argc; i++) val_decref(args[i]);
            return make_int(0);
        }

        /* List indexing: name[ */
        if (ctx->pos < len && s[ctx->pos] == '[') {
            Value base = scope_get(ctx->scope, name, nlen);
            while (ctx->pos < len && s[ctx->pos] == '[') {
                ctx->pos++; /* skip [ */
                int close = find_matching_close(s, len, ctx->pos, '[', ']');
                if (close < 0) close = len;
                Value idx = eval_expr(s + ctx->pos, close - ctx->pos, ctx->scope);
                ctx->pos = (close < (int)len) ? close + 1 : len;
                if (base.type == VAL_LIST) {
                    base = list_get(base.list, val_to_int(idx));
                } else if (base.type == VAL_STR) {
                    /* String indexing - return single byte as string */
                    int64_t i = val_to_int(idx);
                    if (i >= 0 && (uint64_t)i < base.str->len) {
                        base = make_str(rcstr_new(base.str->data + i, 1));
                    } else {
                        base = make_str(rcstr_empty());
                    }
                }
                val_decref(idx);
            }
            return base;
        }

        /* Variable lookup */
        return scope_get(ctx->scope, name, nlen);
    }

    /* Skip unknown byte */
    ctx->pos++;
    return make_int(0);
}

/* Apply a binary operator */
static Value apply_binop(const char *op, int oplen, Value left, Value right) {
    /* String operations */
    if (oplen == 1 && op[0] == '+') {
        if (left.type == VAL_STR || right.type == VAL_STR) {
            /* String concatenation */
            RcString *ls = val_to_str(left);
            RcString *rs = val_to_str(right);
            RcString *result = rcstr_concat(ls, rs);
            if (ls != left.str || left.type != VAL_STR) { ls->refcount--; if (ls->refcount == 0) free(ls); }
            if (rs != right.str || right.type != VAL_STR) { rs->refcount--; if (rs->refcount == 0) free(rs); }
            return make_str(result);
        }
        return make_int(val_to_int(left) + val_to_int(right));
    }
    if (oplen == 1 && op[0] == '-') return make_int(val_to_int(left) - val_to_int(right));
    if (oplen == 1 && op[0] == '*') return make_int(val_to_int(left) * val_to_int(right));
    if (oplen == 1 && op[0] == '/') {
        int64_t r = val_to_int(right);
        if (r == 0) return make_int(0);
        return make_int(val_to_int(left) / r);
    }
    if (oplen == 1 && op[0] == '%') {
        int64_t r = val_to_int(right);
        if (r == 0) return make_int(0);
        return make_int(val_to_int(left) % r);
    }
    if (oplen == 2 && op[0] == '=' && op[1] == '=') {
        if (left.type == VAL_STR && right.type == VAL_STR)
            return make_int(rcstr_eq(left.str, right.str) ? 1 : 0);
        return make_int(val_to_int(left) == val_to_int(right) ? 1 : 0);
    }
    if (oplen == 2 && op[0] == '!' && op[1] == '=') {
        if (left.type == VAL_STR && right.type == VAL_STR)
            return make_int(!rcstr_eq(left.str, right.str) ? 1 : 0);
        return make_int(val_to_int(left) != val_to_int(right) ? 1 : 0);
    }
    if (oplen == 2 && op[0] == '<' && op[1] == '=') return make_int(val_to_int(left) <= val_to_int(right) ? 1 : 0);
    if (oplen == 2 && op[0] == '>' && op[1] == '=') return make_int(val_to_int(left) >= val_to_int(right) ? 1 : 0);
    if (oplen == 1 && op[0] == '<') return make_int(val_to_int(left) < val_to_int(right) ? 1 : 0);
    if (oplen == 1 && op[0] == '>') return make_int(val_to_int(left) > val_to_int(right) ? 1 : 0);

    /* च (and) */
    uint32_t cha_len = strlen(KW_CHA);
    if ((uint32_t)oplen == cha_len && memcmp(op, KW_CHA, cha_len) == 0) {
        return make_int((val_truthy(left) && val_truthy(right)) ? 1 : 0);
    }
    /* वा (or) */
    uint32_t va_len = strlen(KW_VA);
    if ((uint32_t)oplen == va_len && memcmp(op, KW_VA, va_len) == 0) {
        return make_int((val_truthy(left) || val_truthy(right)) ? 1 : 0);
    }

    return make_int(0);
}

/* Evaluate an expression string */
static Value eval_expr(const char *expr, uint32_t len, Scope *scope) {
    /* Trim whitespace */
    while (len > 0 && (expr[0] == ' ' || expr[0] == '\t')) { expr++; len--; }
    while (len > 0 && (expr[len-1] == ' ' || expr[len-1] == '\t')) len--;
    if (len == 0) return make_int(0);

    /*
     * Operator-precedence parsing:
     * Find the lowest-precedence operator outside parens/brackets/quotes.
     * Split there and recurse.
     * This handles left-to-right by finding the LAST occurrence of the lowest-prec operator.
     */
    int depth_paren = 0, depth_bracket = 0, in_quote = 0;
    int best_pos = -1, best_prec = 999;
    int best_oplen = 0;

    for (uint32_t i = 0; i < len; ) {
        char c = expr[i];
        if (c == '"') { in_quote = !in_quote; i++; continue; }
        if (in_quote) { i++; continue; }
        if (c == '(' ) { depth_paren++; i++; continue; }
        if (c == ')' ) { depth_paren--; i++; continue; }
        if (c == '[' ) { depth_bracket++; i++; continue; }
        if (c == ']' ) { depth_bracket--; i++; continue; }

        if (depth_paren > 0 || depth_bracket > 0) { i++; continue; }

        /* Check for " वा " */
        uint32_t va_len = strlen(KW_VA);
        if (i > 0 && expr[i-1] == ' ' && i + va_len + 1 <= len
            && memcmp(expr + i, KW_VA, va_len) == 0
            && i + va_len < len && expr[i + va_len] == ' ') {
            int prec = 0;
            if (prec <= best_prec) { best_prec = prec; best_pos = i; best_oplen = va_len; }
            i += va_len;
            continue;
        }

        /* Check for " च " */
        uint32_t cha_len = strlen(KW_CHA);
        if (i > 0 && expr[i-1] == ' ' && i + cha_len + 1 <= len
            && memcmp(expr + i, KW_CHA, cha_len) == 0
            && i + cha_len < len && expr[i + cha_len] == ' ') {
            int prec = 1;
            if (prec <= best_prec) { best_prec = prec; best_pos = i; best_oplen = cha_len; }
            i += cha_len;
            continue;
        }

        /* Two-char operators */
        if (i + 1 < len) {
            char c0 = expr[i], c1 = expr[i+1];
            int prec = -1, oplen = 2;
            if (c0 == '=' && c1 == '=') prec = 2;
            else if (c0 == '!' && c1 == '=') prec = 2;
            else if (c0 == '<' && c1 == '=') prec = 3;
            else if (c0 == '>' && c1 == '=') prec = 3;
            if (prec >= 0) {
                if (prec <= best_prec) { best_prec = prec; best_pos = i; best_oplen = oplen; }
                i += 2;
                continue;
            }
        }

        /* Single-char comparison operators (but not part of ==, !=, <=, >=) */
        if (c == '<' || c == '>') {
            /* Make sure next char isn't = */
            if (i + 1 >= len || expr[i+1] != '=') {
                int prec = 3;
                if (prec <= best_prec) { best_prec = prec; best_pos = i; best_oplen = 1; }
            }
            i++;
            continue;
        }

        /* + and - (but not unary minus at start) */
        if (c == '+' || c == '-') {
            /* Skip if it's unary: at start, or after another operator */
            if (i > 0) {
                /* Check previous non-space char to see if this is binary */
                uint32_t prev = i - 1;
                while (prev > 0 && (expr[prev] == ' ' || expr[prev] == '\t')) prev--;
                unsigned char pc = (unsigned char)expr[prev];
                bool prev_is_operand = (pc == ')' || pc == ']' || pc == '"'
                    || (pc >= '0' && pc <= '9')
                    || is_ident_part_at(expr, len, prev)
                    /* UTF-8 continuation byte means end of multi-byte char (Devanagari etc) */
                    || (pc >= 0x80));

                if (prev_is_operand) {
                    int prec = 4;
                    if (prec <= best_prec) { best_prec = prec; best_pos = i; best_oplen = 1; }
                }
            }
            i++;
            continue;
        }

        /* * / % */
        if (c == '*' || c == '/' || c == '%') {
            int prec = 5;
            if (prec <= best_prec) { best_prec = prec; best_pos = i; best_oplen = 1; }
            i++;
            continue;
        }

        i++;
    }

    if (best_pos >= 0) {
        /* Split at best_pos */
        uint32_t left_len = best_pos;
        uint32_t right_start = best_pos + best_oplen;
        /* Trim spaces around the operator */
        while (left_len > 0 && (expr[left_len-1] == ' ' || expr[left_len-1] == '\t')) left_len--;
        while (right_start < len && (expr[right_start] == ' ' || expr[right_start] == '\t')) right_start++;

        Value left = eval_expr(expr, left_len, scope);
        Value right = eval_expr(expr + right_start, len - right_start, scope);
        Value result = apply_binop(expr + best_pos, best_oplen, left, right);
        val_decref(left);
        val_decref(right);
        return result;
    }

    /* No binary operator found - parse as primary */
    ParseCtx ctx = { .src = expr, .len = len, .pos = 0, .scope = scope };
    Value v = parse_primary(&ctx);

    /* Check for trailing [] indexing */
    skip_spaces(&ctx);
    while (ctx.pos < len && expr[ctx.pos] == '[') {
        ctx.pos++;
        int close = find_matching_close(expr, len, ctx.pos, '[', ']');
        if (close < 0) break;
        Value idx = eval_expr(expr + ctx.pos, close - ctx.pos, scope);
        if (v.type == VAL_LIST) {
            Value newv = list_get(v.list, val_to_int(idx));
            val_incref(newv);
            val_decref(v);
            v = newv;
        }
        val_decref(idx);
        ctx.pos = close + 1;
    }

    return v;
}

/* ====================================================================
 * Section 8: Statement Executor
 * ==================================================================== */

static bool line_is_empty_or_comment(int idx) {
    if (idx >= line_count) return true;
    Line *l = &lines[idx];
    if (l->text_len == 0) return true;
    if (l->text[0] == '#') return true;
    return false;
}

static int next_meaningful(int idx) {
    while (idx < line_count && line_is_empty_or_comment(idx)) idx++;
    return idx;
}

/* Find the end of a block at given indent level */
static int find_block_end(int start, int block_indent) {
    int i = start;
    while (i < line_count) {
        if (line_is_empty_or_comment(i)) { i++; continue; }
        if (lines[i].indent < block_indent) break;
        i++;
    }
    return i;
}

/* Find block indent (first meaningful line's indent after start) */
static int get_block_indent(int start, int parent_indent) {
    int i = next_meaningful(start);
    if (i >= line_count) return -1;
    if (lines[i].indent <= parent_indent) return -1;
    return lines[i].indent;
}

/* Find assignment '=' that is not part of ==, !=, <=, >= */
static int find_assignment(const char *s, uint32_t len) {
    int depth_paren = 0, depth_bracket = 0, in_quote = 0;
    for (uint32_t i = 0; i < len; i++) {
        char c = s[i];
        if (c == '"') { in_quote = !in_quote; continue; }
        if (in_quote) continue;
        if (c == '(' || c == '[') { depth_paren++; continue; }
        if (c == ')' || c == ']') { depth_paren--; continue; }
        if (depth_paren > 0) continue;
        if (c == '=') {
            /* Check it's not ==, !=, <=, >= */
            char prev = (i > 0) ? s[i-1] : 0;
            char next = (i+1 < len) ? s[i+1] : 0;
            if (prev != '=' && prev != '!' && prev != '<' && prev != '>' && next != '=') {
                return i;
            }
        }
    }
    return -1;
}

/* Find name[idx] = expr pattern for indexed assignment */
static bool is_indexed_assignment(const char *s, uint32_t len, uint32_t *name_end, uint32_t *idx_start,
                                  uint32_t *idx_end, uint32_t *val_start) {
    /* Find first [ */
    int in_quote = 0;
    uint32_t bracket_pos = 0;
    bool found = false;
    for (uint32_t i = 0; i < len; i++) {
        if (s[i] == '"') in_quote = !in_quote;
        if (in_quote) continue;
        if (s[i] == '[') { bracket_pos = i; found = true; break; }
    }
    if (!found || bracket_pos == 0) return false;

    /* Make sure everything before [ is an identifier */
    uint32_t ne = bracket_pos;
    while (ne > 0 && (s[ne-1] == ' ' || s[ne-1] == '\t')) ne--;
    if (ne == 0) return false;

    /* Find matching ] */
    int close = find_matching_close(s, len, bracket_pos + 1, '[', ']');
    if (close < 0) return false;

    /* After ] should be = (with possible spaces) */
    uint32_t eq_pos = close + 1;
    while (eq_pos < len && (s[eq_pos] == ' ' || s[eq_pos] == '\t')) eq_pos++;
    if (eq_pos >= len || s[eq_pos] != '=') return false;
    /* Make sure it's not == */
    if (eq_pos + 1 < len && s[eq_pos+1] == '=') return false;

    *name_end = ne;
    *idx_start = bracket_pos + 1;
    *idx_end = close;
    *val_start = eq_pos + 1;
    return true;
}

/* Execute a block of lines from start to end (exclusive) at given base_indent */
static StmtResult exec_block(int start, int end, int base_indent, Scope *scope) {
    StmtResult res = { .type = EXEC_NORMAL, .val = make_int(0) };
    int i = start;

    while (i < end) {
        if (line_is_empty_or_comment(i)) { i++; continue; }

        Line *ln = &lines[i];
        if (ln->indent < base_indent) break;
        if (ln->indent > base_indent) { i++; continue; } /* skip lines at deeper indent (processed by blocks) */

        const char *text = ln->text;
        uint32_t tlen = ln->text_len;

        /* कार्यम् (function definition) */
        uint32_t kw_karyam_len = strlen(KW_KARYAM);
        if (starts_with(text, tlen, KW_KARYAM) && tlen > kw_karyam_len && text[kw_karyam_len] == ' '
            && ends_with(text, tlen, "):")) {
            /* Parse: कार्यम् name(params): */
            uint32_t name_start = kw_karyam_len + 1;
            /* Find ( */
            uint32_t paren = name_start;
            while (paren < tlen && text[paren] != '(') paren++;
            uint32_t name_len = paren - name_start;
            /* Trim name */
            while (name_len > 0 && text[name_start + name_len - 1] == ' ') name_len--;

            /* Parse params */
            uint32_t params_start = paren + 1;
            uint32_t params_end = tlen - 2; /* before ): */
            char **params = NULL;
            uint32_t *param_lens = NULL;
            int param_count = 0;

            if (params_end > params_start) {
                /* Split by comma */
                char tmpbuf[4096];
                uint32_t plen = params_end - params_start;
                if (plen > sizeof(tmpbuf) - 1) plen = sizeof(tmpbuf) - 1;
                memcpy(tmpbuf, text + params_start, plen);
                tmpbuf[plen] = '\0';

                /* Count commas */
                int max_params = 1;
                for (uint32_t j = 0; j < plen; j++) if (tmpbuf[j] == ',') max_params++;
                params = malloc(sizeof(char*) * max_params);
                param_lens = malloc(sizeof(uint32_t) * max_params);

                char *tok = tmpbuf;
                while (tok) {
                    char *comma = strchr(tok, ',');
                    if (comma) *comma = '\0';
                    /* Trim */
                    while (*tok == ' ' || *tok == '\t') tok++;
                    char *tend = tok + strlen(tok);
                    while (tend > tok && (tend[-1] == ' ' || tend[-1] == '\t')) tend--;
                    *tend = '\0';
                    if (*tok) {
                        uint32_t pl = strlen(tok);
                        params[param_count] = malloc(pl + 1);
                        memcpy(params[param_count], tok, pl + 1);
                        param_lens[param_count] = pl;
                        param_count++;
                    }
                    tok = comma ? comma + 1 : NULL;
                }
            }

            /* Find body */
            int body_start = i + 1;
            int block_ind = get_block_indent(body_start, ln->indent);
            int body_end = body_start;
            if (block_ind > 0) {
                body_end = find_block_end(body_start, block_ind);
            }

            func_register(text + name_start, name_len, params, param_lens, param_count,
                         body_start, body_end, block_ind > 0 ? block_ind : ln->indent + 4);

            i = body_end;
            continue;
        }

        /* प्रतिददाति (return) */
        uint32_t kw_return_len = strlen(KW_PRATIDADATI);
        if (starts_with(text, tlen, KW_PRATIDADATI) && tlen > kw_return_len && text[kw_return_len] == ' ') {
            const char *expr = text + kw_return_len + 1;
            uint32_t elen = tlen - kw_return_len - 1;
            Value v = eval_expr(expr, elen, scope);
            res.type = EXEC_RETURN;
            res.val = v;
            return res;
        }

        /* विरम (break) */
        if (tlen == strlen(KW_VIRAM) && memcmp(text, KW_VIRAM, tlen) == 0) {
            res.type = EXEC_BREAK;
            return res;
        }

        /* अनुवर्तय (continue) */
        if (tlen == strlen(KW_ANUVARTAY) && memcmp(text, KW_ANUVARTAY, tlen) == 0) {
            res.type = EXEC_CONTINUE;
            return res;
        }

        /* निर्गम(...) (exit) */
        uint32_t kw_nirgam_len = strlen(KW_NIRGAM);
        if (starts_with(text, tlen, KW_NIRGAM) && tlen > kw_nirgam_len && text[kw_nirgam_len] == '(') {
            /* Find matching ) */
            int close = find_matching_close(text, tlen, kw_nirgam_len + 1, '(', ')');
            if (close < 0) close = tlen;
            Value v = eval_expr(text + kw_nirgam_len + 1, close - kw_nirgam_len - 1, scope);
            exit(val_to_int(v));
        }

        /* मुद्रय(...) (print) */
        uint32_t bf_mudray_len = strlen(BF_MUDRAY);
        if (starts_with(text, tlen, BF_MUDRAY) && tlen > bf_mudray_len && text[bf_mudray_len] == '(') {
            int close = find_matching_close(text, tlen, bf_mudray_len + 1, '(', ')');
            if (close < 0) close = tlen;
            Value v = eval_expr(text + bf_mudray_len + 1, close - bf_mudray_len - 1, scope);
            if (v.type == VAL_STR) {
                fwrite(v.str->data, 1, v.str->len, stdout);
                fputc('\n', stdout);
            } else {
                printf("%ld\n", val_to_int(v));
            }
            val_decref(v);
            i++;
            continue;
        }

        /* यदि (if / elif / else chain) */
        uint32_t kw_yadi_len = strlen(KW_YADI);
        if (starts_with(text, tlen, KW_YADI) && text[kw_yadi_len] == ' ' && ends_with(text, tlen, ":")) {
            bool branch_taken = false;
            int j = i;

            while (j < end) {
                j = next_meaningful(j);
                if (j >= end) break;
                if (lines[j].indent != ln->indent) break;

                const char *htext = lines[j].text;
                uint32_t htlen = lines[j].text_len;
                bool is_if = (j == i && starts_with(htext, htlen, KW_YADI) && htext[strlen(KW_YADI)] == ' ' && ends_with(htext, htlen, ":"));
                bool is_elif = (j != i && starts_with(htext, htlen, KW_ATHWA_YADI) && ends_with(htext, htlen, ":"));
                bool is_else = (j != i && htlen == strlen(KW_ANYATHA) + 1 && starts_with(htext, htlen, KW_ANYATHA) && htext[htlen-1] == ':');

                if (!is_if && !is_elif && !is_else) break;

                /* Get condition */
                bool cond = false;
                if (is_else) {
                    cond = true;
                } else {
                    /* Find condition between first space and last : */
                    uint32_t space = 0;
                    while (space < htlen && htext[space] != ' ') space++;
                    space++;
                    uint32_t colon = htlen - 1; /* the trailing : */
                    if (colon > space) {
                        Value cv = eval_expr(htext + space, colon - space, scope);
                        cond = val_truthy(cv);
                        val_decref(cv);
                    }
                }

                /* Find body block */
                int body_start = j + 1;
                int block_ind = get_block_indent(body_start, ln->indent);
                int body_end;
                if (block_ind > 0) {
                    body_end = find_block_end(body_start, block_ind);
                } else {
                    body_end = body_start;
                }

                if (!branch_taken && cond) {
                    if (block_ind > 0) {
                        StmtResult br = exec_block(body_start, body_end, block_ind, scope);
                        if (br.type != EXEC_NORMAL) return br;
                    }
                    branch_taken = true;
                }

                j = body_end;
                if (is_else) break;
            }

            i = j;
            continue;
        }

        /* अथवा_यदि or अन्यथा: (stray elif/else - skip) */
        if (starts_with(text, tlen, KW_ATHWA_YADI) ||
            (starts_with(text, tlen, KW_ANYATHA) && ends_with(text, tlen, ":"))) {
            int body_start = i + 1;
            int block_ind = get_block_indent(body_start, ln->indent);
            if (block_ind > 0) {
                i = find_block_end(body_start, block_ind);
            } else {
                i = body_start;
            }
            continue;
        }

        /* यावत् (while) */
        uint32_t kw_yavat_len = strlen(KW_YAVAT);
        if (starts_with(text, tlen, KW_YAVAT) && text[kw_yavat_len] == ' ' && ends_with(text, tlen, ":")) {
            /* Get condition */
            uint32_t space = kw_yavat_len + 1;
            uint32_t colon = tlen - 1;
            const char *cond_str = text + space;
            uint32_t cond_len = colon - space;

            int body_start = i + 1;
            int block_ind = get_block_indent(body_start, ln->indent);
            int body_end;
            if (block_ind > 0) {
                body_end = find_block_end(body_start, block_ind);
            } else {
                body_end = body_start;
                i = body_end;
                continue;
            }

            int iterations = 0;
            while (1) {
                Value cv = eval_expr(cond_str, cond_len, scope);
                bool c = val_truthy(cv);
                val_decref(cv);
                if (!c) break;

                StmtResult br = exec_block(body_start, body_end, block_ind, scope);
                if (br.type == EXEC_BREAK) break;
                if (br.type == EXEC_RETURN || br.type == EXEC_EXIT) return br;
                /* EXEC_CONTINUE: just continue the loop */
                iterations++;
                if (iterations > 10000000) {
                    fprintf(stderr, "Warning: loop exceeded 10M iterations, breaking\n");
                    break;
                }
            }

            i = body_end;
            continue;
        }

        /* Indexed assignment: name[idx] = expr */
        uint32_t ne, is2, ie, vs;
        if (is_indexed_assignment(text, tlen, &ne, &is2, &ie, &vs)) {
            Value base = scope_get(scope, text, ne);
            Value idx = eval_expr(text + is2, ie - is2, scope);
            /* Trim value expression */
            while (vs < tlen && (text[vs] == ' ' || text[vs] == '\t')) vs++;
            Value val = eval_expr(text + vs, tlen - vs, scope);

            if (base.type == VAL_LIST) {
                list_set(base.list, val_to_int(idx), val);
            }
            val_decref(idx);
            val_decref(val);
            i++;
            continue;
        }

        /* Regular assignment: name = expr */
        int eq = find_assignment(text, tlen);
        if (eq > 0) {
            /* Name is everything before = */
            uint32_t nend = eq;
            while (nend > 0 && (text[nend-1] == ' ' || text[nend-1] == '\t')) nend--;
            uint32_t vstart = eq + 1;
            while (vstart < tlen && (text[vstart] == ' ' || text[vstart] == '\t')) vstart++;

            if (nend > 0) {
                Value val = eval_expr(text + vstart, tlen - vstart, scope);
                scope_set(scope, text, nend, val);
                val_decref(val);
                i++;
                continue;
            }
        }

        /* Function call statement: name(args) or builtin(args) */
        {
            /* Find ( not inside quotes */
            int paren = -1;
            int in_q = 0;
            for (uint32_t j = 0; j < tlen; j++) {
                if (text[j] == '"') in_q = !in_q;
                if (!in_q && text[j] == '(') { paren = j; break; }
            }
            if (paren > 0 && ends_with(text, tlen, ")")) {
                /* It's a function call */
                Value v = eval_expr(text, tlen, scope);
                val_decref(v);
                i++;
                continue;
            }
        }

        /* Unknown statement - just evaluate as expression */
        {
            Value v = eval_expr(text, tlen, scope);
            val_decref(v);
        }

        i++;
    }

    return res;
}

/* ====================================================================
 * Section 9: Source loading and main
 * ==================================================================== */

static char *read_file(const char *path, long *out_size) {
    FILE *fp = fopen(path, "rb");
    if (!fp) return NULL;
    fseek(fp, 0, SEEK_END);
    long size = ftell(fp);
    fseek(fp, 0, SEEK_SET);
    char *buf = malloc(size + 1);
    if (!buf) { fclose(fp); return NULL; }
    fread(buf, 1, size, fp);
    buf[size] = '\0';
    fclose(fp);
    if (out_size) *out_size = size;
    return buf;
}

/* Measure indentation (bytes: space=1, tab=4) */
static int measure_indent(const char *s, uint32_t len) {
    int indent = 0;
    uint32_t i = 0;
    while (i < len) {
        if (s[i] == ' ') { indent++; i++; }
        else if (s[i] == '\t') { indent += 4; i++; }
        else break;
    }
    return indent;
}

/* Trim leading whitespace and trailing whitespace */
static char *trim_copy(const char *s, uint32_t len, uint32_t *out_len) {
    uint32_t start = 0;
    while (start < len && (s[start] == ' ' || s[start] == '\t')) start++;
    uint32_t end = len;
    while (end > start && (s[end-1] == ' ' || s[end-1] == '\t' || s[end-1] == '\r')) end--;
    uint32_t tlen = end - start;
    char *r = malloc(tlen + 1);
    memcpy(r, s + start, tlen);
    r[tlen] = '\0';
    *out_len = tlen;
    return r;
}

static void load_lines(const char *source, long source_len) {
    line_count = 0;
    const char *p = source;
    const char *end = source + source_len;
    int lineno = 0;
    while (p < end && line_count < MAX_LINES) {
        lineno++;
        const char *nl = memchr(p, '\n', end - p);
        uint32_t len = nl ? (nl - p) : (end - p);
        lines[line_count].indent = measure_indent(p, len);
        lines[line_count].text = trim_copy(p, len, &lines[line_count].text_len);
        lines[line_count].lineno = lineno;
        line_count++;
        p = nl ? nl + 1 : end;
    }
}

int main(int argc, char **argv) {
    /* Determine source path */
    char source_path[4096] = "";

    int from_argv = 0;
    if (argc >= 2) {
        /* Argument passed directly */
        strncpy(source_path, argv[1], sizeof(source_path) - 1);
        from_argv = 1;
    } else {
        /* Read from runtime/source_path.txt relative to the binary's directory */
        /* Find directory of the executable */
        char exe_dir[4096];
        /* Try /proc/self/exe */
        ssize_t len = readlink("/proc/self/exe", exe_dir, sizeof(exe_dir) - 1);
        if (len > 0) {
            exe_dir[len] = '\0';
            /* Strip filename */
            char *slash = strrchr(exe_dir, '/');
            if (slash) slash[1] = '\0';
        } else {
            strcpy(exe_dir, "./");
        }
        char sp_path[4096];
        snprintf(sp_path, sizeof(sp_path), "%ssource_path.txt", exe_dir);
        char *sp = read_file(sp_path, NULL);
        if (!sp) {
            fprintf(stderr, "Cannot read %s\n", sp_path);
            return 1;
        }
        /* Trim whitespace */
        int l = strlen(sp);
        while (l > 0 && (sp[l-1] == '\n' || sp[l-1] == '\r' || sp[l-1] == ' ')) sp[--l] = '\0';
        strncpy(source_path, sp, sizeof(source_path) - 1);
        free(sp);
    }

    char full_path[8192];
    if (source_path[0] == '/') {
        strncpy(full_path, source_path, sizeof(full_path) - 1);
    } else if (from_argv) {
        /* Command-line arg: relative to CWD */
        char cwd[4096];
        if (getcwd(cwd, sizeof(cwd))) {
            snprintf(full_path, sizeof(full_path), "%s/%s", cwd, source_path);
        } else {
            strncpy(full_path, source_path, sizeof(full_path) - 1);
        }
    } else {
        /* From source_path.txt: relative to repo root (exe dir's parent) */
        char exe_dir[4096];
        ssize_t len = readlink("/proc/self/exe", exe_dir, sizeof(exe_dir) - 1);
        if (len > 0) {
            exe_dir[len] = '\0';
            char *slash = strrchr(exe_dir, '/');
            if (slash) slash[1] = '\0';
            /* Go up one level from runtime/ to repo root */
            char *slash2 = strrchr(exe_dir, '/');
            if (slash2 && slash2 != exe_dir) {
                *slash2 = '\0';
                slash2 = strrchr(exe_dir, '/');
                if (slash2) slash2[1] = '\0';
            }
        } else {
            strcpy(exe_dir, "./");
        }
        snprintf(full_path, sizeof(full_path), "%s%s", exe_dir, source_path);
    }

    long source_len;
    char *source = read_file(full_path, &source_len);
    if (!source) {
        fprintf(stderr, "Cannot read source: %s\n", full_path);
        return 1;
    }

    load_lines(source, source_len);
    free(source);

    /* Execute */
    Scope *global = scope_new(NULL);
    exec_block(0, line_count, 0, global);

    scope_free(global);
    /* Free lines */
    for (int i = 0; i < line_count; i++) free(lines[i].text);

    return 0;
}
