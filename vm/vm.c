/* SansScript VM — Stack-based virtual machine */
#include "vm.h"
#include "opcodes.h"
#include "panini.h"
#include <math.h>
#include <setjmp.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* ── Errors ── */

static VM *g_vm;   /* the running VM, for locating errors */

static void push(VM *vm, Value v);

/* Where the running statement is, as 1 + its line-table index; 0 if unknown. */
static int current_loc(void) {
    if (!g_vm || g_vm->frame_count == 0) return 0;
    CallFrame *f = &g_vm->frames[g_vm->frame_count - 1];
    SanbModule *m = g_vm->module;
    if (f->ip <= m->code) return 0;
    const LineEntry *e = sanb_line_at(m, (uint32_t)(f->ip - 1 - m->code));
    return e ? (int)(e - m->lines) + 1 : 0;
}

static void print_loc(int loc) {
    if (loc <= 0) return;
    const LineEntry *e = &g_vm->module->lines[loc - 1];
    if (e->file != SANB_NO_FILE) fprintf(stderr, "%s: ", g_vm->module->strings[e->file]);
    fprintf(stderr, "line %u: ", e->line);
}

/* Hand `v` to the innermost handler: unwind the frames and stack above it,
 * push v as the handler's variable and resume there. `loc` is where the error
 * began (see current_loc; 0 for a त्रुटि() value), kept for a सर्वथा that rethrows it. */
__attribute__((noreturn))
static void throw_value(Value v, int loc) {
    VM *vm = g_vm;
    vm->throw_loc = loc;
    Handler h = vm->handlers[--vm->handler_count];
    while (vm->frame_count - 1 > h.frame) {
        CallFrame *f = &vm->frames[--vm->frame_count];
        if (f->fn) { Value fv = {.type = VAL_FUNC, .as.fn = f->fn}; val_decref(&fv); }
    }
    while (vm->sp > h.sp) { vm->sp--; val_decref(&vm->stack[vm->sp]); }
    push(vm, v);
    vm->frames[h.frame].ip = h.ip;
    longjmp(*vm->catch_jmp, 1);
}

/* An uncaught error: report it and stop. */
__attribute__((noreturn))
static void fail_uncaught(const char *msg, int located) {
    fflush(stdout);
    fputs("error: ", stderr);
    if (located) print_loc(current_loc());
    fputs(msg, stderr);
    fputc('\n', stderr);
    if (g_vm && g_vm->abort_jmp) longjmp(*g_vm->abort_jmp, 1);
    exit(1);
}

static int catching(void) { return g_vm && g_vm->catch_jmp && g_vm->handler_count > 0; }

/* A runtime error: caught as its message text, or reported with its location. */
__attribute__((noreturn, format(printf, 1, 2)))
static void die(const char *fmt, ...) {
    char msg[1024];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(msg, sizeof msg, fmt, ap);
    va_end(ap);
    if (catching()) throw_value(val_str(msg, strlen(msg)), current_loc());
    fail_uncaught(msg, 1);
}

/* English name of a value's type, as error messages give it. */
static const char *type_english(ValType t) {
    switch (t) {
    case VAL_INT:  return "int";
    case VAL_DEC:  return "decimal";
    case VAL_BOOL: return "bool";
    case VAL_STR:  return "text";
    case VAL_LIST: return "list";
    case VAL_MAP:  return "map";
    case VAL_FUNC: return "function";
    case VAL_NONE: return "nothing";
    }
    return "?";
}

#define TN(v) val_type_name((v).type)
#define EN(v) type_english((v).type)

static bool need_bool(Value *v) {
    if (v->type != VAL_BOOL) die("condition must be a bool, got %s", EN(*v));
    return v->as.b;
}

__attribute__((noreturn))
static void type_error2(const char *op, Value *a, Value *b) {
    die("'%s' cannot take %s and %s", op, EN(*a), EN(*b));
}

__attribute__((noreturn))
static void type_error1(const char *op, Value *a) {
    die("'%s' cannot take %s", op, EN(*a));
}

__attribute__((noreturn))
static void range_error(int64_t idx) {
    die("index %lld out of range", (long long)idx);
}

__attribute__((noreturn))
static void arity_error(const char *name, int want, int got) {
    die("'%s' takes %d argument%s, got %d", name, want, want == 1 ? "" : "s", got);
}

/* ── Text buffer ── */

typedef struct { char *data; size_t len, cap; } Buf;

static void buf_add(Buf *b, const char *s, size_t n) {
    if (b->len + n + 1 > b->cap) {
        b->cap = (b->len + n + 1) * 2;
        b->data = realloc(b->data, b->cap);
    }
    memcpy(b->data + b->len, s, n);
    b->len += n;
    b->data[b->len] = '\0';
}

static void buf_str(Buf *b, const char *s) { buf_add(b, s, strlen(s)); }

static const char *DEVA_DIGITS[] = {"०", "१", "२", "३", "४", "५", "६", "७", "८", "९"};

static void buf_int(VM *vm, Buf *b, int64_t v) {
    char tmp[32];
    int n = snprintf(tmp, sizeof tmp, "%lld", (long long)v);
    if (!vm->deva_digits) { buf_add(b, tmp, (size_t)n); return; }
    for (int i = 0; i < n; i++) {
        if (tmp[i] >= '0' && tmp[i] <= '9') buf_str(b, DEVA_DIGITS[tmp[i] - '0']);
        else buf_add(b, &tmp[i], 1);
    }
}

/* The fewest digits that read back as x: plainly written when the exponent is -4 to 15
 * (with at least one digit after the point), else as d.ddde±NN
 * (sans_builtins.py: format_decimal). */
static void buf_dec(VM *vm, Buf *b, double x) {
    char tmp[400];
    int p = 1;
    for (; p <= 17; p++) {
        snprintf(tmp, sizeof tmp, "%.*e", p - 1, x);
        if (strtod(tmp, NULL) == x) break;
    }
    if (p > 17) p = 17;
    int exp = atoi(strchr(tmp, 'e') + 1);
    if (exp >= -4 && exp < 16) {
        int decimals = p - 1 - exp;
        snprintf(tmp, sizeof tmp, "%.*f", decimals > 1 ? decimals : 1, x);
    }
    for (char *c = tmp; *c; c++) {
        if (vm->deva_digits && *c >= '0' && *c <= '9') buf_str(b, DEVA_DIGITS[*c - '0']);
        else buf_add(b, c, 1);
    }
}

