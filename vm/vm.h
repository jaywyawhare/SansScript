/* SansScript VM — Virtual machine */
#ifndef VM_H
#define VM_H

#include "value.h"
#include "loader.h"
#include <stdint.h>

#define STACK_MAX 65536
#define FRAMES_MAX 1024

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
} VM;

void vm_init(VM *vm, SanbModule *module, int argc, char **argv);
void vm_free(VM *vm);
int vm_run(VM *vm);

#endif
