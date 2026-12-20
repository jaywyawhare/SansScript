#!/usr/bin/env python3
import argparse
import ast
import io
import os
import re
import subprocess
import sys
import tokenize

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EM_DASH = chr(0x2014)
BOM = chr(0xFEFF)
PY_PRAGMAS = ("noqa", "type:", "pragma", "ruff:")
DOC_TAGS = ("@param", "@return")
FRONTEND = ("bootstrap/lexer.py", "bootstrap/parser.py", "bootstrap/resolver.py")
RUNTIME = ("bootstrap/interpreter.py", "bootstrap/sans_builtins.py", "vm/vm.c", "vm/value.c")
SELFHOST = "compiler/compiler.sans"
OPCODE_FILES = ("bootstrap/bytecode.py", "vm/opcodes.h", SELFHOST, "tools/disasm.py")
COMMENTED_SANS = ("compiler/", "lib/")
LANGUAGE_SIGNAL = re.compile(r"\braise\b|self\.error\(|\bTT\.[A-Z]|SansError\(|throw_value|runtime_error")
TEXT_SUFFIXES = (".py", ".c", ".h", ".sans", ".md", ".mjs", ".js", ".json", ".yml", ".sh", ".html", ".css")


def git(*args):
    """Run git in the repository and return its standard output.
    @return (str)"""
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def changed_files(base):
    """Files that differ between base and the working tree, without deletions.
    @return (list[str])"""
    tracked = git("diff", "--name-only", "--diff-filter=d", base).split("\n")
    untracked = git("ls-files", "--others", "--exclude-standard").split("\n")
    return sorted({f for f in tracked + untracked if f and os.path.isfile(os.path.join(ROOT, f))})


def added_lines(base, path):
    """Line numbers of path that are new since base.
    @return (set[int])"""
    if path not in git("ls-files", path).split("\n"):
        return set(range(1, len(read(path).split("\n")) + 1))
    lines = set()
    for line in git("diff", "-U0", base, "--", path).split("\n"):
        hunk = re.match(r"@@ -\S+ \+(\d+)(?:,(\d+))? @@", line)
        if hunk:
            start = int(hunk.group(1))
            lines.update(range(start, start + int(hunk.group(2) or 1)))
    return lines


def read(path):
    """Text of a file in the working tree.
    @return (str)"""
    with open(os.path.join(ROOT, path), encoding="utf-8", errors="replace") as f:
        return f.read()


def check_text(path, adds):
    """Em dashes and BOMs on added lines.
    @return (list[str])"""
    problems = []
    for n, line in enumerate(read(path).split("\n"), 1):
        if n not in adds:
            continue
        if EM_DASH in line:
            problems.append(f"{path}:{n}: em dash; use a colon, a comma, or two sentences")
        if BOM in line:
            problems.append(f"{path}:{n}: byte order mark")
    return problems


def check_py(path, adds):
    """Narration comments, and module, class, or multi-line docstrings on added Python lines.
    @return (list[str])"""
    source = read(path)
    problems = []
    for tok in tokenize.generate_tokens(io.StringIO(source).readline):
        if tok.type != tokenize.COMMENT or tok.start[0] not in adds:
            continue
        text = tok.string.lstrip("#").strip()
        if tok.start[0] == 1 and tok.string.startswith("#!"):
            continue
        if not text.startswith(PY_PRAGMAS):
            problems.append(f"{path}:{tok.start[0]}: comment; rename or extract instead")
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        doc = node.body[0] if node.body else None
        if not (isinstance(doc, ast.Expr) and isinstance(doc.value, ast.Constant) and isinstance(doc.value.value, str)):
            continue
        if not adds & set(range(doc.lineno, doc.end_lineno + 1)):
            continue
        if isinstance(node, (ast.Module, ast.ClassDef)):
            kind = "module" if isinstance(node, ast.Module) else "class"
            problems.append(f"{path}:{doc.lineno}: {kind} docstring; document functions only")
            continue
        extra = [ln.strip() for ln in doc.value.value.strip().split("\n")[1:] if ln.strip()]
        if any(not ln.startswith(DOC_TAGS) for ln in extra):
            problems.append(f"{path}:{doc.lineno}: docstring is more than one line; keep a one-line summary and @param/@return")
    return problems


