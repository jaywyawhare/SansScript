/* SansScript v2 VM — Virtual machine */
#ifndef VM_H
#define VM_H

#include "value.h"
#include "loader.h"
#include <stdint.h>

#define STACK_MAX 65536
#define FRAMES_MAX 1024

typedef struct {
    FuncInfo *func;
    uint8_t *ip;        /* instruction pointer into code */
    Value *slots;       /* pointer into stack where locals begin */
} CallFrame;

typedef struct {
    SanbModule *module;

    /* Value stack */
    Value stack[STACK_MAX];
    int sp;  /* stack pointer (index of next free slot) */

    /* Call frames */
    CallFrame frames[FRAMES_MAX];
    int frame_count;

    /* Globals */
    Value *globals;
    int global_count;

    /* Command-line args */
    int argc;
    char **argv;
} VM;

void vm_init(VM *vm, SanbModule *module, int argc, char **argv);
void vm_free(VM *vm);
int vm_run(VM *vm);

#endif
