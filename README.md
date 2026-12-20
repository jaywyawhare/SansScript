<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/brand/sansscript-banner-dark.png">
    <img alt="SansScript, a programming language written in Devanagari, with Sanskrit grammar" src="assets/brand/sansscript-banner-light.png" width="100%">
  </picture>
</p>

<p align="center">
  <a href="https://github.com/jaywyawhare/SansScript/actions/workflows/ci.yml"><img src="https://github.com/jaywyawhare/SansScript/actions/workflows/ci.yml/badge.svg?branch=master" alt="CI" /></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/VM-C11-555555?logo=c&logoColor=white" alt="C11 VM" />
  <img src="https://img.shields.io/badge/self--hosted-Gen2%20%3D%3D%20Gen3-3DA639" alt="Self-hosted" />
  <img src="https://img.shields.io/badge/license-DBaJ--GPL-orange" alt="License DBaJ-GPL" />
</p>

```text
क्रिया वर्णय (आकृति) ॥
    आकृति अनुसारम् ॥
        {"प्रकार": "वृत्त", "त्रिज्या": त्र} चेत् ॥ "वृत्त, त्रिज्या {त्र}" प्रतिददातु । इति ।
        [ल, चौ] चेत् ॥ "आयत {ल} x {चौ}" प्रतिददातु । इति ।
        अन्यथा ॥ "अज्ञात" प्रतिददातु । इति ।
    इति ।
इति ।

प्रत्येकम् [{"प्रकार": "वृत्त", "त्रिज्या": ३}, [२, ५], "?"] ए स्था, आ ॥
    "{स्था}: {वर्णय(आ)}" मुद्र्यताम् ।
इति ।
```

```text
0: वृत्त, त्रिज्या 3
1: आयत 2 x 5
2: अज्ञात
```

## Run it

You need Python 3.10 or newer and a C compiler.

```bash
git clone https://github.com/jaywyawhare/SansScript && cd SansScript
make -C vm                          # build the VM
./sans examples/shop.sans           # run a program
./sans                              # or start the REPL
./sans परीक्षा examples/shop.sans    # run the program's tests
```

