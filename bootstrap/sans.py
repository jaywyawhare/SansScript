#!/usr/bin/env python3
"""SansScript v2 Interpreter — entry point."""

import sys
import os

# Allow imports from bootstrap/ when run directly
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lexer import tokenize, preprocess_sandhi, LexerError
from parser import parse, ParseError
from interpreter import Interpreter


def main():
    if len(sys.argv) < 2:
        print("Usage: sans.py <file.sans>", file=sys.stderr)
        sys.exit(1)

    path = sys.argv[1]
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
        interp = Interpreter()
        interp.run(ast)
    except LexerError as e:
        print(f"Lexer error: {e}", file=sys.stderr)
        sys.exit(1)
    except ParseError as e:
        print(f"Parse error: {e}", file=sys.stderr)
        sys.exit(1)
    except RuntimeError as e:
        print(f"Runtime error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
