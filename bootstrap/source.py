"""Reading a program from disk: its text, #!सन्धिः, and the files it imports.

`"<path>" आनीयताम् ।` is replaced by the statements of that file, each file
once. A path is taken relative to the importing file; a bare file name that is
not there is looked up in the standard library (lib/). The file is known by its
name without .sans, its module: the importer reaches its top-level names as
`<module> स्य <name>`. The self-hosted compiler resolves imports the same way
(see आयात in compiler/compiler.sans).
"""

import os
import re

from ast_nodes import ImportStmt, Program
from lexer import (
    LexerError,
    _is_ident_char,
    _is_ident_start,
    preprocess_sandhi,
    tokenize,
)
from parser import module_alias, parse
from resolver import StaticError

LIB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'lib')


# Text of every file read, by its name in error messages ('' for the main file).
SOURCES = {}


class SourceError(Exception):
    """A file that cannot be read."""


def error_report(e):
    """'error: <message>' and, when the error has a line, that line of the source."""
    out = f"error: {e}"
    line, file = getattr(e, 'line', None), getattr(e, 'file', '')
    text = SOURCES.get(file)
    if line and text is not None:
        lines = text.split('\n')
        if 0 < line <= len(lines) and lines[line - 1].strip():
            out += f"\n  {line:>4} | {lines[line - 1].rstrip()}"
    return out


def directory(path):
    """Everything up to and including the last '/', or '' if there is none."""
    return path[:path.rfind('/') + 1]


def normalize(path):
    """The path with '.' and 'x/..' segments removed, as a key for 'already imported'."""
    out = []
    for seg in path.split('/'):
        if seg in ('', '.'):
            continue
        if seg == '..' and out and out[-1] != '..':
            out.pop()
        else:
            out.append(seg)
    return ('/' if path.startswith('/') else '') + '/'.join(out)


def read_text(path):
    try:
        with open(path, encoding='utf-8') as f:
            source = f.read()
    except OSError:
        raise SourceError(f"cannot read file: {path}")
    return source


def prepare(source):
    """The text the lexer sees: #!सन्धिः splits fused words first."""
    if re.search(r'^\s*#!सन्धिः', source, re.MULTILINE):
        source = preprocess_sandhi(source)
    return source


def parse_text(source, display='', module='', aliases=None):
    """Parse one file's text into a Program.
    @param display (str) the file's name in error messages, '' for the main file
    @param module (str) the name it is imported as"""
    SOURCES[display] = source
    try:
        tokens = tokenize(prepare(source))
    except LexerError as e:
        raise LexerError(e.msg, e.line, e.col, display)
    return parse(tokens, display, module, aliases)


def parse_file(path, display='', module=''):
    return parse_text(read_text(path), display, module)


def is_name(word):
    return bool(word) and _is_ident_start(word[0]) and all(_is_ident_char(c) for c in word)


def find_import(importer, rel, lib_dir):
    """The file `rel` names, as written or with .sans added: next to the importer,
    or for a bare name in the library."""
    for name in (rel,) if rel.endswith('.sans') else (rel, rel + '.sans'):
        joined = name if name.startswith('/') else directory(importer) + name
        if os.path.isfile(joined):
            return joined
        if '/' not in name and lib_dir and os.path.isfile(os.path.join(lib_dir, name)):
            return lib_dir + '/' + name
    return None


def expand_imports(program, file_path, seen, lib_dir=LIB_DIR):
    """Replace each import in program by the imported file's statements, once per file.
    @param seen (dict) normalized path -> module name"""
    stmts = []
    for s in program.stmts:
        if not isinstance(s, ImportStmt):
            stmts.append(s)
            continue
        target = find_import(file_path, s.path, lib_dir)
        if target is None:
            raise StaticError(s.line, f"cannot import '{s.path}': file not found", s.file)
        key = normalize(target)
        if key in seen:
            continue
        module = module_alias(s.path)
        if not is_name(module):
            raise StaticError(s.line, f"cannot import '{s.path}': a module's file name must be a "
                                      "Devanagari name", s.file)
        if module in seen.values():
            raise StaticError(s.line, f"cannot import '{s.path}': another file is already "
                                      f"imported as '{module}'", s.file)
        seen[key] = module
        stmts.extend(expand_imports(parse_file(target, s.path, module), target, seen, lib_dir))
    return stmts


def load_program(path, lib_dir=LIB_DIR, text=None):
    """The main file's program with every import replaced by the imported statements.
    @param text (str | None) the main file's text, when it differs from what is on disk"""
    main = parse_file(path) if text is None else parse_text(text)
    stmts = expand_imports(main, path, {normalize(path): ''}, lib_dir)
    return Program(stmts=stmts, pragmas=main.pragmas, line=1)
