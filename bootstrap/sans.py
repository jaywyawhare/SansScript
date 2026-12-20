#!/usr/bin/env python3
"""SansScript Interpreter — entry point."""

import os
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lexer import LexerError
from parser import ParseError
from resolver import StaticError
from interpreter import Interpreter
from sans_builtins import SansError
from source import SourceError, load_program


def fail(msg):
    sys.stdout.flush()
    print(f"error: {msg}", file=sys.stderr)
    os._exit(1)


def run(path):
    try:
        Interpreter().run(load_program(path))
    except (SourceError, LexerError, ParseError, StaticError, SansError) as e:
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
