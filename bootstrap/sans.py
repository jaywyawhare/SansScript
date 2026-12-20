#!/usr/bin/env python3
"""SansScript Interpreter — entry point."""

import os
import re
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lexer import tokenize, preprocess_sandhi, LexerError
from parser import parse, ParseError
from resolver import StaticError
from interpreter import Interpreter
from sans_builtins import SansError


def fail(msg):
    sys.stdout.flush()
    print(f"त्रुटि: {msg}", file=sys.stderr)
    os._exit(1)


def run(path):
    try:
        with open(path, encoding='utf-8') as f:
            source = f.read()
    except OSError:
        fail(f"सञ्चिका पठितुं न शक्यते: {path}")
    try:
        if re.search(r'^\s*#!sandhi', source, re.MULTILINE):
            source = preprocess_sandhi(source)
        Interpreter().run(parse(tokenize(source)))
    except (LexerError, ParseError, StaticError, SansError) as e:
        fail(e)
    except SystemExit as e:
        sys.stdout.flush()
        os._exit(e.code or 0)
    sys.stdout.flush()
    os._exit(0)


def main():
    if len(sys.argv) < 2:
        print("Usage: sans.py <file.sans>", file=sys.stderr)
        sys.exit(1)
    # A SansScript call costs several Python frames; give the interpreter room
    # for the same 1024-deep call stack the VM allows.
    sys.setrecursionlimit(100000)
    threading.stack_size(512 * 1024 * 1024)
    t = threading.Thread(target=run, args=(sys.argv[1],))
    t.start()
    t.join()


if __name__ == '__main__':
    main()