/* Text form of a value, as printed and as joined by '+'. */
static void format_value(VM *vm, Buf *b, Value *v, int depth) {
    switch (v->type) {
    case VAL_INT:  buf_int(vm, b, v->as.i); break;
    case VAL_DEC:  buf_dec(vm, b, v->as.d); break;
    case VAL_BOOL: buf_str(b, v->as.b ? "सत्य" : "असत्य"); break;
    case VAL_STR:  buf_add(b, v->as.str->data, v->as.str->len); break;
    case VAL_LIST:
        if (depth > 64) { buf_str(b, "[...]"); break; }
        buf_str(b, "[");
        for (size_t i = 0; i < v->as.list->count; i++) {
            if (i) buf_str(b, ", ");
            format_value(vm, b, &v->as.list->items[i], depth + 1);
        }
        buf_str(b, "]");
        break;
    case VAL_MAP:
        if (depth > 64) { buf_str(b, "{...}"); break; }
        buf_str(b, "{");
        for (size_t i = 0; i < v->as.map->count; i++) {
            if (i) buf_str(b, ", ");
            format_value(vm, b, &v->as.map->keys[i], depth + 1);
            buf_str(b, ": ");
            format_value(vm, b, &v->as.map->vals[i], depth + 1);
        }
        buf_str(b, "}");
        break;
    case VAL_FUNC: {
        FuncInfo *f = &vm->module->functions[v->as.fn->func_idx];
        buf_str(b, "<क्रिया ");
        buf_str(b, vm->module->strings[f->name_idx]);
        buf_str(b, ">");
        break;
    }
    case VAL_NONE: buf_str(b, "शून्यम्"); break;
    }
}

static Value value_to_str(VM *vm, Value *v) {
    Buf b = {0};
    buf_add(&b, "", 0);
    format_value(vm, &b, v, 0);
    Value r = val_str(b.data, b.len);
    free(b.data);
    return r;
}

/* ── UTF-8 helpers ── */

static int utf8_char_bytes(unsigned char c) {
    if (c < 0x80) return 1;
    if ((c & 0xE0) == 0xC0) return 2;
    if ((c & 0xF0) == 0xE0) return 3;
    if ((c & 0xF8) == 0xF0) return 4;
    return 1;
}

/* Byte offset of the char_idx-th character (clamped to the end). */
static size_t utf8_offset(const char *s, size_t byte_len, size_t char_idx) {
    size_t off = 0;
    for (size_t i = 0; i < char_idx && off < byte_len; i++)
        off += (size_t)utf8_char_bytes((unsigned char)s[off]);
    return off < byte_len ? off : byte_len;
}

static int64_t utf8_first_cp(const SansStr *s) {
    const unsigned char *d = (const unsigned char *)s->data;
    int n = utf8_char_bytes(d[0]);
    if ((size_t)n > s->len) return d[0];
    if (n == 1) return d[0];
    if (n == 2) return ((d[0] & 0x1F) << 6) | (d[1] & 0x3F);
    if (n == 3) return ((d[0] & 0x0F) << 12) | ((d[1] & 0x3F) << 6) | (d[2] & 0x3F);
    return ((d[0] & 0x07) << 18) | ((d[1] & 0x3F) << 12) | ((d[2] & 0x3F) << 6) | (d[3] & 0x3F);
}

static Value str_char_at(SansStr *s, size_t ci) {
    size_t off = utf8_offset(s->data, s->len, ci);
    size_t n = (size_t)utf8_char_bytes((unsigned char)s->data[off]);
    if (off + n > s->len) n = s->len - off;
    return val_str(s->data + off, n);
}

/* Integer from ASCII or Devanagari digits with an optional leading '-'. */
static int parse_int(const SansStr *s, int64_t *out) {
    const unsigned char *p = (const unsigned char *)s->data, *end = p + s->len;
    int neg = 0, digits = 0;
    uint64_t v = 0, limit = (uint64_t)INT64_MAX;
    if (p < end && *p == '-') { neg = 1; p++; limit += 1; }
    while (p < end) {
        int d;
        if (*p >= '0' && *p <= '9') { d = *p - '0'; p++; }
        else if (end - p >= 3 && p[0] == 0xE0 && p[1] == 0xA5 && p[2] >= 0xA6 && p[2] <= 0xAF) { d = p[2] - 0xA6; p += 3; }
        else return 0;
        if (v > (limit - (uint64_t)d) / 10) return 0;
        v = v * 10 + (uint64_t)d;
        digits++;
    }
    if (!digits) return 0;
    *out = neg ? (int64_t)(0 - v) : (int64_t)v;
    return 1;
}

/* A decimal from [-]digits[.digits], ASCII or Devanagari digits; 0 if s is not one. */
static int parse_decimal(const SansStr *s, double *out) {
    const unsigned char *p = (const unsigned char *)s->data, *end = p + s->len;
    char buf[512];
    size_t n = 0;
    int whole = 0, frac = 0, point = 0;
    if (p < end && *p == '-') { buf[n++] = '-'; p++; }
    while (p < end) {
        char c;
        if (*p >= '0' && *p <= '9') { c = (char)*p; p++; }
        else if (end - p >= 3 && p[0] == 0xE0 && p[1] == 0xA5 && p[2] >= 0xA6 && p[2] <= 0xAF) { c = (char)('0' + p[2] - 0xA6); p += 3; }
        else if (*p == '.' && !point) { c = '.'; point = 1; p++; }
        else return 0;
        if (c != '.') { if (point) frac++; else whole++; }
        if (n + 2 >= sizeof buf) return 0;
        buf[n++] = c;
    }
    buf[n] = 0;
    if (!whole || (point && !frac)) return 0;
    double x = strtod(buf, NULL);
    if (!isfinite(x)) return 0;
    *out = x;
    return 1;
}

static double checked_dec(double x) {
    if (!isfinite(x)) die("decimal overflow");
    return x;
}

/* ── Init/Free ── */

void vm_init(VM *vm, SanbModule *module, int argc, char **argv) {
    vm->module = module;
    vm->sp = 0;
    vm->frame_count = 0;
    vm->global_count = (int)module->global_count;
    vm->globals = calloc(vm->global_count ? (size_t)vm->global_count : 1, sizeof(Value));
    for (int i = 0; i < vm->global_count; i++)
        vm->globals[i] = val_none();
    for (int i = 0; i < STACK_MAX; i++)
        vm->stack[i] = val_none();
    vm->argc = argc;
    vm->argv = argv;
    vm->deva_digits = 0;
    vm->handler_count = 0;
    vm->catch_jmp = NULL;
    vm->abort_jmp = NULL;
}

