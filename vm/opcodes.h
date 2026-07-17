/* SansScript v2 VM — Opcode definitions */
#ifndef OPCODES_H
#define OPCODES_H

typedef enum {
    OP_PUSH_INT      = 0x01,
    OP_PUSH_STR      = 0x02,
    OP_PUSH_SMALL    = 0x03,
    OP_PUSH_TRUE     = 0x04,
    OP_PUSH_FALSE    = 0x05,
    OP_PUSH_NONE     = 0x06,
    OP_POP           = 0x07,
    OP_DUP           = 0x08,

    OP_ADD           = 0x10,
    OP_SUB           = 0x11,
    OP_MUL           = 0x12,
    OP_DIV           = 0x13,
    OP_MOD           = 0x14,
    OP_NEG           = 0x15,

    OP_EQ            = 0x20,
    OP_NEQ           = 0x21,
    OP_LT            = 0x22,
    OP_GT            = 0x23,
    OP_LTE           = 0x24,
    OP_GTE           = 0x25,
    OP_AND           = 0x26,
    OP_OR            = 0x27,
    OP_NOT           = 0x28,

    OP_LOAD_LOCAL    = 0x30,
    OP_STORE_LOCAL   = 0x31,
    OP_LOAD_GLOBAL   = 0x32,
    OP_STORE_GLOBAL  = 0x33,

    OP_JMP           = 0x40,
    OP_JMP_IF_FALSE  = 0x41,
    OP_JMP_IF_TRUE   = 0x42,
    OP_LOOP          = 0x43,

    OP_CALL          = 0x50,
    OP_RETURN        = 0x51,

    OP_PRINT         = 0x60,
    OP_EXIT          = 0x61,
    OP_LEN           = 0x62,
    OP_APPEND        = 0x63,
    OP_SUBSTR        = 0x64,
    OP_FIND          = 0x65,
    OP_CHARCODE      = 0x66,
    OP_FROMCHARCODE  = 0x67,
    OP_TO_STR        = 0x68,
    OP_TO_INT        = 0x69,
    OP_SPLIT         = 0x6A,
    OP_FILE_READ     = 0x6B,
    OP_STR_CONCAT    = 0x6C,

    OP_INDEX_GET     = 0x70,
    OP_INDEX_SET     = 0x71,
    OP_LIST_NEW      = 0x72,
    OP_PROP_GET      = 0x73,

    OP_FILE_WRITE    = 0x80,
    OP_TYPE_OF       = 0x81,
    OP_STR_BYTE      = 0x82,
    OP_STR_BYTE_LEN  = 0x83,
    OP_BYTES_TO_STR  = 0x84,
    OP_ARGV          = 0x85,
    OP_ERROR         = 0x86,
    OP_STR_CHAR      = 0x87,

    OP_VIBHAKTI      = 0x88,
    OP_SANDHI        = 0x89,
    OP_VERB_FORM     = 0x8A,
    OP_SAMASA        = 0x8B,

    OP_HALT          = 0xFF,
} Opcode;

#endif
