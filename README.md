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
- `lib/`: the standard library, written in SansScript (`सूची.sans`, `पाठ.sans`, `गणित.sans`)
- `grammar/spec.md`: grammar and language reference
- `web/`: browser playground (the VM and self-hosted compiler in WebAssembly)
- `editors/vscode/`: syntax highlighting for VS Code
- `panini/`: Pāṇini-style declarative rule engine (sandhi, derivation, kāraka, samāsa research code)
- `tests/conformance/`: programs every toolchain must agree on
- `tools/`: formatter, conformance runner, regression script, `.sanb` fuzzer, disassembler

## Quick Start

```bash
make -C vm                                           # build the VM first

./sans examples/word_count.sans                      # run with the interpreter
./sans                                               # or start the REPL

./sansc examples/fizzbuzz.sans -o /tmp/fizzbuzz.sanb # compile with the bootstrap compiler
./vm/sansvm /tmp/fizzbuzz.sanb

./sansc examples/fizzbuzz.sans -o /tmp/fizzbuzz.sanb --selfhost   # or with the self-hosted compiler
./vm/sansvm /tmp/fizzbuzz.sanb

python3 tools/fmt.py examples/*.sans                 # format source in place (--check to only report)
./web/build.sh && python3 -m http.server -d web      # browser playground (needs emscripten)
```

## Tests

```bash
python3 tools/conformance.py          # every tests/conformance program on all three toolchains
./tools/regression.sh                 # examples, self-hosting fixed point (Gen2 == Gen3), interpreter/VM parity
python3 -m unittest bootstrap.test_frontend bootstrap.test_repl tools.test_fmt
node tools/test_web.mjs               # the conformance programs through the WebAssembly build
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

- **Strict values.** 64-bit integers that error on overflow, decimals (`३.१४`) that never mix with them silently, no implicit conversions (`"क" * ३` and `१ < "2"` are errors, `१ == सत्य` is `असत्य`), no negative indexing, no truthiness (`यदि ०` and `न ""` are errors; conditions must be सत्य/असत्य).
- **Checked before running.** Unknown names (with a guess: `unknown name 'गणन' (did you mean 'गणना'?)`), assignments to `नित्य` constants, loop exits outside loops and wrong builtin arity are reported before anything runs.
- **Errors that say where.** `error: line 9: index 5 out of range`, with the source line shown, from the interpreter and the VM alike. Catch them with `प्रयत्नः ॥ … इति । विफले द ॥ … इति ।`; raise any value with `त्रुटि(v)`. Clean up with `सर्वथा ॥ … इति ।` after a `प्रयत्नः`, or `अन्ते ॥ … इति ।` anywhere in a block.
- **Maps and modules.** `{"राम": ३}` maps keep insertion order; `"सूची" आनीयताम् ।` brings in the standard library (map, filter, fold, sort by key, padding, gcd …) or your own files, each as its own namespace: `सूची स्य योगः(अङ्काः)`.
- **Patterns.** Unpack with `मान [क, ख] युग्म भवतु ।` or `[क, ख] ← [ख, क] ।`, loop with `प्रत्येकम् कोश ए कुञ्जी, मूल्य ॥`, and branch on shape:

  ```
  आकृति अनुसारम् ॥
      १ वा २ चेत् ॥ "लघु" मुद्र्यताम् । इति ।
      {"त्रिज्या": त्र} चेत् ॥ "वृत्त {त्र}" मुद्र्यताम् । इति ।
      अन्यथा ॥ "अन्य" मुद्र्यताम् । इति ।
  इति ।
  ```

- **Text that fills itself in.** `"नमः {नाम}, आयु {आयु + १}"`.
- **Tests in the file.** `परीक्षा "नाम" ॥ (जोड़(२, ३) समम् ५) अपेक्ष्यताम् । इति ।` is skipped on a normal run; `./sans परीक्षा file.sans` runs only the tests.
- **Script-aware text.** `स्य अक्षराणि` splits text into written syllables; `#!देवाङ्काः` prints numbers as `१२३`; `#!सन्धिः` reads fused words like `रामश्च`.

See full grammar and semantics: [grammar/spec.md](grammar/spec.md).

## Example: counting words

```sans
#!देवाङ्काः
"पाठ" आनीयताम् ।

मान गणना {} भवतु ।
प्रत्येकम् शब्दाः("राम वनं गच्छति सीता वनं गच्छति") ए श ॥
    यदि गणना स्य अस्ति(श) तर्हि ॥
        गणना[श] ← गणना[श] योजितम् १ ।
    इति । अन्यथा ॥
        गणना[श] ← १ ।
    इति ।
इति ।
गणना मुद्र्यताम् ।        # {राम: १, वनं: २, गच्छति: २, सीता: १}
```

Code is Devanagari only: outside text and comments, a Latin letter or a digit
`0-9` is an error (`digit '2': write numbers with ०-९`). Operators have word
forms too (`योजितम्` for `+`, `न्यूनसमम्` for `<=`), and `#!देवाङ्काः` prints
numbers as `१०`. `tools/devanagarify.py` rewrites older code.

## License

DBaJ-GPL
