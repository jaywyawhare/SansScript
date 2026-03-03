/* SansScript v2 VM — Stack-based virtual machine */
#include "vm.h"
#include "opcodes.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

long op_count = 0;

/* Forward decl for trace */
struct trace_entry { long count; uint8_t op; int sp; int fc; long off; };
static struct trace_entry *g_trace_buf;
static int g_trace_idx;
static int g_trace_size;

void dump_trace(void) {
    if (!g_trace_buf) return;
    fprintf(stderr, "--- Last %d ops ---\n", g_trace_size);
    for (int i = 0; i < g_trace_size; i++) {
        int idx = (g_trace_idx + i) % g_trace_size;
        struct trace_entry *e = &g_trace_buf[idx];
        if (e->count == 0) continue;
        fprintf(stderr, "  [%ld] op=0x%02x off=%ld sp=%d fc=%d\n",
                e->count, e->op, e->off, e->sp, e->fc);
    }
}

/* ── Macros ── */

#define PUSH(v) do { \
    if (vm->sp >= STACK_MAX) { fprintf(stderr, "Stack overflow at op#%ld sp=%d fc=%d\n", op_count, vm->sp, vm->frame_count); exit(1); } \
    vm->stack[vm->sp++] = (v); \
} while(0)

#define POP() (vm->stack[--vm->sp])
#define PEEK() (vm->stack[vm->sp - 1])
#define PEEK_N(n) (vm->stack[vm->sp - 1 - (n)])

#define READ_BYTE() (*frame->ip++)
#define READ_U16() (frame->ip += 2, (uint16_t)((uint8_t)frame->ip[-2] | ((uint8_t)frame->ip[-1] << 8)))
#define READ_I32() (frame->ip += 4, (int32_t)((uint32_t)(uint8_t)frame->ip[-4] | ((uint32_t)(uint8_t)frame->ip[-3] << 8) | ((uint32_t)(uint8_t)frame->ip[-2] << 16) | ((uint32_t)(uint8_t)frame->ip[-1] << 24)))
#define READ_I64() read_i64(&frame->ip)

static int64_t read_i64(uint8_t **ip) {
    int64_t v = 0;
    memcpy(&v, *ip, 8);
    *ip += 8;
    return v;
}

/* ── UTF-8 helpers ── */

static int utf8_char_bytes(unsigned char c) {
    if (c < 0x80) return 1;
    if ((c & 0xE0) == 0xC0) return 2;
    if ((c & 0xF0) == 0xE0) return 3;
    if ((c & 0xF8) == 0xF0) return 4;
    return 1;
}

/* Advance to the nth UTF-8 character, return byte offset */
static size_t utf8_offset(const char *s, size_t byte_len, size_t char_idx) {
    size_t off = 0;
    for (size_t i = 0; i < char_idx && off < byte_len; i++)
        off += utf8_char_bytes((unsigned char)s[off]);
    return off;
}

/* ── Init/Free ── */

void vm_init(VM *vm, SanbModule *module, int argc, char **argv) {
    vm->module = module;
    vm->sp = 0;
    vm->frame_count = 0;
    vm->global_count = module->global_count;
    vm->globals = calloc(vm->global_count, sizeof(Value));
    for (int i = 0; i < vm->global_count; i++)
        vm->globals[i] = val_none();
    vm->argc = argc;
    vm->argv = argv;
}

void vm_free(VM *vm) {
    for (int i = 0; i < vm->global_count; i++)
        val_decref(&vm->globals[i]);
    free(vm->globals);
}

/* ── Main execution loop ── */

