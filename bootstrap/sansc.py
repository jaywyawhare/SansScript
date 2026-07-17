#!/usr/bin/env python3
"""SansScript v2 Bytecode Compiler — entry point."""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lexer import tokenize, preprocess_sandhi, LexerError
from parser import parse, ParseError
from compiler import Compiler, CompileError


def main():
    if len(sys.argv) < 2:
        print("Usage: sansc.py <file.sans> [-o output.sanb]", file=sys.stderr)
        sys.exit(1)

    path = sys.argv[1]
    out = None
    if '-o' in sys.argv:
        idx = sys.argv.index('-o')
        if idx + 1 < len(sys.argv):
            out = sys.argv[idx + 1]

    if out is None:
        base = os.path.splitext(path)[0]
        out = base + '.sanb'

    try:
        with open(path, 'r', encoding='utf-8') as f:
            source = f.read()
    except FileNotFoundError:
        print(f"File not found: {path}", file=sys.stderr)
        sys.exit(1)

    try:
        # Apply sandhi preprocessing if #!sandhi pragma present (at line start only)
        import re
        if re.search(r'^\s*#!sandhi', source, re.MULTILINE):
            source = preprocess_sandhi(source)
        tokens = tokenize(source)
        ast = parse(tokens)
        compiler = Compiler()
        sanb = compiler.compile(ast)
        sanb.write(out)
        print(f"Compiled: {path} -> {out}")
    except (LexerError, ParseError) as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except CompileError as e:
        print(f"Compile error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