void vm_free(VM *vm) {
    for (int i = 0; i < vm->global_count; i++)
        val_decref(&vm->globals[i]);
    for (int i = 0; i < vm->sp; i++)
        val_decref(&vm->stack[i]);
    free(vm->globals);
}

/* ── Stack ── */

static void push(VM *vm, Value v) {
    if (vm->sp >= STACK_MAX) die("stack overflow");
    vm->stack[vm->sp++] = v;
}

static Value pop(VM *vm) {
    if (vm->sp <= 0) die("invalid bytecode");
    Value v = vm->stack[--vm->sp];
    vm->stack[vm->sp] = val_none();
    return v;
}

#define PUSH(v) push(vm, (v))
#define POP() pop(vm)

#define READ_BYTE() (*frame->ip++)
#define READ_U16() (frame->ip += 2, (uint16_t)(frame->ip[-2] | (frame->ip[-1] << 8)))
#define READ_I32() (frame->ip += 4, (int32_t)((uint32_t)frame->ip[-4] | ((uint32_t)frame->ip[-3] << 8) | ((uint32_t)frame->ip[-2] << 16) | ((uint32_t)frame->ip[-1] << 24)))

static int64_t read_i64(uint8_t **ip) {
    int64_t v;
    memcpy(&v, *ip, 8);
    *ip += 8;
    return v;
}

static int64_t need_int(const char *op, Value *v) {
    if (v->type != VAL_INT) type_error1(op, v);
    return v->as.i;
}

static int64_t need_index(Value *v) {
    if (v->type != VAL_INT) die("index must be an int");
    return v->as.i;
}

static SansStr *need_str(const char *op, Value *v) {
    if (v->type != VAL_STR) type_error1(op, v);
    return v->as.str;
}

static void need_key(Value *v) {
    if (v->type != VAL_INT && v->type != VAL_STR) die("map keys must be int or text");
}

/* "key 'k' not found", built before the caller lets go of the key. */
static void missing_key_msg(VM *vm, Value *key, char *out, size_t n) {
    Value s = value_to_str(vm, key);
    snprintf(out, n, "key '%s' not found", s.as.str->data);
    val_decref(&s);
}

/* Position of key in m, or a runtime error (after releasing obj and key). */
static size_t map_lookup(VM *vm, Value *obj, Value *key) {
    need_key(key);
    long pos = sans_map_find(obj->as.map, key);
    if (pos < 0) {
        char msg[512];
        missing_key_msg(vm, key, msg, sizeof msg);
        val_decref(obj);
        val_decref(key);
        die("%s", msg);
    }
    return (size_t)pos;
}

static bool bytes_contain(const char *h, size_t hn, const char *n, size_t nn) {
    if (nn == 0) return true;
    for (size_t i = 0; i + nn <= hn; i++)
        if (memcmp(h + i, n, nn) == 0) return true;
    return false;
}

static int sort_cmp(const void *x, const void *y) {
    const Value *a = x, *b = y;
    if (a->type == VAL_INT) return (a->as.i > b->as.i) - (a->as.i < b->as.i);
    if (a->type == VAL_DEC) return (a->as.d > b->as.d) - (a->as.d < b->as.d);
    size_t n = a->as.str->len < b->as.str->len ? a->as.str->len : b->as.str->len;
    int c = memcmp(a->as.str->data, b->as.str->data, n);
    if (c) return c;
    return (a->as.str->len > b->as.str->len) - (a->as.str->len < b->as.str->len);
}

static Value *slot_at(VM *vm, CallFrame *frame, uint16_t slot) {
    if ((frame->slots - vm->stack) + slot >= STACK_MAX) die("invalid bytecode");
    return &frame->slots[slot];
}

/* Ordering of two ints, two decimals or two strings (by code point). */
static int compare(const char *op, Value *a, Value *b) {
    if (a->type == VAL_INT && b->type == VAL_INT)
        return (a->as.i > b->as.i) - (a->as.i < b->as.i);
    if (a->type == VAL_DEC && b->type == VAL_DEC)
        return (a->as.d > b->as.d) - (a->as.d < b->as.d);
    if (a->type == VAL_STR && b->type == VAL_STR) {
        size_t n = a->as.str->len < b->as.str->len ? a->as.str->len : b->as.str->len;
        int c = memcmp(a->as.str->data, b->as.str->data, n);
        if (c) return c;
        return (a->as.str->len > b->as.str->len) - (a->as.str->len < b->as.str->len);
    }
    type_error2(op, a, b);
}

static Value list_of_strs(const char *a, const char *b, const char *c) {
    SansList *l = sans_list_new();
    if (a) sans_list_append_owned(l, val_str(a, strlen(a)));
    if (b) sans_list_append_owned(l, val_str(b, strlen(b)));
    if (c) sans_list_append_owned(l, val_str(c, strlen(c)));
    return val_list_take(l);
}

/* ── Properties (obj स्य name) ── */

/* s divided at every delim; an empty delim gives the characters. */
static Value split_text(Value *str, Value *delim, const char *op) {
    SansStr *s = need_str(op, str);
    SansStr *d = need_str(op, delim);
    SansList *l = sans_list_new();
    if (d->len == 0) {
        for (size_t off = 0; off < s->len; ) {
            size_t n = (size_t)utf8_char_bytes((unsigned char)s->data[off]);
            if (off + n > s->len) n = s->len - off;
            sans_list_append_owned(l, val_str(s->data + off, n));
            off += n;
        }
    } else {
        size_t start = 0, i = 0;
        while (i + d->len <= s->len) {
            if (memcmp(s->data + i, d->data, d->len) == 0) {
                sans_list_append_owned(l, val_str(s->data + start, i - start));
                i += d->len;
                start = i;
            } else i++;
        }
        sans_list_append_owned(l, val_str(s->data + start, s->len - start));
    }
    return val_list_take(l);
}

#define IS(name) (strcmp(prop, name) == 0)
#define ARITY(n) do { if (argc != (n)) arity_error(prop, (n), argc); } while (0)

