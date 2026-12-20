#!/usr/bin/env python3
"""Run every tests/conformance program through all three toolchains and compare.

Modules the tests import live in tests/conformance/modules/.
Each test is NAME.sans with NAME.out (expected stdout) and, for programs that
must fail, NAME.err (expected first line of stderr; exit status must be 1).
The toolchains are the interpreter, the bootstrap compiler + VM, and the
self-hosted compiler + VM.
"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "tests" / "conformance"
VM = Path(os.environ["SANSVM"]).resolve() if os.environ.get("SANSVM") else ROOT / "vm" / "sansvm"


def run(cmd, timeout=30):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        return -1, "", "TIMEOUT"


def via_interpreter(src, tmp):
    return run([sys.executable, str(ROOT / "bootstrap" / "sans.py"), str(src)])


def via_compiler(compile_cmd):
    def go(src, tmp):
        out = Path(tmp) / (src.stem + ".sanb")
        code, so, se = run(compile_cmd(src, out))
        if code != 0:
            return code, "", se
        return run([str(VM), str(out)])
    return go


def build_selfhost(tmp):
    gen1 = Path(tmp) / "compiler.sanb"
    code, _, se = run([sys.executable, str(ROOT / "bootstrap" / "sansc.py"),
                       str(ROOT / "compiler" / "compiler.sans"), "-o", str(gen1)], timeout=120)
    if code != 0:
        sys.exit(f"cannot build self-hosted compiler:\n{se}")
    return gen1


def main():
    only = set(sys.argv[1:])
    with tempfile.TemporaryDirectory() as tmp:
        gen1 = build_selfhost(tmp)
        paths = {
            "interpreter": via_interpreter,
            "bootstrap+vm": via_compiler(lambda s, o: [sys.executable, str(ROOT / "bootstrap" / "sansc.py"), str(s), "-o", str(o)]),
            "selfhost+vm": via_compiler(lambda s, o: [str(VM), str(gen1), str(s), str(o), str(ROOT / "lib")]),
        }
        passed = failed = 0
        for src in sorted(TESTS.glob("*.sans")):
            if only and src.stem not in only:
                continue
            want_out = src.with_suffix(".out").read_text() if src.with_suffix(".out").exists() else ""
            err_file = src.with_suffix(".err")
            want_err = err_file.read_text().strip() if err_file.exists() else None
            code_file = src.with_suffix(".code")
            want_code = int(code_file.read_text()) if code_file.exists() else (1 if want_err else 0)
            for name, fn in paths.items():
                code, out, err = fn(src, tmp)
                problems = []
                if out != want_out:
                    problems.append(f"stdout:\n--- want\n{want_out}--- got\n{out}")
                if want_err is None and code != want_code:
                    problems.append(f"exit {code} (want {want_code}), stderr: {err.strip()[:300]}")
                if want_err is not None:
                    first = err.strip().splitlines()[0] if err.strip() else ""
                    if code != 1 or first != want_err:
                        problems.append(f"want exit 1 + stderr '{want_err}', got exit {code} + '{first}'")
                if problems:
                    failed += 1
                    print(f"FAIL {src.stem} [{name}]")
                    for p in problems:
                        print("   " + p.replace("\n", "\n   "))
                else:
                    passed += 1
        print(f"\nconformance: {passed} passed, {failed} failed")
        sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
