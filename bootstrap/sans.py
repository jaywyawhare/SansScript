#!/usr/bin/env python3
"""SansScript Interpreter — entry point."""

import os
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lexer import LexerError
from parser import ParseError
from resolver import StaticError
from interpreter import ExitSignal, Interpreter
from sans_builtins import SansError
from source import SourceError, error_report, load_program


def fail(e):
    sys.stdout.flush()
    print(error_report(e), file=sys.stderr)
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


def test(path):
    """Run the program's top level, then each परीक्षा block of the main file."""
    from interpreter import Environment, ReturnSignal
    from resolver import test_blocks
    try:
        program = load_program(path)
        interp = Interpreter()
        interp.run(program)
    except (SourceError, LexerError, ParseError, StaticError, SansError) as e:
        fail(e)
    except SystemExit as e:
        sys.stdout.flush()
        os._exit(e.code or 0)
    passed = failed = 0
    for t in test_blocks(program):
        try:
            interp.exec_block(t.body.stmts, Environment(interp.global_env))
        except ReturnSignal:
            pass
        except SansError as e:
            sys.stdout.flush()
            print(f"✗ {t.name}: {e}")
            failed += 1
            continue
        except ExitSignal as e:
            print(f"✗ {t.name}: it ended the program (code {e.code})")
            failed += 1
            continue
        print(f"✓ {t.name}")
        passed += 1
    print(f"{passed} passed, {failed} failed")
    sys.stdout.flush()
    os._exit(1 if failed else 0)


def repl():
    from repl import main as repl_main
    sys.stdout.flush()
    os._exit(repl_main() or 0)


def main():
    if len(sys.argv) > 1 and sys.argv[1] in ('-h', '--help'):
        print("Usage: sans.py [file.sans [args...]]   (no file: interactive)\n"
              "       sans.py परीक्षा file.sans          (run its परीक्षा blocks)")
        sys.exit(0)
    # A SansScript call costs several Python frames; give the interpreter room
    # for the same 1024-deep call stack the VM allows.
    sys.setrecursionlimit(100000)
    threading.stack_size(512 * 1024 * 1024)
    if len(sys.argv) < 2:
        t = threading.Thread(target=repl)
    elif sys.argv[1] in ('परीक्षा', '--test') and len(sys.argv) > 2:
        t = threading.Thread(target=test, args=(sys.argv[2],))
    else:
        t = threading.Thread(target=run, args=(sys.argv[1],))
    t.start()
    t.join()


if __name__ == '__main__':
    main()
