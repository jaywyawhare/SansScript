# SansScript (v2)

SansScript v2 is a Devanagari-first programming language with:

- A Python bootstrap toolchain (`bootstrap/`)
- A bytecode VM in C (`vm/`)
- A self-hosted compiler written in SansScript (`compiler/compiler.sans`)

This repository now treats **`.sans` + v2 grammar** as the active syntax.

## Repo Layout

- `bootstrap/`: lexer, parser, interpreter, and bootstrap compiler (`.sans -> .sanb`)
- `vm/`: `sansvm` runtime for `.sanb` bytecode
- `compiler/compiler.sans`: self-hosted compiler source (v2 syntax)
- `examples/*.sans`: runnable v2 examples
- `grammar/spec.md`: v2 grammar and language reference
- `panini/`: Phase 1 Panini-style declarative rule engine

## Quick Start

### 1) Run with interpreter

```bash
python3 bootstrap/sans.py examples/namaste.sans
```

### 2) Compile to bytecode (bootstrap compiler)

```bash
./sansc examples/fizzbuzz.sans -o /tmp/fizzbuzz.sanb
./vm/sansvm /tmp/fizzbuzz.sanb
```

### 3) Compile with self-hosted compiler

```bash
./sansc examples/fizzbuzz.sans -o /tmp/fizzbuzz.sanb --selfhost
./vm/sansvm /tmp/fizzbuzz.sanb
```

## Build VM

```bash
make -C vm
```

## Regression Tests

```bash
./tools/regression.sh
```

Covers:

- Interpreter correctness on examples
- Bootstrap -> self-host compiler chain
- Gen2 -> Gen3 fixed-point bytecode equality

Panini engine unit tests:

```bash
python3 -m unittest \
  panini.test_rule_engine \
  panini.test_sandhi_phase2 \
  panini.test_derivation_phase3 \
  panini.test_phase4_policies \
  panini.test_phase5_paninian \
  panini.test_phase6_scoping \
  panini.test_phase7_reverse_sandhi \
  panini.test_phase8_lexicon \
  panini.test_phase9_ranking \
  panini.test_phase10_karaka \
  panini.test_phase11_samasa \
  panini.test_phase12_krt_taddhita \
  panini.test_phase13_paradigms \
  panini.test_phase14_internal_sandhi \
  panini.test_phase15_conformance \
  panini.test_phase16_valency \
  panini.test_phase17_benchmark \
  panini.test_phase18_report_io \
  panini.test_phase19_benchmark_categories \
  panini.test_phase20_conformance_extended \
  panini.test_phase21_claim_audit \
  panini.test_phase22_scholarly_audit
```

## Active Syntax

SansScript v2 uses:

- `।` and `॥` delimiters
- block closure with `इति ।`
- keywords such as `मान`, `यदि`, `यावत्`, `क्रिया`, `प्रतिददातु`
- logical operators `च`, `वा`, `न`

See full grammar: [grammar/spec.md](grammar/spec.md).

## Fibonacci Example (v2)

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
