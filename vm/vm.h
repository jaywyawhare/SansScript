/* SansScript VM — Virtual machine */
#ifndef VM_H
#define VM_H

#include "value.h"
#include "loader.h"
#include <setjmp.h>
#include <stdint.h>

#define STACK_MAX 65536
#define FRAMES_MAX 1024
#define HANDLERS_MAX 256

/* An open प्रयत्नः block: where to resume, and what to unwind to. */
typedef struct {
    int frame;          /* index of the frame that opened it */
    int sp;             /* stack height when it was opened */
    uint8_t *ip;        /* the विफले handler */
} Handler;

typedef struct {
    FuncInfo *func;
    SansFunc *fn;       /* the function value being run; NULL for the entry frame */
    uint8_t *ip;
    Value *slots;       /* first argument/local of this frame */
} CallFrame;

typedef struct {
    SanbModule *module;
    Value stack[STACK_MAX];
    int sp;
    CallFrame frames[FRAMES_MAX];
    int frame_count;
    Value *globals;
    int global_count;
    int argc;
    char **argv;
    int deva_digits;    /* print integers with Devanagari digits */
    Handler handlers[HANDLERS_MAX];
    int handler_count;
    int throw_loc;       /* where the error last thrown began (see current_loc in vm.c) */
    jmp_buf *catch_jmp;  /* inside vm_run: where a caught error resumes */
    jmp_buf *abort_jmp;  /* set by an embedder: an uncaught error jumps here instead of exit(1) */
} VM;

void vm_init(VM *vm, SanbModule *module, int argc, char **argv);
void vm_free(VM *vm);
int vm_run(VM *vm);

#endif
