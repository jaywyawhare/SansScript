/* SansScript VM: .sanb file loader and bytecode verifier */
#include "loader.h"
#include "opcodes.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static const uint8_t MAGIC[] = {0xE0, 0xA4, 0xB8, 0xE0, 0xA4, 0x82};  /* "सं" */
#define MAGIC_LEN 6

typedef struct {
    const uint8_t *p;
    size_t left;
    int ok;
} Reader;

static int take(Reader *r, void *out, size_t n) {
    if (!r->ok || r->left < n) { r->ok = 0; return 0; }
    if (out) memcpy(out, r->p, n);
    r->p += n;
    r->left -= n;
    return 1;
}

static uint16_t read_u16(Reader *r) {
    uint8_t b[2] = {0, 0};
    take(r, b, 2);
    return (uint16_t)(b[0] | (b[1] << 8));
}

static uint32_t read_u32(Reader *r) {
    uint8_t b[4] = {0, 0, 0, 0};
    take(r, b, 4);
    return (uint32_t)b[0] | ((uint32_t)b[1] << 8) | ((uint32_t)b[2] << 16) | ((uint32_t)b[3] << 24);
}

/** Operand byte count for each opcode, or -1 for an unknown opcode. */
static int operand_size(uint8_t op) {
    switch (op) {
    case OP_PUSH_INT: return 8;
    case OP_PUSH_STR: case OP_PUSH_DEC: case OP_LOAD_LOCAL: case OP_STORE_LOCAL:
    case OP_LOAD_GLOBAL: case OP_STORE_GLOBAL: case OP_LIST_NEW: case OP_MAP_NEW: return 2;
    case OP_PUSH_SMALL: case OP_CALL: case OP_LOAD_CAPTURE: return 1;
    case OP_JMP: case OP_JMP_IF_FALSE: case OP_JMP_IF_TRUE: case OP_LOOP: case OP_TRY_BEGIN: return 4;
    case OP_MAKE_FUNC: case OP_PROP_GET: return 3;
    case OP_PUSH_TRUE: case OP_PUSH_FALSE: case OP_PUSH_NONE: case OP_POP: case OP_DUP:
    case OP_ADD: case OP_SUB: case OP_MUL: case OP_DIV: case OP_MOD: case OP_NEG:
    case OP_EQ: case OP_NEQ: case OP_LT: case OP_GT: case OP_LTE: case OP_GTE: case OP_NOT:
    case OP_RETURN: case OP_LOAD_SELF: case OP_TRY_END: case OP_RETHROW: case OP_ERR_LOC:
    case OP_TIMES: case OP_TO_DEC: case OP_TO_WHOLE:
    case OP_PRINT: case OP_EXIT: case OP_APPEND: case OP_REMOVE: case OP_CHARCODE: case OP_FROMCHARCODE:
    case OP_TO_STR: case OP_TO_INT: case OP_SPLIT: case OP_FILE_READ:
    case OP_INDEX_GET: case OP_INDEX_SET: case OP_ITER_LEN: case OP_ITER_GET:
    case OP_FILE_WRITE: case OP_TYPE_OF: case OP_STR_BYTE: case OP_STR_BYTE_LEN:
    case OP_BYTES_TO_STR: case OP_ARGV: case OP_ERROR: case OP_STR_CHAR:
    case OP_VIBHAKTI: case OP_SANDHI: case OP_VERB_FORM: case OP_SAMASA: case OP_DEVA_DIGITS:
    case OP_HALT: return 0;
    default: return -1;
    }
}

static uint16_t u16_at(const uint8_t *p) { return (uint16_t)(p[0] | (p[1] << 8)); }
static int32_t i32_at(const uint8_t *p) {
    return (int32_t)((uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24));
}

/* Check one function's code: known opcodes, in-range operands and jumps that
 * land on instruction starts inside the function, ending in a terminator. */
static const char *verify_function(const SanbModule *m, const FuncInfo *f) {
    uint32_t start = f->code_offset, len = f->code_length;
    if (len == 0) return "empty function";
    if (start > m->code_length || len > m->code_length - start) return "function outside code";
    const uint8_t *code = m->code + start;
    uint8_t *is_start = calloc(len, 1);
    uint32_t pc = 0;
    uint8_t last_op = 0;
    const char *err = NULL;
    while (pc < len && !err) {
        uint8_t op = code[pc];
        int n = operand_size(op);
        if (n < 0) { err = "unknown opcode"; break; }
        if ((uint32_t)n > len - pc - 1) { err = "truncated instruction"; break; }
        is_start[pc] = 1;
        last_op = op;
        pc += 1 + (uint32_t)n;
    }
    for (pc = 0; pc < len && !err; ) {
        uint8_t op = code[pc];
        const uint8_t *a = code + pc + 1;
        uint32_t next = pc + 1 + (uint32_t)operand_size(op);
        switch (op) {
        case OP_PUSH_STR: case OP_PUSH_DEC:
            if (u16_at(a) >= m->str_count) err = "string index out of range";
            break;
        case OP_PROP_GET:
            if (u16_at(a) >= m->str_count) err = "string index out of range";
            break;
        case OP_LOAD_GLOBAL: case OP_STORE_GLOBAL:
            if (u16_at(a) >= m->global_count) err = "global index out of range";
            break;
        case OP_MAKE_FUNC:
            if (u16_at(a) >= m->func_count) err = "function index out of range";
            break;
        case OP_JMP: case OP_JMP_IF_FALSE: case OP_JMP_IF_TRUE: case OP_LOOP: case OP_TRY_BEGIN: {
            int64_t target = (int64_t)next + i32_at(a);
            if (target < 0 || target >= (int64_t)len || !is_start[target]) err = "bad jump target";
            break;
        }
        default: break;
        }
        pc = next;
    }
    if (!err && last_op != OP_RETURN && last_op != OP_HALT && last_op != OP_JMP && last_op != OP_LOOP)
        err = "function does not end in a return";
    free(is_start);
    return err;
}