def check_c(path, adds):
    """Comments on added C lines other than one-line /** */ docblocks.
    @return (list[str])"""
    problems = []
    for n, line in enumerate(read(path).split("\n"), 1):
        if n not in adds:
            continue
        code = re.sub(r'"(?:\\.|[^"\\])*"' + r"|'(?:\\.|[^'\\])*'", '""', line)
        if ("//" in code or "/*" in code) and not re.fullmatch(r"\s*/\*\*[^*].*\*/\s*", code):
            problems.append(f"{path}:{n}: comment; only a one-line /** */ docblock above a function")
    return problems


def sans_comment(line):
    """The comment on a SansScript line, outside text, or None.
    @return (str | None)"""
    quoted = False
    for i, ch in enumerate(line):
        if ch == '"' and (i == 0 or line[i - 1] != "\\"):
            quoted = not quoted
        elif not quoted and (ch == "#" or line.startswith("{-", i)):
            return line[i:]
    return None


def check_sans(path, adds):
    """Comments on added SansScript lines other than one line directly above क्रिया.
    @return (list[str])"""
    lines = read(path).split("\n")
    problems = []
    for n, line in enumerate(lines, 1):
        comment = sans_comment(line) if n in adds else None
        if comment is None or comment.startswith("#!"):
            continue
        above_function = n < len(lines) and lines[n].lstrip().startswith("क्रिया ")
        after_comment = n > 1 and lines[n - 2].strip().startswith("#")
        if line.strip() != comment or not above_function or after_comment:
            problems.append(f"{path}:{n}: comment; only one '#' line directly above a क्रिया")
    return problems


def check_mirrors(files, base):
    """Frontend, opcode, and language changes made in one toolchain only.
    @return (list[str])"""
    problems = []

    def signals(path):
        adds = added_lines(base, path)
        return any(LANGUAGE_SIGNAL.search(line) for n, line in enumerate(read(path).split("\n"), 1) if n in adds)

    frontend = [f for f in files if f in FRONTEND and signals(f)]
    if frontend and SELFHOST not in files:
        problems.append(f"{', '.join(frontend)} changed tokens or errors but {SELFHOST} did not; mirror the change there")
    if "bootstrap/bytecode.py" in files:
        missing = [f for f in OPCODE_FILES if f not in files]
        if missing:
            problems.append(f"bootstrap/bytecode.py changed but {', '.join(missing)} did not; opcodes are mirrored in all four")
    language = [f for f in files if f in FRONTEND + RUNTIME and signals(f)]
    if language and not any(f.startswith("tests/conformance/") for f in files):
        problems.append(f"{', '.join(language)} changed behaviour or errors with no tests/conformance change; pin it with a test")
    return problems


def check_commits(base):
    """Commit messages since base that are longer than one line or carry trailers or em dashes.
    @return (list[str])"""
    problems = []
    for entry in git("log", "--format=%h%x00%B%x01", f"{base}..HEAD").split("\x01"):
        if not entry.strip():
            continue
        sha, message = entry.strip().split("\x00", 1)
        lines = [ln for ln in message.strip().split("\n") if ln.strip()]
        if len(lines) > 1:
            problems.append(f"commit {sha}: message is more than one line")
        if EM_DASH in message:
            problems.append(f"commit {sha}: em dash in message")
    return problems


def main():
    """Run every check against a base revision and exit 1 on any problem."""
    parser = argparse.ArgumentParser(description="Catch mechanical review misses before you push.")
    parser.add_argument("--base", default="origin/master", help="revision to compare with (default origin/master)")
    args = parser.parse_args()
    base = git("merge-base", args.base, "HEAD").strip()
    files = changed_files(base)
    problems = []
    for path in files:
        if not path.endswith(TEXT_SUFFIXES):
            continue
        adds = added_lines(base, path)
        problems += check_text(path, adds)
        if path.endswith(".py"):
            problems += check_py(path, adds)
        elif path.endswith((".c", ".h")):
            problems += check_c(path, adds)
        elif path.endswith(".sans") and path.startswith(COMMENTED_SANS):
            problems += check_sans(path, adds)
    problems += check_mirrors(files, base)
    problems += check_commits(base)
    for p in problems:
        print(p)
    print(f"precheck: {len(files)} files, {len(problems)} problems")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
