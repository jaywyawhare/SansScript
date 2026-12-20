/* SansScript VM — Opcode definitions */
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
    OP_PUSH_DEC      = 0x09,  /* u16 string index of the decimal's digits */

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
    OP_NOT           = 0x28,

    OP_LOAD_LOCAL    = 0x30,
    OP_STORE_LOCAL   = 0x31,
    OP_LOAD_GLOBAL   = 0x32,
    OP_STORE_GLOBAL  = 0x33,

    OP_JMP           = 0x40,
    OP_JMP_IF_FALSE  = 0x41,
    OP_JMP_IF_TRUE   = 0x42,
    OP_LOOP          = 0x43,
    OP_TRY_BEGIN     = 0x44,  /* i32 offset of the विफले handler */
    OP_TRY_END       = 0x45,
    OP_RETHROW       = 0x46,  /* pops location, error value: throws it again from where it began */
    OP_ERR_LOC       = 0x47,  /* pushes where the error just caught was thrown */

    OP_CALL          = 0x50,
    OP_RETURN        = 0x51,
    OP_MAKE_FUNC     = 0x52,  /* u16 func index, u8 capture count */
    OP_LOAD_CAPTURE  = 0x53,  /* u8 capture index */
    OP_LOAD_SELF     = 0x54,

    OP_PRINT         = 0x60,
    OP_EXIT          = 0x61,
    OP_APPEND        = 0x63,
    OP_REMOVE        = 0x64,
    OP_CHARCODE      = 0x66,
    OP_FROMCHARCODE  = 0x67,
    OP_TO_STR        = 0x68,
    OP_TO_INT        = 0x69,
    OP_SPLIT         = 0x6A,
    OP_FILE_READ     = 0x6B,

    OP_INDEX_GET     = 0x70,
    OP_INDEX_SET     = 0x71,
    OP_LIST_NEW      = 0x72,
    OP_PROP_GET      = 0x73,
    OP_ITER_LEN      = 0x74,
    OP_ITER_GET      = 0x75,
    OP_MAP_NEW       = 0x76,  /* u16 entry count; pops key, value pairs */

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
    OP_DEVA_DIGITS   = 0x8C,
    OP_TIMES         = 0x8D,  /* वारम्: checks the count is an int */
    OP_TO_DEC        = 0x8E,
    OP_TO_WHOLE      = 0x8F,

    OP_HALT          = 0xFF,
} Opcode;

#endif
