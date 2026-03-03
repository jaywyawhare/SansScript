/* SansScript v2 VM — .sanb file loader */
#ifndef LOADER_H
#define LOADER_H

#include <stdint.h>
#include <stddef.h>

typedef struct {
    uint16_t name_idx;
    uint16_t arity;
    uint16_t locals_count;
    uint32_t code_offset;
    uint32_t code_length;
} FuncInfo;

typedef struct {
    /* String pool */
    uint32_t str_count;
    char **strings;
    uint32_t *str_lens;

    /* Function table */
    uint32_t func_count;
    FuncInfo *functions;

    /* Global names (indices into strings) */
    uint32_t global_count;
    uint16_t *global_names;

    /* Code */
    uint32_t code_length;
    uint8_t *code;

    /* Entry point */
    uint32_t entry_point;
} SanbModule;

SanbModule *sanb_load(const char *path);
void sanb_free(SanbModule *m);

#endif
