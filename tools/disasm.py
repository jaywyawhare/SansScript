#!/usr/bin/env python3
"""SansScript Bytecode Disassembler."""

import sys
import os
import struct

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'bootstrap'))

from bytecode import SanbFile, Op


def disasm(path):
    sf = SanbFile.read(path)

    print(f"=== {path} ===")
    print(f"Strings ({len(sf.strings)}):")
    for i, s in enumerate(sf.strings):
        print(f"  [{i}] {s!r}")

    print(f"\nFunctions ({len(sf.functions)}):")
    for i, fn in enumerate(sf.functions):
        name = sf.strings[fn.name_idx] if fn.name_idx < len(sf.strings) else '?'
        print(f"  [{i}] {name}: arity={fn.arity}, locals={fn.locals_count}, "
              f"offset={fn.code_offset}, length={fn.code_length}")

    print(f"\nGlobals ({len(sf.global_names)}):")
    for i, gn in enumerate(sf.global_names):
        name = sf.strings[gn] if gn < len(sf.strings) else '?'
        print(f"  [{i}] {name}")

    print(f"\nLines ({len(sf.lines)}):")
    for off, line, file_idx in sf.lines:
        where = sf.strings[file_idx] + ': ' if file_idx < len(sf.strings) else ''
        print(f"  {off:04d} -> {where}पङ्क्ति {line}")

    print(f"\nCode ({len(sf.code)} bytes):")
    print(f"Entry point: function #{sf.entry_point}")
    print()

    # A function body sits inside its enclosing function behind a JMP (the entry
    # function spans the whole code section), so each body is shown once, under
    # its own heading.
    bodies = {fn.code_offset: fn for k, fn in enumerate(sf.functions) if k != sf.entry_point}
    for fn in sf.functions:
        name = sf.strings[fn.name_idx] if fn.name_idx < len(sf.strings) else '?'
        print(f"--- {name} ---")
        skip = {off: b for off, b in bodies.items() if b is not fn}
        disasm_code(sf.code, fn.code_offset, fn.code_offset + fn.code_length, sf.strings, skip)
        print()


def disasm_code(code, start, end, strings, skip=None):
    skip = skip or {}
    i = start
    while i < end:
        if i in skip:
            fn = skip[i]
            name = strings[fn.name_idx] if fn.name_idx < len(strings) else '?'
            print(f"  {i:04x}: ... body of {name} ({fn.code_length} bytes)")
            i += fn.code_length
            continue
        offset = i
        op_byte = code[i]
        i += 1
        try:
            op = Op(op_byte)
        except ValueError:
            print(f"  {offset:04x}: ??? (0x{op_byte:02x})")
            continue

        # Decode operands
        if op in (Op.PUSH_INT,):
            val = struct.unpack_from('<q', code, i)[0]
            i += 8
            print(f"  {offset:04x}: {op.name} {val}")
        elif op in (Op.PUSH_STR, Op.PUSH_DEC):
            idx = struct.unpack_from('<H', code, i)[0]
            i += 2
            s = strings[idx] if idx < len(strings) else '?'
            print(f"  {offset:04x}: {op.name} [{idx}] {s!r}")
        elif op in (Op.PUSH_SMALL,):
            val = struct.unpack_from('<b', code, i)[0]
            i += 1
            print(f"  {offset:04x}: {op.name} {val}")
        elif op in (Op.LOAD_LOCAL, Op.STORE_LOCAL, Op.LOAD_GLOBAL, Op.STORE_GLOBAL):
            slot = struct.unpack_from('<H', code, i)[0]
            i += 2
            print(f"  {offset:04x}: {op.name} slot={slot}")
        elif op in (Op.JMP, Op.JMP_IF_FALSE, Op.JMP_IF_TRUE, Op.LOOP, Op.TRY_BEGIN):
            off = struct.unpack_from('<i', code, i)[0]
            i += 4
            target = i + off
            print(f"  {offset:04x}: {op.name} -> {target:04x} (offset={off})")
        elif op == Op.CALL:
            argc = code[i]
            i += 1
            print(f"  {offset:04x}: {op.name} argc={argc}")
        elif op == Op.MAKE_FUNC:
            fn_idx = struct.unpack_from('<H', code, i)[0]
            ncap = code[i + 2]
            i += 3
            print(f"  {offset:04x}: {op.name} fn={fn_idx} captures={ncap}")
        elif op == Op.LOAD_CAPTURE:
            print(f"  {offset:04x}: {op.name} {code[i]}")
            i += 1
        elif op in (Op.LIST_NEW, Op.MAP_NEW):
            count = struct.unpack_from('<H', code, i)[0]
            i += 2
            print(f"  {offset:04x}: {op.name} count={count}")
        elif op == Op.PROP_GET:
            name_idx = struct.unpack_from('<H', code, i)[0]
            i += 2
            argc = code[i]
            i += 1
            name = strings[name_idx] if name_idx < len(strings) else '?'
            print(f"  {offset:04x}: {op.name} .{name} argc={argc}")
        else:
            print(f"  {offset:04x}: {op.name}")


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: disasm.py <file.sanb>")
        sys.exit(1)
    disasm(sys.argv[1])
