"""Interactive SansScript: one statement (or block) at a time, in one program.

A line that is a bare expression has its value printed. A statement that is
not finished yet (an open ॥ block, a missing ।) is continued on the next line.
Names defined earlier stay defined; an error is reported and the session goes on.
"""

import sys

from ast_nodes import DeclStmt, FuncDef, Program
from interpreter import ExitSignal, Interpreter
from lexer import LexerError
from parser import ParseError
from resolver import StaticError, resolve
from sans_builtins import Output, SansError
from source import SourceError, error_report, expand_imports, parse_text

BANNER = ("SansScript — type a statement, or an expression to see its value.\n"
          "A block continues until its इति ।  Ctrl-D leaves.")
ERRORS = (SourceError, LexerError, ParseError, StaticError, SansError)


def unfinished(e):
    """The parser ran out of input: wait for more lines."""
    return 'end of file' in str(e) or 'unterminated' in str(e)


class Session:
    def __init__(self):
        self.interp = Interpreter()
        self.functions = {}
        self.globals = set()
        self.imported = set()

    def parse(self, text):
        """The program for text, trying it as an expression to print first."""
        if '॥' not in text and not text.rstrip().endswith('।'):
            try:
                return parse_text(text + ' मुद्र्यताम् ।')
            except (LexerError, ParseError):
                pass
        return parse_text(text)

    def run(self, program):
        stmts = expand_imports(program, './', self.imported)
        program = Program(stmts=stmts, pragmas=program.pragmas, line=1)
        resolve(program, self.functions, self.globals)
        if 'देवाङ्काः' in program.pragmas:
            Output.deva_digits = True
        for s in program.stmts:
            self.interp.exec_stmt(s, self.interp.global_env)
            if isinstance(s, DeclStmt):
                self.globals.add(s.name)
            elif isinstance(s, FuncDef):
                self.globals.add(s.name)
                self.functions[s.name] = s


def main():
    try:
        import readline  # noqa: F401  (line editing and history)
    except ImportError:
        pass
    session = Session()
    print(BANNER)
    buffer = ''
    while True:
        try:
            line = input('... ' if buffer else 'सं> ')
        except EOFError:
            print()
            return 0
        except KeyboardInterrupt:
            print()
            buffer = ''
            continue
        buffer += line + '\n'
        if not buffer.strip():
            buffer = ''
            continue
        try:
            program = session.parse(buffer)
        except (LexerError, ParseError) as e:
            if not unfinished(e):
                print(error_report(e), file=sys.stderr)
                buffer = ''
            continue
        buffer = ''
        try:
            session.run(program)
        except ExitSignal as e:
            sys.stdout.flush()
            return e.code
        except ERRORS as e:
            sys.stdout.flush()
            print(error_report(e), file=sys.stderr)
        sys.stdout.flush()
