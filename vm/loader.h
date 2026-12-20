/* SansScript VM — .sanb file loader */
#ifndef LOADER_H
#define LOADER_H

#include <stdint.h>
#include <stddef.h>

#define SANB_VERSION 2

typedef struct {
    uint16_t name_idx;
    uint16_t arity;
    uint16_t locals_count;
    uint32_t code_offset;
    uint32_t code_length;
} FuncInfo;

typedef struct {
    uint32_t str_count;
    char **strings;
    uint32_t *str_lens;

    uint32_t func_count;
    FuncInfo *functions;

    uint32_t global_count;
    uint16_t *global_names;   /* indices into strings */

    uint32_t code_length;
    uint8_t *code;

    uint32_t entry_point;
} SanbModule;

/* Loads and verifies a module; on failure prints why and returns NULL. */
SanbModule *sanb_load(const char *path);
void sanb_free(SanbModule *m);

#endif