static Value prop_get(VM *vm, Value *obj, const char *prop, Value *args, int argc) {
    if (IS("पाठरूपम्")) {
        ARITY(0);
        return value_to_str(vm, obj);
    }
    if (IS("दीर्घता") && (obj->type == VAL_STR || obj->type == VAL_LIST || obj->type == VAL_MAP)) {
        ARITY(0);
        return val_int(obj->type == VAL_STR ? (int64_t)obj->as.str->char_len
                       : obj->type == VAL_LIST ? (int64_t)obj->as.list->count : (int64_t)obj->as.map->count);
    }
    if (IS("प्राप्य") && (obj->type == VAL_MAP || obj->type == VAL_LIST)) {
        ARITY(2);
        Value *found = NULL;
        if (obj->type == VAL_MAP) {
            need_key(&args[0]);
            long pos = sans_map_find(obj->as.map, &args[0]);
            if (pos >= 0) found = &obj->as.map->vals[pos];
        } else {
            int64_t i = need_index(&args[0]);
            if (i >= 0 && (size_t)i < obj->as.list->count) found = &obj->as.list->items[i];
        }
        Value r = found ? *found : args[1];
        val_incref(&r);
        return r;
    }
    if (obj->type == VAL_MAP) {
        SansMap *m = obj->as.map;
        if (IS("कुञ्जिकाः") || IS("मूल्यानि")) {
            ARITY(0);
            Value *src = IS("कुञ्जिकाः") ? m->keys : m->vals;
            SansList *l = sans_list_new();
            for (size_t i = 0; i < m->count; i++) sans_list_append(l, src[i]);
            return val_list_take(l);
        }
        if (IS("अस्ति")) {
            ARITY(1);
            need_key(&args[0]);
            return val_bool(sans_map_find(m, &args[0]) >= 0);
        }
    }
    if (obj->type == VAL_LIST) {
        SansList *l = obj->as.list;
        if (IS("अस्ति") || IS("अन्वेषय")) {
            ARITY(1);
            int64_t at = -1;
            for (size_t i = 0; i < l->count && at < 0; i++)
                if (val_equal(&l->items[i], &args[0])) at = (int64_t)i;
            return IS("अस्ति") ? val_bool(at >= 0) : val_int(at);
        }
        if (IS("संयोजय")) {
            ARITY(1);
            SansStr *sep = need_str(prop, &args[0]);
            Buf b = {0};
            buf_add(&b, "", 0);
            for (size_t i = 0; i < l->count; i++) {
                if (i) buf_add(&b, sep->data, sep->len);
                format_value(vm, &b, &l->items[i], 0);
            }
            Value r = val_str(b.data, b.len);
            free(b.data);
            return r;
        }
        if (IS("क्रमितम्")) {
            ARITY(0);
            if (l->count) {
                ValType t = l->items[0].type;
                for (size_t i = 0; i < l->count; i++)
                    if ((t != VAL_INT && t != VAL_DEC && t != VAL_STR) || l->items[i].type != t)
                        type_error1(prop, &l->items[i]);
            }
            SansList *r = sans_list_new();
            for (size_t i = 0; i < l->count; i++) sans_list_append(r, l->items[i]);
            qsort(r->items, r->count, sizeof(Value), sort_cmp);
            return val_list_take(r);
        }
        if (IS("विपरीतम्")) {
            ARITY(0);
            SansList *r = sans_list_new();
            for (size_t i = l->count; i > 0; i--) sans_list_append(r, l->items[i - 1]);
            return val_list_take(r);
        }
        if (IS("उपसूची")) {
            ARITY(2);
            int64_t a = need_index(&args[0]), b = need_index(&args[1]);
            if (a < 0 || (size_t)a > l->count) range_error(a);
            if (b < a || (size_t)b > l->count) range_error(b);
            SansList *r = sans_list_new();
            for (int64_t i = a; i < b; i++) sans_list_append(r, l->items[i]);
            return val_list_take(r);
        }
    }
    if (obj->type == VAL_STR) {
        SansStr *s = obj->as.str;
        if (IS("अस्ति")) {
            ARITY(1);
            SansStr *n = need_str(prop, &args[0]);
            return val_bool(bytes_contain(s->data, s->len, n->data, n->len));
        }
        if (IS("आरभते") || IS("समाप्यते")) {
            ARITY(1);
            SansStr *n = need_str(prop, &args[0]);
            if (n->len > s->len) return val_bool(false);
            size_t at = IS("आरभते") ? 0 : s->len - n->len;
            return val_bool(memcmp(s->data + at, n->data, n->len) == 0);
        }
        if (IS("विभाजय")) {
            ARITY(1);
            return split_text(obj, &args[0], prop);
        }
        if (IS("रिक्तहीनम्")) {
            ARITY(0);
            size_t a = 0, b = s->len;
            while (a < b && strchr(" \t\n\r", s->data[a])) a++;
            while (b > a && strchr(" \t\n\r", s->data[b - 1])) b--;
            return val_str(s->data + a, b - a);
        }
        if (IS("प्रतिस्थापय")) {
            ARITY(2);
            SansStr *o = need_str(prop, &args[0]), *n = need_str(prop, &args[1]);
            if (o->len == 0) die("'प्रतिस्थापय' cannot replace empty text");
            Buf b = {0};
            buf_add(&b, "", 0);
            size_t i = 0;
            while (i < s->len) {
                if (i + o->len <= s->len && memcmp(s->data + i, o->data, o->len) == 0) {
                    buf_add(&b, n->data, n->len);
                    i += o->len;
                } else buf_add(&b, s->data + i++, 1);
            }
            Value r = val_str(b.data, b.len);
            free(b.data);
            return r;
        }
        if (strcmp(prop, "उपपाठः") == 0) {
            if (argc != 2) arity_error(prop, 2, argc);
            int64_t a = need_index(&args[0]), b = need_index(&args[1]);
            if (a < 0 || (size_t)a > s->char_len) range_error(a);
            if (b < a || (size_t)b > s->char_len) range_error(b);
            size_t bs = utf8_offset(s->data, s->len, (size_t)a);
            size_t be = utf8_offset(s->data, s->len, (size_t)b);
            return val_str(s->data + bs, be - bs);
        }
        if (strcmp(prop, "अन्वेषय") == 0) {
            if (argc != 1) arity_error(prop, 1, argc);
            SansStr *needle = need_str(prop, &args[0]);
            if (needle->len == 0) return val_int(0);
            for (size_t i = 0; i + needle->len <= s->len; i++)
                if (memcmp(s->data + i, needle->data, needle->len) == 0)
                    return val_int((int64_t)sans_str_charlen(s->data, i));
            return val_int(-1);
        }
        if (strcmp(prop, "वर्णाङ्कः") == 0) {
            if (argc != 0) arity_error(prop, 0, argc);
            if (s->len == 0) range_error(0);
            return val_int(utf8_first_cp(s));
        }
        if (strcmp(prop, "अक्षराणि") == 0) {
            if (argc != 0) arity_error(prop, 0, argc);
            size_t *starts = malloc(sizeof(size_t) * (s->char_len + 1));
            size_t n = akshara_bounds(s->data, s->len, starts, s->char_len + 1);
            SansList *l = sans_list_new();
            for (size_t i = 0; i < n; i++) {
                size_t end = i + 1 < n ? starts[i + 1] : s->len;
                sans_list_append_owned(l, val_str(s->data + starts[i], end - starts[i]));
            }
            free(starts);
            return val_list_take(l);
        }
    }
    die("%s has no property '%s'", EN(*obj), prop);
}

