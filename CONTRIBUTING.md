# Contributing to SansScript

Read this page before you open a pull request (PR).

## The flow

```
open an issue  ->  agree on it  ->  open a PR  ->  review & merge
```

1. Open an issue for any change to the language: syntax, semantics, error text, or the standard library. Describe what a program would look like and what it would print.
2. Wait until the maintainer agrees on the issue. Fixes to tooling, docs, and clear bugs can skip this step.
3. Open a PR that links the issue with `Closes #N`.

## Pull request rules

- Keep each PR small and change only what the issue asks for.
- A language change lands in the interpreter, the bootstrap compiler with the VM, and the self-hosted compiler together, with a conformance test. [`AGENTS.md`](AGENTS.md) lists what is mirrored where.
- Describe any change in what an existing program prints or how it fails.
- You are responsible for every line you submit, including lines an AI assistant wrote.

## Before you push

Most review rounds are spent on mechanical misses. Catch them yourself first.

1. Run the precheck: `python3 tools/precheck.py` (base `origin/master` by default).
   It is standard library only. It flags em dashes, BOMs, narration comments,
   multi-line docstrings, a frontend or opcode change made in one toolchain only,
   a language change without a conformance test, and commit messages longer than
   one line. CI runs it on every pull request.
2. Run the suites in [`AGENTS.md`](AGENTS.md#setup-and-commands). `tools/conformance.py`
   and `tools/regression.sh` are the ones that catch a toolchain that disagrees.

### Checklist

- A new conformance test fails on `master` and passes on your branch.
- Every new error message has an `.err` test, and the message is in English, lowercase, and names the value at fault.
- Gen2 and Gen3 of the self-hosted compiler are identical.
- `grammar/spec.md` describes the new behaviour; `README.md` shows it if users will reach for it.
- Reuse existing helpers; search for the error text or AST shape before you write a new function.
- One-line doxygen docstrings only; no narration comments or em dashes.
- `.sans` files are formatted with `tools/fmt.py`.
