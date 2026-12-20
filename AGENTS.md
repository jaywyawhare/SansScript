# AGENTS.md

Guidance for people and AI coding agents working in this repository. SansScript
is a programming language written in Devanagari with Sanskrit word order. It
has three toolchains that must agree exactly: a Python interpreter, a Python
compiler to `.sanb` bytecode run on a C VM, and a compiler written in
SansScript itself. Keep changes small, match the surrounding code, and respect
the invariants below.

## Setup and commands

- Python 3.10+ (standard library only) and a C11 compiler. Build the VM with `make -C vm`; `make -C vm asan` builds `vm/sansvm_asan` with AddressSanitizer and UBSan.
- Run a program with `./sans FILE`, its tests with `./sans परीक्षा FILE`, and the REPL with `./sans`. Compile with `./sansc FILE -o OUT.sanb` (add `--selfhost` for the self-hosted compiler) and run with `vm/sansvm OUT.sanb`.
- Before pushing, run `python3 tools/precheck.py` and every suite below. CI runs the same.

```bash
python3 tools/conformance.py                 # every tests/conformance program on all three toolchains
./tools/regression.sh                        # examples, interpreter/VM parity, self-hosting fixed point
python3 -m unittest bootstrap.test_frontend bootstrap.test_repl tools.test_fmt
python3 -m unittest discover -s panini -t .
python3 tools/fmt.py --check examples/*.sans lib/*.sans compiler/*.sans tests/conformance/*.sans tests/conformance/modules/*.sans tests/conformance/modules/other/*.sans
for f in lib/*.sans; do ./sans परीक्षा "$f" || exit 1; done
SANSVM=vm/sansvm_asan ASAN_OPTIONS=detect_leaks=0 python3 tools/conformance.py
python3 tools/fuzz_sanb.py --vm vm/sansvm_asan --runs 1000
./web/build.sh && node tools/test_web.mjs    # needs emscripten
```

- `python3 tools/conformance.py NAME` runs one test. A conformance test is `tests/conformance/NAME.sans` with its expected standard output in `NAME.out`, the expected first line of standard error in `NAME.err` for a program that must fail, and an exit code in `NAME.code` when it is neither 0 nor 1.
- `ruff check bootstrap tools` must not report more findings than it does on `master`.

## Architecture invariant

The interpreter, the bootstrap compiler with the VM, and the self-hosted
compiler with the VM are one language. For every program they print the same
output, fail with the same first error line, and exit with the same code. A
language change lands in all three in the same commit, with a conformance test
that pins the new behaviour and each new error message.

Prefer a desugaring to a new runtime feature. Most constructs (`अनुसारम्`,
unpacking, `वारम्`, `अन्ते`, `अपेक्ष्यताम्`, interpolation) are rewritten by the
parser into nodes that already exist, so the interpreter and both code
generators need no change. Hidden names a desugaring introduces start with `·`,
which no program can write.

The self-hosted compiler must compile itself to a fixed point: the second and
third generations are byte for byte identical (`tools/regression.sh` checks it).
It runs on the VM, so it may use only what the language already has.

Where things live:

| Path | What |
|------|------|
| `bootstrap/lexer.py`, `parser.py`, `resolver.py` | Tokens, the AST with every desugaring, and the static checks run before any code |
| `bootstrap/interpreter.py`, `sans_builtins.py` | The tree-walking interpreter, builtins, properties, and value formatting |
| `bootstrap/compiler.py`, `bytecode.py` | The bootstrap code generator and the `.sanb` writer and opcode numbers |
| `bootstrap/source.py`, `repl.py`, `sans.py`, `sansc.py` | Imports and modules, the REPL, and the command-line entry points |
| `compiler/compiler.sans` | The self-hosted compiler: lexer, parser, checks, and code generator in one file |
| `vm/` | The loader and verifier, values, the VM loop, and the Pāṇini helpers |
| `lib/` | The standard library, in SansScript, with its own `परीक्षा` blocks |
| `panini/` | The Pāṇini rule engine (sandhi, derivation, kāraka, samāsa) |
| `tools/` | Conformance runner, regression script, formatter, disassembler, fuzzer, precheck |
| `grammar/spec.md` | The language reference; every user-visible behaviour is described here |

Things that are mirrored and must change together:

- Opcodes: `bootstrap/bytecode.py`, `vm/opcodes.h`, the `ओ_` constants in `compiler/compiler.sans`, and `tools/disasm.py`.
- Keywords and tokens: `bootstrap/lexer.py`, the keyword table in `compiler/compiler.sans`, and `editors/vscode/syntaxes/sansscript.tmLanguage.json`.
- Builtins and properties: `bootstrap/sans_builtins.py`, `vm/vm.c`, `BUILTIN_OPS` in `bootstrap/compiler.py`, `BUILTIN_ARITY` in `bootstrap/resolver.py`, and the `बिल्टिन_` tables in `compiler/compiler.sans`.
- Value formatting (integers, decimals, lists, maps, `#!देवाङ्काः`): `sans_builtins.py` and `format_value` in `vm/vm.c`, character for character.
- The Pāṇini tables (vibhakti, sandhi, verb frames): `sans_builtins.py`, `vm/panini.c`, and `compiler/compiler.sans`, in the same order.

## Language rules

- Code is Devanagari only. Outside text and comments, a Latin letter or a digit `0-9` is an error. Every keyword and operator has a Devanagari form; a new one needs a Devanagari word, not a symbol.
- Statements are verb-final (SOV). A new statement ends with its verb and `।`; a block opens with `॥` and closes with `इति ।`. Do not add constructs that copy another language's word order.
- No implicit conversions and no truthiness. Every operation names the types it takes and fails on anything else.
- Errors are in English and start lowercase: `error: line N: message`, with the file for an imported one. Name the value or name at fault (`unknown name 'गणन' (did you mean 'गणना'?)`). Type names in messages are `int`, `decimal`, `text`, `bool`, `list`, `map`, `function`.
- Check before running what can be checked: names, constants, arity of builtins, loop exits. Errors found this way cannot be caught.

## Conventions

- Put a docstring only on a function: one line in doxygen form, saying what it does; add `@param name (type)` and `@return (type)` lines when the signature does not make them obvious. In C use `/** … */`; in SansScript, one `#` line directly above `क्रिया`. Thin pass-through functions take none.
- Do not write narration comments: no inline notes, no banners, no "why" stories, no commented-out code. Rename or extract instead. Keep only machine-read lines such as shebangs, `#!` pragmas, and `# noqa`.
- Do not use em dashes anywhere, in code or prose.
- Reuse before you write. Search for the helper, the error text, or the AST shape you need; extend an existing function with a parameter rather than adding a near copy.
- No dead code, no defensive branches for states that cannot happen, and no compatibility shims for old syntax.
- Python and C stay standard library only. Do not add a dependency.
- Format SansScript with `tools/fmt.py`; it is the only style for `.sans` files.

## Commits

Use short, one-line commit messages. Do not add trailers.

## Do not

- Do not change one toolchain without the others, or a mirrored table in one place only.
- Do not add a feature without a conformance test, or an error message without an `.err` test.
- Do not let Gen2 and Gen3 of the self-hosted compiler differ.
- Do not add Latin keywords, ASCII digits in code, or English words outside text and comments.
- Do not add em dashes, module docstrings, multi-line docstrings, or narration comments.