int vm_run(VM *vm) {
    SanbModule *mod = vm->module;

    /* Set up entry frame */
    FuncInfo *entry_fn = &mod->functions[mod->entry_point];
    CallFrame *frame = &vm->frames[vm->frame_count++];
    frame->func = entry_fn;
    frame->ip = mod->code + entry_fn->code_offset;
    frame->slots = vm->stack;

    /* Ring buffer for tracing last N ops */
    #define TRACE_SIZE 64
    struct trace_entry trace_buf[TRACE_SIZE] = {0};
    g_trace_buf = trace_buf;
    g_trace_idx = 0;
    g_trace_size = TRACE_SIZE;

    for (;;) {
        uint8_t op = READ_BYTE();
        op_count++;

        trace_buf[g_trace_idx].count = op_count;
        trace_buf[g_trace_idx].op = op;
        trace_buf[g_trace_idx].sp = vm->sp;
        trace_buf[g_trace_idx].fc = vm->frame_count;
        trace_buf[g_trace_idx].off = (long)(frame->ip - mod->code - 1);
        g_trace_idx = (g_trace_idx + 1) % TRACE_SIZE;

        switch (op) {

        case OP_PUSH_INT: {
            int64_t v = READ_I64();
            PUSH(val_int(v));
            break;
        }

        case OP_PUSH_STR: {
            uint16_t idx = READ_U16();
            PUSH(val_str(mod->strings[idx], mod->str_lens[idx]));
            break;
        }

        case OP_PUSH_SMALL: {
            int8_t v = (int8_t)READ_BYTE();
            PUSH(val_int(v));
            break;
        }

        case OP_PUSH_TRUE:  PUSH(val_bool(true));  break;
        case OP_PUSH_FALSE: PUSH(val_bool(false)); break;
        case OP_PUSH_NONE:  PUSH(val_none());      break;

        case OP_POP: {
            Value v = POP();
            val_decref(&v);
            break;
        }

        case OP_DUP: {
            Value v = PEEK();
            val_incref(&v);
            PUSH(v);
            break;
        }

        /* ── Arithmetic ── */

        case OP_ADD: {
            Value b = POP(), a = POP();
            if (a.type == VAL_STR || b.type == VAL_STR) {
                /* String concatenation */
                char *as = val_to_cstr(&a);
                char *bs = val_to_cstr(&b);
                size_t al = strlen(as), bl = strlen(bs);
                char *buf = malloc(al + bl + 1);
                memcpy(buf, as, al);
                memcpy(buf + al, bs, bl);
                buf[al + bl] = '\0';
                val_decref(&a); val_decref(&b);
                free(as); free(bs);
                SansStr *s = sans_str_new(buf, al + bl);
                free(buf);
                PUSH(val_str_take(s));
            } else {
                PUSH(val_int(a.as.i + b.as.i));
                val_decref(&a); val_decref(&b);
            }
            break;
        }

        case OP_SUB: { Value b = POP(), a = POP(); PUSH(val_int(a.as.i - b.as.i)); break; }
        case OP_MUL: { Value b = POP(), a = POP(); PUSH(val_int(a.as.i * b.as.i)); break; }
        case OP_DIV: {
            Value b = POP(), a = POP();
            if (b.as.i == 0) { fprintf(stderr, "Division by zero\n"); exit(1); }
            PUSH(val_int(a.as.i / b.as.i));
            break;
        }
        case OP_MOD: {
            Value b = POP(), a = POP();
            if (b.as.i == 0) { fprintf(stderr, "Modulo by zero\n"); exit(1); }
            PUSH(val_int(a.as.i % b.as.i));
            break;
        }
        case OP_NEG: { Value a = POP(); PUSH(val_int(-a.as.i)); break; }

        /* ── Comparison ── */

        case OP_EQ:  { Value b = POP(), a = POP(); bool r = val_equal(&a, &b); val_decref(&a); val_decref(&b); PUSH(val_bool(r)); break; }
        case OP_NEQ: { Value b = POP(), a = POP(); bool r = !val_equal(&a, &b); val_decref(&a); val_decref(&b); PUSH(val_bool(r)); break; }
        case OP_LT:  { Value b = POP(), a = POP(); PUSH(val_bool(a.as.i < b.as.i)); break; }
        case OP_GT:  { Value b = POP(), a = POP(); PUSH(val_bool(a.as.i > b.as.i)); break; }
        case OP_LTE: { Value b = POP(), a = POP(); PUSH(val_bool(a.as.i <= b.as.i)); break; }
        case OP_GTE: { Value b = POP(), a = POP(); PUSH(val_bool(a.as.i >= b.as.i)); break; }

        case OP_AND: { Value b = POP(), a = POP(); PUSH(val_bool(val_truthy(&a) && val_truthy(&b))); val_decref(&a); val_decref(&b); break; }
        case OP_OR:  { Value b = POP(), a = POP(); PUSH(val_bool(val_truthy(&a) || val_truthy(&b))); val_decref(&a); val_decref(&b); break; }
        case OP_NOT: { Value a = POP(); bool r = !val_truthy(&a); val_decref(&a); PUSH(val_bool(r)); break; }

        /* ── Variables ── */

        case OP_LOAD_LOCAL: {
            uint16_t slot = READ_U16();
            Value v = frame->slots[slot];
            val_incref(&v);
            PUSH(v);
            break;
        }

        case OP_STORE_LOCAL: {
            uint16_t slot = READ_U16();
            Value v = POP();
            val_decref(&frame->slots[slot]);
            frame->slots[slot] = v;
            break;
        }

        case OP_LOAD_GLOBAL: {
            uint16_t slot = READ_U16();
            Value v = vm->globals[slot];
            val_incref(&v);
            PUSH(v);
            break;
        }

        case OP_STORE_GLOBAL: {
            uint16_t slot = READ_U16();
            Value v = POP();
            val_decref(&vm->globals[slot]);
            vm->globals[slot] = v;
            break;
        }

        /* ── Control flow ── */

        case OP_JMP: {
            int32_t offset = READ_I32();
            frame->ip += offset;
            break;
        }

        case OP_JMP_IF_FALSE: {
            int32_t offset = READ_I32();
            Value v = POP();
            if (!val_truthy(&v)) frame->ip += offset;
            val_decref(&v);
            break;
        }

        case OP_JMP_IF_TRUE: {
            int32_t offset = READ_I32();
            Value v = POP();
            if (val_truthy(&v)) frame->ip += offset;
            val_decref(&v);
            break;
        }

        case OP_LOOP: {
            int32_t offset = READ_I32();
            frame->ip += offset;
            break;
        }

        /* ── Functions ── */

        case OP_CALL: {
            uint8_t argc = READ_BYTE();
            /* Function value is on stack after args */
            Value fn_val = vm->stack[vm->sp - 1];
            if (fn_val.type != VAL_FUNC && fn_val.type != VAL_INT) {
                fprintf(stderr, "Not callable\n");
                exit(1);
            }
            uint32_t fn_idx = (fn_val.type == VAL_FUNC) ? fn_val.as.func_idx : (uint32_t)fn_val.as.i;
            if (fn_idx >= mod->func_count) {
                fprintf(stderr, "Invalid function index: %u\n", fn_idx);
                exit(1);
            }
            FuncInfo *callee = &mod->functions[fn_idx];
            if (argc != callee->arity) {
                fprintf(stderr, "Expected %u args, got %u\n", callee->arity, argc);
                exit(1);
            }

            /* Remove function value from stack (it's after args) */
            /* Stack: [... arg0 arg1 ... argN func_val] -> [... arg0 arg1 ... argN] */
            vm->sp--;  /* pop func_val */

            /* Set up new frame */
            if (vm->frame_count >= FRAMES_MAX) {
                fprintf(stderr, "Call stack overflow at op#%ld, calling fn#%u\n", op_count, fn_idx);
                for (int i = vm->frame_count - 1; i >= 0 && i >= vm->frame_count - 20; i--) {
                    int fidx = (int)(vm->frames[i].func - mod->functions);
                    fprintf(stderr, "  frame[%d]: fn#%d (%s)\n", i, fidx,
                            mod->strings[mod->functions[fidx].name_idx]);
                }
                exit(1);
            }
            CallFrame *new_frame = &vm->frames[vm->frame_count++];
            new_frame->func = callee;
            new_frame->ip = mod->code + callee->code_offset;
            new_frame->slots = &vm->stack[vm->sp - argc];

            frame = new_frame;
            break;
        }

        case OP_RETURN: {
            Value result = POP();

            /* Clean up all locals/args in this frame */
            int base = (int)(frame->slots - vm->stack);
            for (int i = base; i < vm->sp; i++)
                val_decref(&vm->stack[i]);
            vm->sp = base;

            vm->frame_count--;
            if (vm->frame_count == 0) {
                val_decref(&result);
                return 0;
            }
            frame = &vm->frames[vm->frame_count - 1];
            PUSH(result);
            break;
        }

        /* ── Built-in operations ── */

        case OP_PRINT: {
            Value v = POP();
            val_print(&v);
            val_decref(&v);
            break;
        }

        case OP_EXIT: {
            Value v = POP();
            int code = (v.type == VAL_INT) ? (int)v.as.i : 0;
            val_decref(&v);
            return code;
        }

        case OP_LEN: {
            Value v = POP();
            int64_t len = 0;
            if (v.type == VAL_STR) len = (int64_t)v.as.str->char_len;
            else if (v.type == VAL_LIST) len = (int64_t)v.as.list->count;
            val_decref(&v);
            PUSH(val_int(len));
            break;
        }

        case OP_APPEND: {
            Value val = POP();
            Value lst = POP();
            if (lst.type != VAL_LIST) {
                fprintf(stderr, "APPEND requires list at op#%ld, got type=%d\n", op_count, lst.type);
                exit(1);
            }
            sans_list_append(lst.as.list, val);
            val_decref(&val);
            val_decref(&lst);
            break;
        }

        case OP_INDEX_GET: {
            Value idx = POP();
            Value obj = POP();
            if (obj.type == VAL_LIST) {
                if (idx.type != VAL_INT) {
                    fprintf(stderr, "INDEX_GET: index type=%d, not int, at op#%ld off=%ld sp=%d fc=%d\n",
                            idx.type, op_count, (long)(frame->ip - mod->code), vm->sp, vm->frame_count);
                    dump_trace();
                    exit(1);
                }
                if ((size_t)idx.as.i >= obj.as.list->count) {
                    fprintf(stderr, "VM INDEX_GET: idx=%ld count=%zu op#%ld fc=%d sp=%d\n",
                            (long)idx.as.i, obj.as.list->count, op_count, vm->frame_count, vm->sp);
                    dump_trace();
                    fflush(stderr);
                }
                Value r = sans_list_get(obj.as.list, (size_t)idx.as.i);
                val_decref(&obj);
                PUSH(r);
            } else if (obj.type == VAL_STR) {
                size_t byte_off = utf8_offset(obj.as.str->data, obj.as.str->len, (size_t)idx.as.i);
                int clen = utf8_char_bytes((unsigned char)obj.as.str->data[byte_off]);
                PUSH(val_str(obj.as.str->data + byte_off, clen));
                val_decref(&obj);
            } else {
                int fn_idx = (int)(frame->func - mod->functions);
                fprintf(stderr, "Cannot index: obj.type=%d idx.type=%d idx.val=%ld op#%ld fn#%d(%s) off=%ld sp=%d fc=%d\n",
                        obj.type, idx.type, (long)idx.as.i, op_count, fn_idx,
                        mod->strings[mod->functions[fn_idx].name_idx],
                        (long)(frame->ip - mod->code - 1), vm->sp, vm->frame_count);
                dump_trace();
                exit(1);
            }
            break;
        }

        case OP_INDEX_SET: {
            /* Stack: [value, obj, index] (from compiler) */
            Value idx = POP();
            Value obj = POP();
            Value val = POP();
            if (obj.type != VAL_LIST) { fprintf(stderr, "INDEX_SET requires list\n"); exit(1); }
            sans_list_set(obj.as.list, (size_t)idx.as.i, val);
            val_decref(&val);
            val_decref(&obj);
            break;
        }

        case OP_LIST_NEW: {
            uint16_t count = READ_U16();
            SansList *l = sans_list_new();
            /* Elements are on the stack in order */
            int base = vm->sp - count;
            for (int i = 0; i < count; i++) {
                sans_list_append(l, vm->stack[base + i]);
                val_decref(&vm->stack[base + i]);
            }
            vm->sp = base;
            Value list_val = {.type = VAL_LIST, .as.list = l};
            PUSH(list_val);
            break;
        }

        case OP_PROP_GET: {
            uint16_t name_idx = READ_U16();
            uint8_t argc = READ_BYTE();
            const char *prop = mod->strings[name_idx];

            /* Pop args (in reverse) */
            Value args[8];
            for (int i = argc - 1; i >= 0; i--)
                args[i] = POP();
            Value obj = POP();

            /* Dispatch */
            if (obj.type == VAL_STR) {
                SansStr *s = obj.as.str;
                if (strcmp(prop, "दीर्घता") == 0) {
                    PUSH(val_int((int64_t)s->char_len));
                } else if (strcmp(prop, "उपपाठः") == 0 && argc == 2) {
                    size_t start = (size_t)args[0].as.i;
                    size_t end = (size_t)args[1].as.i;
                    size_t byte_start = utf8_offset(s->data, s->len, start);
                    size_t byte_end = utf8_offset(s->data, s->len, end);
                    PUSH(val_str(s->data + byte_start, byte_end - byte_start));
                } else if (strcmp(prop, "अन्वेषय") == 0 && argc == 1) {
                    char *needle = val_to_cstr(&args[0]);
                    char *found = strstr(s->data, needle);
                    int64_t pos = found ? (int64_t)sans_str_charlen(s->data, found - s->data) : -1;
                    free(needle);
                    PUSH(val_int(pos));
                } else if (strcmp(prop, "वर्णाङ्कः") == 0) {
                    /* Get Unicode codepoint of first char */
                    unsigned char *d = (unsigned char *)s->data;
                    int64_t cp = 0;
                    int bytes = utf8_char_bytes(d[0]);
                    if (bytes == 1) cp = d[0];
                    else if (bytes == 2) cp = ((d[0] & 0x1F) << 6) | (d[1] & 0x3F);
                    else if (bytes == 3) cp = ((d[0] & 0x0F) << 12) | ((d[1] & 0x3F) << 6) | (d[2] & 0x3F);
                    else if (bytes == 4) cp = ((d[0] & 0x07) << 18) | ((d[1] & 0x3F) << 12) | ((d[2] & 0x3F) << 6) | (d[3] & 0x3F);
                    PUSH(val_int(cp));
                } else if (strcmp(prop, "पाठरूपम्") == 0) {
                    val_incref(&obj);
                    PUSH(obj);
                } else {
                    fprintf(stderr, "Unknown string property: %s\n", prop);
                    exit(1);
                }
            } else if (obj.type == VAL_INT) {
                if (strcmp(prop, "पाठरूपम्") == 0) {
                    char *s = val_to_cstr(&obj);
                    PUSH(val_str(s, strlen(s)));
                    free(s);
                } else {
                    fprintf(stderr, "Unknown int property: %s\n", prop);
                    exit(1);
                }
            } else if (obj.type == VAL_LIST) {
                if (strcmp(prop, "दीर्घता") == 0) {
                    PUSH(val_int((int64_t)obj.as.list->count));
                } else {
                    fprintf(stderr, "Unknown list property: %s\n", prop);
                    exit(1);
                }
            } else {
                fprintf(stderr, "Cannot access property on this type\n");
                exit(1);
            }

            for (int i = 0; i < argc; i++) val_decref(&args[i]);
            val_decref(&obj);
            break;
        }

        case OP_SPLIT: {
            Value delim = POP();
            Value str = POP();
            if (str.type != VAL_STR || delim.type != VAL_STR) {
                fprintf(stderr, "SPLIT requires strings\n"); exit(1);
            }
            SansList *l = sans_list_new();
            char *s = str.as.str->data;
            size_t slen = str.as.str->len;
            char *d = delim.as.str->data;
            size_t dlen = delim.as.str->len;

            if (dlen == 0) {
                /* Split into characters */
                size_t off = 0;
                while (off < slen) {
                    int clen = utf8_char_bytes((unsigned char)s[off]);
                    sans_list_append(l, val_str(s + off, clen));
                    off += clen;
                }
            } else {
                size_t start = 0;
                for (size_t i = 0; i <= slen - dlen; i++) {
                    if (memcmp(s + i, d, dlen) == 0) {
                        sans_list_append(l, val_str(s + start, i - start));
                        i += dlen - 1;
                        start = i + 1;
                    }
                }
                sans_list_append(l, val_str(s + start, slen - start));
            }

            val_decref(&str); val_decref(&delim);
            Value split_val = {.type = VAL_LIST, .as.list = l};
            PUSH(split_val);
            break;
        }

        case OP_FILE_READ: {
            Value path = POP();
            if (path.type != VAL_STR) { fprintf(stderr, "FILE_READ requires string\n"); exit(1); }
            FILE *fp = fopen(path.as.str->data, "r");
            if (!fp) {
                fprintf(stderr, "Cannot read file: %s\n", path.as.str->data);
                val_decref(&path);
                exit(1);
            }
            fseek(fp, 0, SEEK_END);
            long sz = ftell(fp);
            fseek(fp, 0, SEEK_SET);
            char *buf = malloc(sz + 1);
            fread(buf, 1, sz, fp);
            buf[sz] = '\0';
            fclose(fp);
            val_decref(&path);
            SansStr *s = sans_str_new(buf, sz);
            free(buf);
            PUSH(val_str_take(s));
            break;
        }

        case OP_CHARCODE: {
            Value v = POP();
            int64_t cp = 0;
            if (v.type == VAL_STR && v.as.str->len > 0) {
                unsigned char *d = (unsigned char *)v.as.str->data;
                int bytes = utf8_char_bytes(d[0]);
                if (bytes == 1) cp = d[0];
                else if (bytes == 2) cp = ((d[0] & 0x1F) << 6) | (d[1] & 0x3F);
                else if (bytes == 3) cp = ((d[0] & 0x0F) << 12) | ((d[1] & 0x3F) << 6) | (d[2] & 0x3F);
                else if (bytes == 4) cp = ((d[0] & 0x07) << 18) | ((d[1] & 0x3F) << 12) | ((d[2] & 0x3F) << 6) | (d[3] & 0x3F);
            }
            val_decref(&v);
            PUSH(val_int(cp));
            break;
        }

        case OP_FROMCHARCODE: {
            Value v = POP();
            int64_t cp = v.as.i;
            char buf[5] = {0};
            int len = 0;
            if (cp < 0x80) { buf[0] = (char)cp; len = 1; }
            else if (cp < 0x800) { buf[0] = 0xC0 | (cp >> 6); buf[1] = 0x80 | (cp & 0x3F); len = 2; }
            else if (cp < 0x10000) { buf[0] = 0xE0 | (cp >> 12); buf[1] = 0x80 | ((cp >> 6) & 0x3F); buf[2] = 0x80 | (cp & 0x3F); len = 3; }
            else { buf[0] = 0xF0 | (cp >> 18); buf[1] = 0x80 | ((cp >> 12) & 0x3F); buf[2] = 0x80 | ((cp >> 6) & 0x3F); buf[3] = 0x80 | (cp & 0x3F); len = 4; }
            PUSH(val_str(buf, len));
            break;
        }

        case OP_TO_STR: {
            Value v = POP();
            char *s = val_to_cstr(&v);
            PUSH(val_str(s, strlen(s)));
            free(s);
            val_decref(&v);
            break;
        }

        case OP_TO_INT: {
            Value v = POP();
            int64_t r = 0;
            if (v.type == VAL_STR) r = strtoll(v.as.str->data, NULL, 10);
            else if (v.type == VAL_INT) r = v.as.i;
            val_decref(&v);
            PUSH(val_int(r));
            break;
        }

        case OP_FILE_WRITE: {
            Value data = POP();
            Value path = POP();
            if (path.type != VAL_STR) { fprintf(stderr, "FILE_WRITE: path must be string\n"); exit(1); }
            if (data.type == VAL_LIST) {
                /* Write list of ints as raw bytes */
                FILE *fp = fopen(path.as.str->data, "wb");
                if (!fp) { fprintf(stderr, "Cannot write: %s\n", path.as.str->data); exit(1); }
                SansList *l = data.as.list;
                for (size_t i = 0; i < l->count; i++) {
                    uint8_t b = (uint8_t)(l->items[i].as.i & 0xFF);
                    fwrite(&b, 1, 1, fp);
                }
                fclose(fp);
            } else if (data.type == VAL_STR) {
                FILE *fp = fopen(path.as.str->data, "w");
                if (!fp) { fprintf(stderr, "Cannot write: %s\n", path.as.str->data); exit(1); }
                fwrite(data.as.str->data, 1, data.as.str->len, fp);
                fclose(fp);
            }
            val_decref(&path); val_decref(&data);
            PUSH(val_int(0));
            break;
        }

        case OP_TYPE_OF: {
            Value v = POP();
            const char *t = "unknown";
            switch (v.type) {
            case VAL_INT: t = "int"; break;
            case VAL_BOOL: t = "bool"; break;
            case VAL_STR: t = "str"; break;
            case VAL_LIST: t = "list"; break;
            case VAL_FUNC: t = "func"; break;
            case VAL_NONE: t = "none"; break;
            }
            val_decref(&v);
            PUSH(val_str(t, strlen(t)));
            break;
        }

        case OP_STR_BYTE: {
            Value idx = POP();
            Value str = POP();
            if (str.type != VAL_STR) { fprintf(stderr, "STR_BYTE: not a string\n"); exit(1); }
            int64_t i = idx.as.i;
            int64_t result = -1;
            if (i >= 0 && (size_t)i < str.as.str->len)
                result = (uint8_t)str.as.str->data[i];
            val_decref(&str);
            PUSH(val_int(result));
            break;
        }

        case OP_STR_BYTE_LEN: {
            Value v = POP();
            int64_t len = 0;
            if (v.type == VAL_STR) len = (int64_t)v.as.str->len;
            val_decref(&v);
            PUSH(val_int(len));
            break;
        }

        case OP_BYTES_TO_STR: {
            Value lst = POP();
            if (lst.type != VAL_LIST) { fprintf(stderr, "BYTES_TO_STR: not a list\n"); exit(1); }
            SansList *l = lst.as.list;
            char *buf = malloc(l->count + 1);
            for (size_t i = 0; i < l->count; i++)
                buf[i] = (char)(l->items[i].as.i & 0xFF);
            buf[l->count] = '\0';
            SansStr *s = sans_str_new(buf, l->count);
            free(buf);
            val_decref(&lst);
            PUSH(val_str_take(s));
            break;
        }

        case OP_ARGV: {
            SansList *l = sans_list_new();
            for (int i = 0; i < vm->argc; i++) {
                sans_list_append(l, val_str(vm->argv[i], strlen(vm->argv[i])));
            }
            Value av = {.type = VAL_LIST, .as.list = l};
            PUSH(av);
            break;
        }

        case OP_ERROR: {
            Value v = POP();
            if (v.type == VAL_STR)
                fprintf(stderr, "%.*s\n", (int)v.as.str->len, v.as.str->data);
            else {
                char *s = val_to_cstr(&v);
                fprintf(stderr, "%s\n", s);
                free(s);
            }
            val_decref(&v);
            exit(1);
            break;
        }

        case OP_STR_CHAR: {
            Value idx = POP();
            Value str = POP();
            if (str.type != VAL_STR) { fprintf(stderr, "STR_CHAR: not a string\n"); exit(1); }
            int64_t ci = idx.as.i;
            if (ci < 0 || (size_t)ci >= str.as.str->char_len) {
                val_decref(&str);
                PUSH(val_str("", 0));
            } else {
                size_t byte_off = utf8_offset(str.as.str->data, str.as.str->len, (size_t)ci);
                int clen = utf8_char_bytes((unsigned char)str.as.str->data[byte_off]);
                PUSH(val_str(str.as.str->data + byte_off, clen));
                val_decref(&str);
            }
            break;
        }

        case OP_HALT:
            return 0;

        default:
            fprintf(stderr, "Unknown opcode: 0x%02x at offset %ld\n",
                    op, (long)(frame->ip - mod->code - 1));
            return 1;
        }
    }
}
