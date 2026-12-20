#!/usr/bin/env python3
"""SansScript Bytecode Compiler — entry point."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lexer import LexerError
from parser import ParseError
from resolver import StaticError
from compiler import Compiler, CompileError
from source import SourceError, error_report, load_program


def main():
    if len(sys.argv) < 2:
        print("Usage: sansc.py <file.sans> [-o output.sanb]", file=sys.stderr)
        sys.exit(1)
    path = sys.argv[1]
    out = os.path.splitext(path)[0] + '.sanb'
    if '-o' in sys.argv and sys.argv.index('-o') + 1 < len(sys.argv):
        out = sys.argv[sys.argv.index('-o') + 1]
    try:
        Compiler().compile(load_program(path)).write(out)
    except (SourceError, LexerError, ParseError, StaticError, CompileError) as e:
        print(error_report(e), file=sys.stderr)
        sys.exit(1)
    print(f"Compiled: {path} -> {out}")


if __name__ == '__main__':
    main()