static SanbModule *fail(SanbModule *m, uint8_t *buf, const char *path, const char *why) {
    fprintf(stderr, "error: '%s' is not a valid .sanb file (%s)\n", path, why);
    sanb_free(m);
    free(buf);
    return NULL;
}

SanbModule *sanb_load(const char *path) {
    FILE *f = fopen(path, "rb");
    if (!f) {
        fprintf(stderr, "error: cannot read file: %s\n", path);
        return NULL;
    }
    fseek(f, 0, SEEK_END);
    long size = ftell(f);
    fseek(f, 0, SEEK_SET);
    if (size < 0) { fclose(f); return fail(NULL, NULL, path, "unreadable"); }
    uint8_t *buf = malloc((size_t)size + 1);
    size_t got = fread(buf, 1, (size_t)size, f);
    fclose(f);
    Reader r = {buf, got, 1};

    uint8_t magic[MAGIC_LEN];
    if (!take(&r, magic, MAGIC_LEN) || memcmp(magic, MAGIC, MAGIC_LEN) != 0)
        return fail(NULL, buf, path, "bad magic");
    if (read_u16(&r) != SANB_VERSION)
        return fail(NULL, buf, path, "unsupported version");

    SanbModule *m = calloc(1, sizeof(SanbModule));

    m->str_count = read_u32(&r);
    if (!r.ok || m->str_count > r.left / 4) return fail(m, buf, path, "string count");
    m->strings = calloc(m->str_count, sizeof(char *));
    m->str_lens = calloc(m->str_count, sizeof(uint32_t));
    for (uint32_t i = 0; i < m->str_count; i++) {
        uint32_t slen = read_u32(&r);
        if (!r.ok || slen > r.left) return fail(m, buf, path, "string length");
        m->str_lens[i] = slen;
        m->strings[i] = malloc(slen + 1);
        take(&r, m->strings[i], slen);
        m->strings[i][slen] = '\0';
    }

    m->func_count = read_u32(&r);
    if (!r.ok || m->func_count == 0 || m->func_count > r.left / 14) return fail(m, buf, path, "function count");
    m->functions = calloc(m->func_count, sizeof(FuncInfo));
    for (uint32_t i = 0; i < m->func_count; i++) {
        FuncInfo *fi = &m->functions[i];
        fi->name_idx = read_u16(&r);
        fi->arity = read_u16(&r);
        fi->locals_count = read_u16(&r);
        fi->code_offset = read_u32(&r);
        fi->code_length = read_u32(&r);
        if (r.ok && fi->name_idx >= m->str_count) return fail(m, buf, path, "function name");
    }

    m->global_count = read_u32(&r);
    if (!r.ok || m->global_count > r.left / 2) return fail(m, buf, path, "global count");
    m->global_names = calloc(m->global_count ? m->global_count : 1, sizeof(uint16_t));
    for (uint32_t i = 0; i < m->global_count; i++) {
        m->global_names[i] = read_u16(&r);
        if (r.ok && m->global_names[i] >= m->str_count) return fail(m, buf, path, "global name");
    }

    m->code_length = read_u32(&r);
    if (!r.ok || m->code_length > r.left) return fail(m, buf, path, "code length");
    m->code = malloc(m->code_length ? m->code_length : 1);
    take(&r, m->code, m->code_length);

    m->entry_point = read_u32(&r);
    if (!r.ok) return fail(m, buf, path, "truncated");
    if (m->entry_point >= m->func_count) return fail(m, buf, path, "entry point");

    m->line_count = read_u32(&r);
    if (!r.ok || m->line_count > r.left / 10) return fail(m, buf, path, "line count");
    m->lines = calloc(m->line_count ? m->line_count : 1, sizeof(LineEntry));
    for (uint32_t i = 0; i < m->line_count; i++) {
        LineEntry *e = &m->lines[i];
        e->offset = read_u32(&r);
        e->line = read_u32(&r);
        e->file = read_u16(&r);
        if (!r.ok) return fail(m, buf, path, "truncated");
        if (e->offset >= m->code_length || (i && e->offset <= m->lines[i - 1].offset))
            return fail(m, buf, path, "line table order");
        if (e->file != SANB_NO_FILE && e->file >= m->str_count) return fail(m, buf, path, "line table file");
    }

    for (uint32_t i = 0; i < m->func_count; i++) {
        const char *why = verify_function(m, &m->functions[i]);
        if (why) return fail(m, buf, path, why);
    }
    free(buf);
    return m;
}

const LineEntry *sanb_line_at(const SanbModule *m, uint32_t off) {
    uint32_t lo = 0, hi = m->line_count;
    while (lo < hi) {   /* first entry with offset > off */
        uint32_t mid = lo + (hi - lo) / 2;
        if (m->lines[mid].offset <= off) lo = mid + 1; else hi = mid;
    }
    return lo ? &m->lines[lo - 1] : NULL;
}

void sanb_free(SanbModule *m) {
    if (!m) return;
    if (m->strings)
        for (uint32_t i = 0; i < m->str_count; i++)
            free(m->strings[i]);
    free(m->strings);
    free(m->str_lens);
    free(m->functions);
    free(m->global_names);
    free(m->code);
    free(m->lines);
    free(m);
}
