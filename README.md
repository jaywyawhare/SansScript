# SansScript

SansScript is a Devanagari-first programming language with:

- A Python bootstrap toolchain (`bootstrap/`)
- A bytecode VM in C (`vm/`)
- A self-hosted compiler written in SansScript (`compiler/compiler.sans`)

## Repo Layout

- `bootstrap/`: lexer, parser, interpreter, and bootstrap compiler (`.sans -> .sanb`)
- `vm/`: `sansvm` runtime for `.sanb` bytecode
- `compiler/compiler.sans`: self-hosted compiler source
- `examples/*.sans`: runnable examples
- `grammar/spec.md`: grammar and language reference
- `panini/`: Pāṇini-style declarative rule engine (sandhi, derivation, kāraka, samāsa research code)
- `tests/conformance/`: programs every toolchain must agree on
- `tools/`: conformance runner, regression script, `.sanb` fuzzer, disassembler

## Quick Start

```bash
make -C vm                                           # build the VM first

python3 bootstrap/sans.py examples/namaste.sans      # run with the interpreter

./sansc examples/fizzbuzz.sans -o /tmp/fizzbuzz.sanb # compile with the bootstrap compiler
./vm/sansvm /tmp/fizzbuzz.sanb

./sansc examples/fizzbuzz.sans -o /tmp/fizzbuzz.sanb --selfhost   # or with the self-hosted compiler
./vm/sansvm /tmp/fizzbuzz.sanb
```

## Tests

```bash
python3 tools/conformance.py          # every tests/conformance program on all three toolchains
./tools/regression.sh                 # examples, self-hosting fixed point (Gen2 == Gen3), interpreter/VM parity
python3 -m unittest bootstrap.test_frontend
python3 -m unittest discover -s panini -t .
make -C vm asan && python3 tools/fuzz_sanb.py --vm vm/sansvm_asan   # corrupted .sanb files must never crash the VM
```

A conformance test is a `.sans` program with its expected output in `.out`;
`.err` holds the expected first line of standard error for a program that
must fail. The interpreter, the bootstrap compiler + VM and the self-hosted
compiler + VM must all agree with it.

## Syntax

SansScript uses:

- `।` and `॥` delimiters
- block closure with `इति ।`
- keywords such as `मान`, `यदि`, `यावत्`, `क्रिया`, `प्रतिददातु`
- logical operators `च`, `वा`, `न`

What sets it apart:

- **Arguments by role.** Parameters declare a kāraka, their case ending must fit it, and calls can name roles instead of relying on order:

  ```
  क्रिया दा (दाता@कर्तृ, फलम्@कर्म, मित्राय@सम्प्रदान) ॥
      दाता + " " + मित्र + " " + फल + " ददाति" मुद्र्यताम् ।
  इति ।
  दा("सीतायै"@सम्प्रदान, "फलम्"@कर्म, "रामः"@कर्तृ) ।    # रामः सीतायै फलम् ददाति
  ```

- **Strict values.** 64-bit integers that error on overflow, no implicit conversions (`"क" * 3` and `1 < "2"` are errors, `1 == सत्य` is `असत्य`), no negative indexing, no truthiness (`यदि 0` and `न ""` are errors; conditions must be सत्य/असत्य).
- **Checked before running.** Unknown names, loop exits outside loops and wrong builtin arity are reported with a line number before anything runs.
- **Script-aware text.** `स्य अक्षराणि` splits text into written syllables; `#!देवाङ्काः` prints numbers as `१२३`; `#!sandhi` reads fused words like `रामश्च`.

See full grammar and semantics: [grammar/spec.md](grammar/spec.md).

## Fibonacci Example

```sans
मान n 20 भवतु ।
मान अ 0 भवतु ।
मान ब 1 भवतु ।
मान i 0 भवतु ।

यावत् i < n ॥
    अ इति मुद्र्यताम् ।
    मान अगला अ + ब भवतु ।
    अ ← ब ।
    ब ← अगला ।
    i ← i + 1 ।
इति ।
```

## License

DBaJ-GPL
