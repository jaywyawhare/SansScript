"""SansScript Bytecode definitions, reader, and writer."""

import struct
from enum import IntEnum
from dataclasses import dataclass, field
from typing import List

# Magic: "सं" in UTF-8 = E0 A4 B8 E0 A4 82 (6 bytes)
MAGIC = 'सं'.encode('utf-8')
VERSION = 3
NO_FILE = 0xFFFF   # line-table file index of the main program


class Op(IntEnum):
    PUSH_INT = 0x01
    PUSH_STR = 0x02
    PUSH_SMALL = 0x03
    PUSH_TRUE = 0x04
    PUSH_FALSE = 0x05
    PUSH_NONE = 0x06
    POP = 0x07
    DUP = 0x08
    PUSH_DEC = 0x09    # u16 string index of the decimal's digits

    ADD = 0x10
    SUB = 0x11
    MUL = 0x12
    DIV = 0x13
    MOD = 0x14
    NEG = 0x15

    EQ = 0x20
    NEQ = 0x21
    LT = 0x22
    GT = 0x23
    LTE = 0x24
    GTE = 0x25
    NOT = 0x28

    LOAD_LOCAL = 0x30
    STORE_LOCAL = 0x31
    LOAD_GLOBAL = 0x32
    STORE_GLOBAL = 0x33

    JMP = 0x40
    JMP_IF_FALSE = 0x41
    JMP_IF_TRUE = 0x42
    LOOP = 0x43
    TRY_BEGIN = 0x44   # i32 offset of the handler
    TRY_END = 0x45
    RETHROW = 0x46     # pops location, error value: throws it again from where it began
    ERR_LOC = 0x47     # pushes where the error just caught was thrown

    CALL = 0x50
    RETURN = 0x51
    MAKE_FUNC = 0x52
    LOAD_CAPTURE = 0x53
    LOAD_SELF = 0x54

    PRINT = 0x60
    EXIT = 0x61
    APPEND = 0x63
    REMOVE = 0x64
    CHARCODE = 0x66
    FROMCHARCODE = 0x67
    TO_STR = 0x68
    TO_INT = 0x69
    SPLIT = 0x6A
    FILE_READ = 0x6B

    INDEX_GET = 0x70
    INDEX_SET = 0x71
    LIST_NEW = 0x72
    PROP_GET = 0x73
    ITER_LEN = 0x74
    ITER_GET = 0x75
    MAP_NEW = 0x76

    FILE_WRITE = 0x80
    TYPE_OF = 0x81
    STR_BYTE = 0x82
    STR_BYTE_LEN = 0x83
    BYTES_TO_STR = 0x84
    ARGV = 0x85
    ERROR = 0x86
    STR_CHAR = 0x87

    VIBHAKTI = 0x88
    SANDHI = 0x89
    VERB_FORM = 0x8A
    SAMASA = 0x8B
    DEVA_DIGITS = 0x8C
    TIMES = 0x8D
    TO_DEC = 0x8E
    TO_WHOLE = 0x8F

    HALT = 0xFF


@dataclass
class FuncInfo:
    name_idx: int = 0
    arity: int = 0
    locals_count: int = 0
    code_offset: int = 0
    code_length: int = 0


@dataclass
class SanbFile:
    strings: List[str] = field(default_factory=list)
    functions: List[FuncInfo] = field(default_factory=list)
    global_names: List[int] = field(default_factory=list)  # indices into strings
    code: bytearray = field(default_factory=bytearray)
    entry_point: int = 0
    # (code offset, line, file string index or NO_FILE), sorted by offset: the
    # source position of the statement whose code starts at that offset.
    lines: List[tuple] = field(default_factory=list)

    def add_string(self, s: str) -> int:
        """Add string to pool, return its index (deduplicates)."""
        for i, existing in enumerate(self.strings):
            if existing == s:
                return i
        idx = len(self.strings)
        self.strings.append(s)
        return idx

    def add_global(self, name: str) -> int:
        """Add global variable name, return its slot index."""
        name_idx = self.add_string(name)
        for i, gn in enumerate(self.global_names):
            if gn == name_idx:
                return i
        idx = len(self.global_names)
        self.global_names.append(name_idx)
        return idx

    def write(self, path: str):
        with open(path, 'wb') as f:
            # Magic
            f.write(MAGIC)
            # Version
            f.write(struct.pack('<H', VERSION))
            # String pool
            f.write(struct.pack('<I', len(self.strings)))
            for s in self.strings:
                data = s.encode('utf-8')
                f.write(struct.pack('<I', len(data)))
                f.write(data)
            # Function table
            f.write(struct.pack('<I', len(self.functions)))
            for fn in self.functions:
                f.write(struct.pack('<HHHII', fn.name_idx, fn.arity,
                                    fn.locals_count, fn.code_offset, fn.code_length))
            # Global names
            f.write(struct.pack('<I', len(self.global_names)))
            for gn in self.global_names:
                f.write(struct.pack('<H', gn))
            # Code section
            f.write(struct.pack('<I', len(self.code)))
            f.write(self.code)
            # Entry point
            f.write(struct.pack('<I', self.entry_point))
            # Line table
            f.write(struct.pack('<I', len(self.lines)))
            for off, line, file_idx in self.lines:
                f.write(struct.pack('<IIH', off, line, file_idx))

    @classmethod
    def read(cls, path: str) -> 'SanbFile':
        with open(path, 'rb') as f:
            magic = f.read(len(MAGIC))
            if magic != MAGIC:
                raise ValueError("Invalid .sanb file (bad magic)")
            version = struct.unpack('<H', f.read(2))[0]
            if version != VERSION:
                raise ValueError(f"Unsupported version: {version}")

            sf = cls()

            # String pool
            count = struct.unpack('<I', f.read(4))[0]
            for _ in range(count):
                slen = struct.unpack('<I', f.read(4))[0]
                sf.strings.append(f.read(slen).decode('utf-8'))

            # Function table
            count = struct.unpack('<I', f.read(4))[0]
            for _ in range(count):
                name_idx, arity, locals_count, code_offset, code_length = \
                    struct.unpack('<HHHII', f.read(14))
                sf.functions.append(FuncInfo(name_idx, arity, locals_count,
                                             code_offset, code_length))

            # Global names
            count = struct.unpack('<I', f.read(4))[0]
            for _ in range(count):
                sf.global_names.append(struct.unpack('<H', f.read(2))[0])

            # Code section
            code_len = struct.unpack('<I', f.read(4))[0]
            sf.code = bytearray(f.read(code_len))

            # Entry point
            sf.entry_point = struct.unpack('<I', f.read(4))[0]

            # Line table
            count = struct.unpack('<I', f.read(4))[0]
            for _ in range(count):
                sf.lines.append(struct.unpack('<IIH', f.read(10)))

            return sf
