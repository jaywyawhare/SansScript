#!/usr/bin/env python3
"""SansScript Bytecode Compiler — entry point."""

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lexer import tokenize, preprocess_sandhi, LexerError
from parser import parse, ParseError
from resolver import StaticError
from compiler import Compiler, CompileError


def main():
    if len(sys.argv) < 2:
        print("Usage: sansc.py <file.sans> [-o output.sanb]", file=sys.stderr)
        sys.exit(1)
    path = sys.argv[1]
    out = os.path.splitext(path)[0] + '.sanb'
    if '-o' in sys.argv and sys.argv.index('-o') + 1 < len(sys.argv):
        out = sys.argv[sys.argv.index('-o') + 1]
    try:
        with open(path, encoding='utf-8') as f:
            source = f.read()
    except OSError:
        print(f"त्रुटि: सञ्चिका पठितुं न शक्यते: {path}", file=sys.stderr)
        sys.exit(1)
    try:
        if re.search(r'^\s*#!sandhi', source, re.MULTILINE):
            source = preprocess_sandhi(source)
        Compiler().compile(parse(tokenize(source))).write(out)
    except (LexerError, ParseError, StaticError, CompileError) as e:
        print(f"त्रुटि: {e}", file=sys.stderr)
        sys.exit(1)
    print(f"Compiled: {path} -> {out}")


if __name__ == '__main__':
    main()