/* ── Main execution loop ── */

int vm_run(VM *vm) {
    SanbModule *mod = vm->module;
    g_vm = vm;

    FuncInfo *entry_fn = &mod->functions[mod->entry_point];
    CallFrame *frame = &vm->frames[vm->frame_count++];
    frame->func = entry_fn;
    frame->fn = NULL;
    frame->ip = mod->code + entry_fn->code_offset;
    frame->slots = vm->stack;

    jmp_buf catch_point;
    vm->catch_jmp = &catch_point;
    if (setjmp(catch_point)) frame = &vm->frames[vm->frame_count - 1];

    for (;;) {
        uint8_t op = READ_BYTE();
        switch (op) {

        case OP_PUSH_INT: PUSH(val_int(read_i64(&frame->ip))); break;

        case OP_PUSH_STR: {
            uint16_t idx = READ_U16();
            PUSH(val_str(mod->strings[idx], mod->str_lens[idx]));
            break;
        }

        case OP_PUSH_SMALL: PUSH(val_int((int8_t)READ_BYTE())); break;
        case OP_PUSH_DEC:   PUSH(val_dec(strtod(mod->strings[READ_U16()], NULL))); break;
        case OP_PUSH_TRUE:  PUSH(val_bool(true));  break;
        case OP_PUSH_FALSE: PUSH(val_bool(false)); break;
        case OP_PUSH_NONE:  PUSH(val_none());      break;

        case OP_POP: { Value v = POP(); val_decref(&v); break; }

        case OP_DUP: {
            if (vm->sp <= 0) die("invalid bytecode");
            Value v = vm->stack[vm->sp - 1];
            val_incref(&v);
            PUSH(v);
            break;
        }

        /* ── Arithmetic ── */

        case OP_ADD: {
            Value b = POP(), a = POP();
            if (a.type == VAL_STR || b.type == VAL_STR) {
                Buf buf = {0};
                buf_add(&buf, "", 0);
                format_value(vm, &buf, &a, 0);
                format_value(vm, &buf, &b, 0);
                val_decref(&a); val_decref(&b);
                PUSH(val_str(buf.data, buf.len));
                free(buf.data);
            } else if (a.type == VAL_DEC && b.type == VAL_DEC) {
                PUSH(val_dec(checked_dec(a.as.d + b.as.d)));
            } else {
                int64_t r;
                if (a.type != VAL_INT || b.type != VAL_INT) type_error2("+", &a, &b);
                if (__builtin_add_overflow(a.as.i, b.as.i, &r)) die("integer overflow");
                PUSH(val_int(r));
            }
            break;
        }

        case OP_SUB: case OP_MUL: case OP_DIV: case OP_MOD: {
            static const char *names[] = {"-", "*", "/", "%"};
            const char *name = names[op - OP_SUB];
            Value b = POP(), a = POP();
            if (a.type == VAL_DEC && b.type == VAL_DEC) {
                double x = a.as.d, y = b.as.d;
                if ((op == OP_DIV || op == OP_MOD) && y == 0) die("division by zero");
                PUSH(val_dec(checked_dec(op == OP_SUB ? x - y : op == OP_MUL ? x * y
                                         : op == OP_DIV ? x / y : fmod(x, y))));
                break;
            }
            if (a.type != VAL_INT || b.type != VAL_INT) type_error2(name, &a, &b);
            int64_t x = a.as.i, y = b.as.i, r = 0;
            int overflow = 0;
            if (op == OP_SUB) overflow = __builtin_sub_overflow(x, y, &r);
            else if (op == OP_MUL) overflow = __builtin_mul_overflow(x, y, &r);
            else {
                if (y == 0) die("division by zero");
                if (x == INT64_MIN && y == -1) { overflow = op == OP_DIV; r = 0; }
                else r = op == OP_DIV ? x / y : x % y;
            }
            if (overflow) die("integer overflow");
            PUSH(val_int(r));
            break;
        }

        case OP_NEG: {
            Value a = POP();
            if (a.type == VAL_DEC) { PUSH(val_dec(-a.as.d)); break; }
            int64_t x = need_int("-", &a);
            if (x == INT64_MIN) die("integer overflow");
            PUSH(val_int(-x));
            break;
        }

        /* ── Comparison ── */

        case OP_EQ: case OP_NEQ: {
            Value b = POP(), a = POP();
            bool r = val_equal(&a, &b);
            val_decref(&a); val_decref(&b);
            PUSH(val_bool(op == OP_EQ ? r : !r));
            break;
        }

        case OP_LT: case OP_GT: case OP_LTE: case OP_GTE: {
            static const char *names[] = {"<", ">", "<=", ">="};
            Value b = POP(), a = POP();
            int c = compare(names[op - OP_LT], &a, &b);
            val_decref(&a); val_decref(&b);
            bool r = op == OP_LT ? c < 0 : op == OP_GT ? c > 0 : op == OP_LTE ? c <= 0 : c >= 0;
            PUSH(val_bool(r));
            break;
        }

        case OP_NOT: { Value a = POP(); bool r = !need_bool(&a); val_decref(&a); PUSH(val_bool(r)); break; }

        /* ── Variables ── */

        case OP_LOAD_LOCAL: {
            Value v = *slot_at(vm, frame, READ_U16());
            val_incref(&v);
            PUSH(v);
            break;
        }

        case OP_STORE_LOCAL: {
            Value *slot = slot_at(vm, frame, READ_U16());
            Value v = POP();
            val_decref(slot);
            *slot = v;
            break;
        }

        case OP_LOAD_GLOBAL: {
            uint16_t g = READ_U16();
            Value v = vm->globals[g];
            if (v.type == VAL_NONE) {
                /* a module's names are stored as "<module>·<name>": name only the part written */
                const char *name = mod->strings[mod->global_names[g]], *dot = strstr(name, "·");
                die("'%s' is used before it is set", dot && dot != name ? dot + strlen("·") : name);
            }
            val_incref(&v);
            PUSH(v);
            break;
        }

        case OP_STORE_GLOBAL: {
            uint16_t g = READ_U16();
            Value v = POP();
            val_decref(&vm->globals[g]);
            vm->globals[g] = v;
            break;
        }

        /* ── Control flow ── */

        case OP_JMP: case OP_LOOP: { int32_t off = READ_I32(); frame->ip += off; break; }

        case OP_TRY_BEGIN: {
            int32_t off = READ_I32();
            if (vm->handler_count >= HANDLERS_MAX) die("too many nested प्रयत्नः blocks");
            vm->handlers[vm->handler_count++] = (Handler){vm->frame_count - 1, vm->sp, frame->ip + off};
            break;
        }

        case OP_TRY_END:
            if (vm->handler_count == 0 || vm->handlers[vm->handler_count - 1].frame != vm->frame_count - 1)
                die("invalid bytecode");
            vm->handler_count--;
            break;

        case OP_ERR_LOC: PUSH(val_int(vm->throw_loc)); break;

        case OP_RETHROW: {
            Value loc = POP(), v = POP();
            int at = loc.type == VAL_INT && loc.as.i > 0 && loc.as.i <= (int64_t)mod->line_count ? (int)loc.as.i : 0;
            if (catching()) throw_value(v, at);
            Value s = value_to_str(vm, &v);
            fflush(stdout);
            fputs("error: ", stderr);
            print_loc(at);
            fputs(s.as.str->data, stderr);
            fputc('\n', stderr);
            if (vm->abort_jmp) longjmp(*vm->abort_jmp, 1);
            exit(1);
        }

        case OP_JMP_IF_FALSE: case OP_JMP_IF_TRUE: {
            int32_t off = READ_I32();
            Value v = POP();
            if (need_bool(&v) == (op == OP_JMP_IF_TRUE)) frame->ip += off;
            val_decref(&v);
            break;
        }

        /* ── Functions ── */

        case OP_MAKE_FUNC: {
            uint16_t idx = READ_U16();
            uint8_t ncap = READ_BYTE();
            if (vm->sp < ncap) die("invalid bytecode");
            SansFunc *f = sans_func_new(idx, ncap);
            for (int i = ncap - 1; i >= 0; i--) f->caps[i] = POP();
            PUSH(((Value){.type = VAL_FUNC, .as.fn = f}));
            break;
        }

        case OP_LOAD_CAPTURE: {
            uint8_t idx = READ_BYTE();
            if (!frame->fn || idx >= frame->fn->ncap) die("invalid bytecode");
            Value v = frame->fn->caps[idx];
            val_incref(&v);
            PUSH(v);
            break;
        }

        case OP_LOAD_SELF: {
            if (!frame->fn) die("invalid bytecode");
            Value v = {.type = VAL_FUNC, .as.fn = frame->fn};
            val_incref(&v);
            PUSH(v);
            break;
        }

        case OP_CALL: {
            uint8_t argc = READ_BYTE();
            if (vm->sp < argc + 1) die("invalid bytecode");
            Value fn_val = POP();
            if (fn_val.type != VAL_FUNC) die("cannot call %s", EN(fn_val));
            FuncInfo *callee = &mod->functions[fn_val.as.fn->func_idx];
            if (argc != callee->arity)
                arity_error(mod->strings[callee->name_idx], callee->arity, argc);
            if (vm->frame_count >= FRAMES_MAX) die("call depth limit (1024) exceeded");
            CallFrame *nf = &vm->frames[vm->frame_count++];
            nf->func = callee;
            nf->fn = fn_val.as.fn;   /* the frame owns this reference */
            nf->ip = mod->code + callee->code_offset;
            nf->slots = &vm->stack[vm->sp - argc];
            frame = nf;
            break;
        }

        case OP_RETURN: {
            /* प्रयत्नः blocks still open in this frame end with it */
            while (vm->handler_count && vm->handlers[vm->handler_count - 1].frame >= vm->frame_count - 1)
                vm->handler_count--;
            Value result = POP();
            Value *base = frame->slots;
            while (&vm->stack[vm->sp] > base) { Value v = POP(); val_decref(&v); }
            if (frame->fn) { Value f = {.type = VAL_FUNC, .as.fn = frame->fn}; val_decref(&f); }
            vm->frame_count--;
            if (vm->frame_count == 0) { val_decref(&result); return 0; }
            frame = &vm->frames[vm->frame_count - 1];
            PUSH(result);
            break;
        }

        /* ── Built-in operations ── */

        case OP_PRINT: {
            Value v = POP();
            Buf b = {0};
            buf_add(&b, "", 0);
            format_value(vm, &b, &v, 0);
            buf_add(&b, "\n", 1);
            fwrite(b.data, 1, b.len, stdout);
            free(b.data);
            val_decref(&v);
            break;
        }

        case OP_EXIT: {
            Value v = POP();
            int64_t code = need_int("निर्गम्यताम्", &v);
            fflush(stdout);
            return (int)code;
        }

        case OP_APPEND: {
            Value val = POP(), lst = POP();
            if (lst.type != VAL_LIST) die("'योजयतु' needs a list");
            sans_list_append_owned(lst.as.list, val);
            val_decref(&lst);
            break;
        }

        case OP_INDEX_GET: {
            Value idx = POP(), obj = POP();
            if (obj.type == VAL_MAP) {
                Value r = obj.as.map->vals[map_lookup(vm, &obj, &idx)];
                val_incref(&r);
                val_decref(&obj); val_decref(&idx);
                PUSH(r);
                break;
            }
            if (obj.type != VAL_LIST && obj.type != VAL_STR) die("cannot index %s", EN(obj));
            int64_t i = need_index(&idx);
            size_t n = obj.type == VAL_LIST ? obj.as.list->count : obj.as.str->char_len;
            if (i < 0 || (size_t)i >= n) range_error(i);
            Value r;
            if (obj.type == VAL_LIST) { r = obj.as.list->items[i]; val_incref(&r); }
            else r = str_char_at(obj.as.str, (size_t)i);
            val_decref(&obj);
            PUSH(r);
            break;
        }

        case OP_INDEX_SET: {
            Value idx = POP(), obj = POP(), val = POP();
            if (obj.type == VAL_MAP) {
                need_key(&idx);
                sans_map_set(obj.as.map, idx, val);
                val_decref(&obj);
                break;
            }
            if (obj.type != VAL_LIST) die("cannot index %s", EN(obj));
            int64_t i = need_index(&idx);
            if (i < 0 || (size_t)i >= obj.as.list->count) range_error(i);
            val_decref(&obj.as.list->items[i]);
            obj.as.list->items[i] = val;
            val_decref(&obj);
            break;
        }

        case OP_LIST_NEW: {
            uint16_t count = READ_U16();
            if (vm->sp < count) die("invalid bytecode");
            SansList *l = sans_list_new();
            int base = vm->sp - count;
            for (int i = 0; i < count; i++) {
                sans_list_append_owned(l, vm->stack[base + i]);
                vm->stack[base + i] = val_none();
            }
            vm->sp = base;
            PUSH(val_list_take(l));
            break;
        }

        case OP_MAP_NEW: {
            uint16_t count = READ_U16();
            if (vm->sp < 2 * count) die("invalid bytecode");
            int base = vm->sp - 2 * count;
            SansMap *m = sans_map_new();
            Value mv = val_map_take(m);
            for (int i = 0; i < count; i++) {
                Value *k = &vm->stack[base + 2 * i], *v = &vm->stack[base + 2 * i + 1];
                if (k->type != VAL_INT && k->type != VAL_STR) { val_decref(&mv); need_key(k); }
                sans_map_set(m, *k, *v);
                *k = val_none();
                *v = val_none();
            }
            vm->sp = base;
            PUSH(mv);
            break;
        }

        case OP_REMOVE: {
            Value key = POP(), obj = POP();
            if (obj.type == VAL_MAP) {
                sans_map_remove(obj.as.map, map_lookup(vm, &obj, &key));
                val_decref(&key);
            } else if (obj.type == VAL_LIST) {
                SansList *l = obj.as.list;
                int64_t i = need_index(&key);
                if (i < 0 || (size_t)i >= l->count) { val_decref(&obj); range_error(i); }
                val_decref(&l->items[i]);
                memmove(&l->items[i], &l->items[i + 1], sizeof(Value) * (l->count - (size_t)i - 1));
                l->count--;
            } else {
                val_decref(&key); val_decref(&obj);
                die("'अपनयतु' needs a list or a map");
            }
            val_decref(&obj);
            break;
        }

        case OP_ITER_LEN: {
            Value v = POP();
            int64_t n;
            if (v.type == VAL_LIST) n = (int64_t)v.as.list->count;
            else if (v.type == VAL_MAP) n = (int64_t)v.as.map->count;
            else if (v.type == VAL_STR) n = (int64_t)v.as.str->char_len;
            else if (v.type == VAL_INT) n = v.as.i > 0 ? v.as.i : 0;
            else die("cannot iterate over %s", EN(v));
            val_decref(&v);
            PUSH(val_int(n));
            break;
        }

        case OP_ITER_GET: {
            Value idx = POP(), obj = POP();
            Value r;
            if (idx.type != VAL_INT || idx.as.i < 0) die("invalid bytecode");
            if (obj.type == VAL_LIST && (size_t)idx.as.i >= obj.as.list->count) die("invalid bytecode");
            if (obj.type == VAL_STR && (size_t)idx.as.i >= obj.as.str->char_len) die("invalid bytecode");
            if (obj.type == VAL_MAP && (size_t)idx.as.i >= obj.as.map->count) die("invalid bytecode");
            if (obj.type != VAL_INT && obj.type != VAL_LIST && obj.type != VAL_STR && obj.type != VAL_MAP) die("invalid bytecode");
            if (obj.type == VAL_INT) r = idx;
            else if (obj.type == VAL_MAP) { r = obj.as.map->keys[idx.as.i]; val_incref(&r); }
            else if (obj.type == VAL_LIST) { r = obj.as.list->items[idx.as.i]; val_incref(&r); }
            else r = str_char_at(obj.as.str, (size_t)idx.as.i);
            val_decref(&obj);
            PUSH(r);
            break;
        }

        case OP_PROP_GET: {
            uint16_t name_idx = READ_U16();
            uint8_t argc = READ_BYTE();
            if (argc > 8 || vm->sp < argc + 1) die("invalid bytecode");
            Value args[8];
            for (int i = argc - 1; i >= 0; i--) args[i] = POP();
            Value obj = POP();
            Value r = prop_get(vm, &obj, mod->strings[name_idx], args, argc);
            for (int i = 0; i < argc; i++) val_decref(&args[i]);
            val_decref(&obj);
            PUSH(r);
            break;
        }

        case OP_SPLIT: {
            Value delim = POP(), str = POP();
            Value r = split_text(&str, &delim, "विभज्यताम्");
            val_decref(&str); val_decref(&delim);
            PUSH(r);
            break;
        }

        case OP_FILE_READ: {
            Value path = POP();
            SansStr *p = need_str("सञ्चिका_पढ़", &path);
            FILE *fp = fopen(p->data, "rb");
            if (!fp) die("cannot read file: %s", p->data);
            Buf b = {0};
            buf_add(&b, "", 0);
            char chunk[65536];
            size_t n;
            while ((n = fread(chunk, 1, sizeof chunk, fp)) > 0) buf_add(&b, chunk, n);
            fclose(fp);
            val_decref(&path);
            PUSH(val_str(b.data, b.len));
            free(b.data);
            break;
        }

        case OP_FILE_WRITE: {
            Value data = POP(), path = POP();
            SansStr *p = need_str("सञ्चिका_लिख", &path);
            FILE *fp = fopen(p->data, "wb");
            if (!fp) die("cannot write file: %s", p->data);
            if (data.type == VAL_LIST) {
                for (size_t i = 0; i < data.as.list->count; i++) {
                    uint8_t byte = (uint8_t)(need_int("सञ्चिका_लिख", &data.as.list->items[i]) & 0xFF);
                    fwrite(&byte, 1, 1, fp);
                }
            } else {
                Value s = value_to_str(vm, &data);
                fwrite(s.as.str->data, 1, s.as.str->len, fp);
                val_decref(&s);
            }
            fclose(fp);
            val_decref(&path); val_decref(&data);
            PUSH(val_int(0));
            break;
        }

        case OP_CHARCODE: {
            Value v = POP();
            SansStr *s = need_str("वर्णाङ्क", &v);
            int64_t cp = s->len ? utf8_first_cp(s) : 0;
            val_decref(&v);
            PUSH(val_int(cp));
            break;
        }

        case OP_FROMCHARCODE: {
            Value v = POP();
            int64_t cp = need_int("अंकवर्ण", &v);
            if (cp < 0 || cp > 0x10FFFF || (cp >= 0xD800 && cp <= 0xDFFF)) die("'अंकवर्ण': invalid code point %lld", (long long)cp);
            char buf[4];
            int len;
            if (cp < 0x80) { buf[0] = (char)cp; len = 1; }
            else if (cp < 0x800) { buf[0] = (char)(0xC0 | (cp >> 6)); buf[1] = (char)(0x80 | (cp & 0x3F)); len = 2; }
            else if (cp < 0x10000) { buf[0] = (char)(0xE0 | (cp >> 12)); buf[1] = (char)(0x80 | ((cp >> 6) & 0x3F)); buf[2] = (char)(0x80 | (cp & 0x3F)); len = 3; }
            else { buf[0] = (char)(0xF0 | (cp >> 18)); buf[1] = (char)(0x80 | ((cp >> 12) & 0x3F)); buf[2] = (char)(0x80 | ((cp >> 6) & 0x3F)); buf[3] = (char)(0x80 | (cp & 0x3F)); len = 4; }
            PUSH(val_str(buf, (size_t)len));
            break;
        }

        case OP_TO_STR: {
            Value v = POP();
            Value s = value_to_str(vm, &v);
            val_decref(&v);
            PUSH(s);
            break;
        }

        case OP_TO_INT: {
            Value v = POP();
            int64_t r;
            if (v.type == VAL_INT) r = v.as.i;
            else if (v.type == VAL_STR) {
                if (!parse_int(v.as.str, &r)) die("'%s' is not an integer", v.as.str->data);
            } else type_error1("अभि_पाठ", &v);
            val_decref(&v);
            PUSH(val_int(r));
            break;
        }

        case OP_TYPE_OF: {
            Value v = POP();
            const char *t = TN(v);
            val_decref(&v);
            PUSH(val_str(t, strlen(t)));
            break;
        }

        case OP_STR_BYTE: {
            Value idx = POP(), str = POP();
            SansStr *s = need_str("बाइट_मान", &str);
            int64_t i = need_index(&idx);
            int64_t r = (i >= 0 && (size_t)i < s->len) ? (uint8_t)s->data[i] : -1;
            val_decref(&str);
            PUSH(val_int(r));
            break;
        }

        case OP_STR_BYTE_LEN: {
            Value v = POP();
            int64_t n = (int64_t)need_str("बाइट_दीर्घता", &v)->len;
            val_decref(&v);
            PUSH(val_int(n));
            break;
        }

        case OP_BYTES_TO_STR: {
            Value lst = POP();
            if (lst.type != VAL_LIST) type_error1("बाइट_पाठ", &lst);
            SansList *l = lst.as.list;
            char *buf = malloc(l->count + 1);
            for (size_t i = 0; i < l->count; i++)
                buf[i] = (char)(need_int("बाइट_पाठ", &l->items[i]) & 0xFF);
            PUSH(val_str(buf, l->count));
            free(buf);
            val_decref(&lst);
            break;
        }

        case OP_ARGV: {
            SansList *l = sans_list_new();
            for (int i = 0; i < vm->argc; i++)
                sans_list_append_owned(l, val_str(vm->argv[i], strlen(vm->argv[i])));
            PUSH(val_list_take(l));
            break;
        }

        case OP_ERROR: {
            Value v = POP();
            if (catching()) throw_value(v, 0);
            /* a program's own error message is printed as given, with no location */
            Value s = value_to_str(vm, &v);
            fail_uncaught(s.as.str->data, 0);
        }

        case OP_STR_CHAR: {
            Value idx = POP(), str = POP();
            SansStr *s = need_str("वर्ण", &str);
            int64_t ci = need_index(&idx);
            Value r = (ci < 0 || (size_t)ci >= s->char_len) ? val_str("", 0) : str_char_at(s, (size_t)ci);
            val_decref(&str);
            PUSH(r);
            break;
        }

        /* ── Grammar ── */

        case OP_VIBHAKTI: {
            Value word = POP();
            SansStr *w = need_str("विभक्ति", &word);
            size_t stem_len;
            const char *vib = vibhakti_split(w->data, w->len, &stem_len);
            SansList *r = sans_list_new();
            sans_list_append_owned(r, val_str(w->data, stem_len));
            sans_list_append_owned(r, val_str(vib, strlen(vib)));
            val_decref(&word);
            PUSH(val_list_take(r));
            break;
        }

        case OP_SANDHI: {
            Value w2 = POP(), w1 = POP();
            SansStr *a = need_str("सन्धि", &w1), *b = need_str("सन्धि", &w2);
            size_t slen = 0;
            char *joined = sandhi_forward(a->data, a->len, b->data, b->len, &slen);
            if (joined) {
                PUSH(val_str(joined, slen));
                free(joined);
            } else {
                Buf buf = {0};
                buf_add(&buf, a->data, a->len);
                buf_add(&buf, " ", 1);
                buf_add(&buf, b->data, b->len);
                PUSH(val_str(buf.data, buf.len));
                free(buf.data);
            }
            val_decref(&w1); val_decref(&w2);
            break;
        }

        case OP_VERB_FORM: {
            Value word = POP();
            SansStr *w = need_str("क्रियारूप", &word);
            const char *lemma, *lakara;
            Value r = verb_form_lookup(w->data, w->len, &lemma, &lakara)
                ? list_of_strs(lemma, lakara, NULL) : list_of_strs(NULL, NULL, NULL);
            val_decref(&word);
            PUSH(r);
            break;
        }

        case OP_SAMASA: {
            Value word = POP();
            SansStr *w = need_str("समास", &word);
            const char *left, *right, *type;
            Value r = samasa_lookup(w->data, w->len, &left, &right, &type)
                ? list_of_strs(left, right, type) : list_of_strs(NULL, NULL, NULL);
            val_decref(&word);
            PUSH(r);
            break;
        }

        case OP_DEVA_DIGITS: vm->deva_digits = 1; break;

        case OP_TIMES:
            if (vm->sp <= 0) die("invalid bytecode");
            if (vm->stack[vm->sp - 1].type != VAL_INT) die("'वारम्' needs int, got %s", EN(vm->stack[vm->sp - 1]));
            break;

        case OP_TO_DEC: {
            Value v = POP();
            double r = 0;
            if (v.type == VAL_DEC) r = v.as.d;
            else if (v.type == VAL_INT) r = (double)v.as.i;
            else if (v.type == VAL_STR) {
                if (!parse_decimal(v.as.str, &r)) die("'%s' is not a decimal", v.as.str->data);
            } else type_error1("दशमलव", &v);
            val_decref(&v);
            PUSH(val_dec(r));
            break;
        }

        case OP_TO_WHOLE: {
            Value v = POP();
            if (v.type == VAL_INT) { PUSH(v); break; }
            if (v.type != VAL_DEC) type_error1("पूर्णम्", &v);
            if (!(v.as.d >= -9223372036854775808.0 && v.as.d < 9223372036854775808.0)) die("integer overflow");
            PUSH(val_int((int64_t)v.as.d));
            break;
        }

        case OP_HALT:
            fflush(stdout);
            return 0;

        default:
            die("invalid bytecode");
        }
    }
}