Or try it in the browser at **[jaywyawhare.github.io/SansScript](https://jaywyawhare.github.io/SansScript/)**, the VM and the self-hosted compiler in WebAssembly. To run the playground locally: `./web/build.sh && python3 -m http.server -d web` (needs emscripten).

| You can write | With |
|---------------|------|
| Declarations and constants | `मान क ५ भवतु ।`, `नित्य सीमा १० भवतु ।` |
| Text that fills itself in | `"नमः {नाम}, आयु {आयु + १}"` |
| Unpacking | `मान [भाग, शेष] युग्म भवतु ।`, `[क, ख] ← [ख, क] ।` |
| Matching on values and shapes | `म अनुसारम् ॥ १ वा २ चेत् ॥ … इति । इति ।` |
| Loops | `यावत्`, `प्रत्येकम् को ए कुञ्जी, मूल्य ॥`, `३ वारम् ॥` |
| Errors you can catch and clean up after | `प्रयत्नः`, `विफले`, `सर्वथा`, `अन्ते`, `त्रुटि(v)` |
| Arguments by role, not position | `दा("फलम्"@कर्म, "रामः"@कर्तृ)` |
| Modules as namespaces | `"सूची" आनीयताम् ।` then `सूची स्य योगः(…)` |
| Tests next to the code | `परीक्षा "नाम" ॥ (…) अपेक्ष्यताम् । इति ।` |
| Integers, decimals, text, lists, maps | `४२`, `३.१४`, `"पाठ"`, `[१, २]`, `{"क": १}` |

## Sentences, not translated keywords

A statement ends with its verb, the way a Sanskrit sentence does: `x मुद्र्यताम् ।`
is "let x be printed". Blocks open with `॥` and close with `इति ।`.

Parameters can declare a kāraka (the role a noun plays), and a call can pass
arguments by role in any order:

```text
क्रिया दा (दाता@कर्तृ, फलम्@कर्म, मित्राय@सम्प्रदान) ॥
    "{दाता} {मित्र} {फल} ददाति" मुद्र्यताम् ।
इति ।
दा("सीतायै"@सम्प्रदान, "फलम्"@कर्म, "रामः"@कर्तृ) ।    # रामः सीतायै फलम् ददाति
```

Code is Devanagari only. Outside text and comments, a Latin letter or a digit
`0-9` is an error, and every operator has a word form (`योजितम्` for `+`,
`न्यूनसमम्` for `<=`). `#!देवाङ्काः` prints numbers as `१२३`; `#!सन्धिः` splits
fused words such as `रामश्च`; `स्य अक्षराणि` splits text into written syllables.

## Strict, and checked before it runs

There is no truthiness: `यदि ०` is an error, and conditions take `सत्य` or `असत्य`.
Integers are 64-bit and fail on overflow, decimals never mix with them silently,
and nothing converts behind your back (`"क" * ३` is an error).

Unknown names, assignments to constants, loop exits outside loops, and wrong
builtin arity are reported before anything runs, in English, with the line:

```text
error: line 2: unknown name 'गणन' (did you mean 'गणना'?)
     2 | गणन मुद्र्यताम् ।
```

Runtime errors can be caught, and cleanup runs however a block ends:

```text
क्रिया भाग (अ, ब) ॥
    अन्ते ॥ "भाग समाप्त" मुद्र्यताम् । इति ।
    अ / ब प्रतिददातु ।
इति ।
प्रयत्नः ॥
    भाग(७, ०) मुद्र्यताम् ।
इति । विफले द ॥
    "दोषः: {द}" मुद्र्यताम् ।       # भाग समाप्त, then दोषः: division by zero
इति ।
```

## Modules and the standard library

An imported file is a namespace named after the file. A bare name that is not
next to the importing file comes from `lib/`:

```text
"सूची" आनीयताम् ।
"गणित" आनीयताम् ।
मान अङ्काः सूची स्य परिधिः(१, ११) भवतु ।
सूची स्य योगः(अङ्काः) मुद्र्यताम् ।                     # 55
सूची स्य छानय(अङ्काः, गणित स्य अभाज्यः) मुद्र्यताम् ।   # [2, 3, 5, 7]
```

| File | Gives |
|------|-------|
| `सूची.sans` | map, filter, fold, sum, product, max, min, range, all, any, unique, zip, sort by key |
| `पाठ.sans` | repeat, pad left and right, lines, words |
| `गणित.sans` | abs, max, min, power, gcd, integer square root, is prime |

## Tests in the file

A `परीक्षा` block is skipped on a normal run. `./sans परीक्षा FILE` runs only the tests:

```text
क्रिया वर्गः (स) ॥ स * स प्रतिददातु । इति ।

परीक्षा "वर्गः" ॥
    (वर्गः(७) समम् ४९) अपेक्ष्यताम् ।
    (वर्गः(-३) समम् ९) अपेक्ष्यताम् ।
इति ।
```

```text
✓ वर्गः
1 passed, 0 failed
```

## Three toolchains, one language

| Toolchain | Run with |
|-----------|----------|
| Interpreter in Python (`bootstrap/`) | `./sans FILE` |
| Bootstrap compiler to `.sanb` bytecode, run on the C VM (`vm/`) | `./sansc FILE -o out.sanb && vm/sansvm out.sanb` |
| Self-hosted compiler, written in SansScript (`compiler/compiler.sans`) | `./sansc FILE -o out.sanb --selfhost` |

All three must print the same output and the same first error line for every
program in `tests/conformance/`. The self-hosted compiler compiles itself, and
the second and third generations are byte for byte identical.

Tools: a REPL (`./sans`), a formatter (`python3 tools/fmt.py`), a `.sanb`
disassembler (`tools/disasm.py`), VS Code highlighting (`editors/vscode/`), and
a browser playground (`web/`) that runs the VM and the self-hosted compiler in
WebAssembly.

## Documentation

[Language reference](grammar/spec.md), [the story behind it](SANSCRIPT_STORY.md),
[examples](examples/), and [the standard library](lib/).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for the flow and [AGENTS.md](AGENTS.md)
for the commands, the architecture, and the conventions every change follows.

## License

DBaJ-GPL. See [LICENSE](LICENSE).
