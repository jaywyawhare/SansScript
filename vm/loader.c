/* SansScript v2 VM — .sanb file loader */
#include "loader.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Magic: "सं" = E0 A4 B8 E0 A4 82 */
static const uint8_t MAGIC[] = {0xE0, 0xA4, 0xB8, 0xE0, 0xA4, 0x82};
#define MAGIC_LEN 6

static uint16_t read_u16(FILE *f) {
    uint8_t buf[2];
    fread(buf, 1, 2, f);
    return buf[0] | (buf[1] << 8);
}

static uint32_t read_u32(FILE *f) {
    uint8_t buf[4];
    fread(buf, 1, 4, f);
    return buf[0] | (buf[1] << 8) | (buf[2] << 16) | (buf[3] << 24);
}

SanbModule *sanb_load(const char *path) {
    FILE *f = fopen(path, "rb");
    if (!f) {
        fprintf(stderr, "Cannot open: %s\n", path);
        return NULL;
    }

    /* Magic */
    uint8_t magic[MAGIC_LEN];
    if (fread(magic, 1, MAGIC_LEN, f) != MAGIC_LEN || memcmp(magic, MAGIC, MAGIC_LEN) != 0) {
        fprintf(stderr, "Invalid .sanb file (bad magic)\n");
        fclose(f);
        return NULL;
    }

    /* Version */
    uint16_t version = read_u16(f);
    if (version != 1) {
        fprintf(stderr, "Unsupported version: %u\n", version);
        fclose(f);
        return NULL;
    }

    SanbModule *m = calloc(1, sizeof(SanbModule));

    /* String pool */
    m->str_count = read_u32(f);
    m->strings = calloc(m->str_count, sizeof(char *));
    m->str_lens = calloc(m->str_count, sizeof(uint32_t));
    for (uint32_t i = 0; i < m->str_count; i++) {
        uint32_t slen = read_u32(f);
        m->str_lens[i] = slen;
        m->strings[i] = malloc(slen + 1);
        fread(m->strings[i], 1, slen, f);
        m->strings[i][slen] = '\0';
    }

    /* Function table */
    m->func_count = read_u32(f);
    m->functions = calloc(m->func_count, sizeof(FuncInfo));
    for (uint32_t i = 0; i < m->func_count; i++) {
        m->functions[i].name_idx = read_u16(f);
        m->functions[i].arity = read_u16(f);
        m->functions[i].locals_count = read_u16(f);
        m->functions[i].code_offset = read_u32(f);
        m->functions[i].code_length = read_u32(f);
    }

    /* Global names */
    m->global_count = read_u32(f);
    m->global_names = calloc(m->global_count, sizeof(uint16_t));
    for (uint32_t i = 0; i < m->global_count; i++) {
        m->global_names[i] = read_u16(f);
    }

    /* Code section */
    m->code_length = read_u32(f);
    m->code = malloc(m->code_length);
    fread(m->code, 1, m->code_length, f);

    /* Entry point */
    m->entry_point = read_u32(f);

    fclose(f);
    return m;
}

void sanb_free(SanbModule *m) {
    if (!m) return;
    for (uint32_t i = 0; i < m->str_count; i++)
        free(m->strings[i]);
    free(m->strings);
    free(m->str_lens);
    free(m->functions);
    free(m->global_names);
    free(m->code);
    free(m);
}
