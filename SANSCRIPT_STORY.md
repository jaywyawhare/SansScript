# SansScript: Building a Devanagari Programming Language from Scratch

A deep dive into designing, implementing, and self-hosting a Sanskrit-inspired programming language — and the Twitter rage-bait that started it all.

---

## 1. The Real Origin Story

It started with a tweet.

On May 4, 2025, Delhi CM Rekha Gupta stood at a podium and said Sanskrit is the "most scientific" and "computer-friendly" language. That NASA scientists have written papers about it. That it "supports coding and commands."

NDTV covered it. WION tweeted it. The clip went around YouTube Shorts.

[NDTV: Delhi CM Rekha Gupta Calls Sanskrit The "Most Scientific" Language](https://www.ndtv.com/india-news/delhi-cm-rekha-gupta-calls-sanskrit-the-most-scientific-language-nasa-has-written-papers-8335169)
[WION Tweet](https://x.com/WIONews/status/1919384085736350035)
[YouTube Short](https://www.youtube.com/shorts/qFQGIepz4WA)

(They were referencing a 1985 NASA paper by Rick Briggs — "Knowledge Representation in Sanskrit and Artificial Intelligence" — which argued that Sanskrit's grammatical structure is well-suited for knowledge representation in AI. A legitimate paper, but it doesn't mean Sanskrit is "a programming language" or that NASA uses it for coding.)

And we both know how ridiculous "Sanskrit will be the programming language for AI" sounds when you actually understand compilers. Programming languages aren't determined by ancient heritage; they're determined by lexers, parsers, symbol tables, register allocation, calling conventions, and thousands of engineering trade-offs.

So I thought: let's see what happens if I actually build one.

I threw together a quick prototype — just a Python script that replaced English keywords with Devanagari. No parser, no bytecode, no VM. Just `str.replace()` level stuff. I posted it on Twitter as a "look what I built" thread.

The response was insane.

Most people *completely fell for it*. Retweets, quote posts, people asking when the tutorial would drop, DM's offering collaboration. The rage-bait worked better than I expected.

But some people actually looked at the code and said the obvious thing: "this is just translated Python." They were right. The criticism was fair. But honestly? Watching them write multi-paragraph takedowns of what was basically a weekend prank was *kind of satisfying*.

A few people, though, suggested something interesting: if I was serious about this, I should look into Pāṇini's grammar — the Aṣṭādhyāyī. They pointed out that Pāṇini's rule system (sūtras, sandhi, kārakas, samāsa) is essentially a formal grammar system, predating Backus-Naur form by 2500 years. Maybe instead of just translating Python keywords, I could build something that actually engaged with Sanskrit linguistic tradition.

That got me thinking. And coding.

**Full disclosure**: I don't know Sanskrit well. I'm not a linguist or a Sanskrit scholar. I used AI extensively — for keyword translations, for understanding Pāṇinian grammar concepts, for generating the etymological notes in the spec, and for parts of the code. This project is not an scholarly work; it's an exploration of what happens when you take a political meme, add Panini, C, Python, and bytecode design, and shake vigorously.

The result is SansScript: a genuinely restructured language that moved beyond "Python with translated keywords" into something with SOV word order, vibhakti-based property dispatch, sandhi preprocessing, and a self-hosting bootstrap chain. It's still imperfect, still incomplete, but it's no longer just a reskin.

And that weird journey — from political tweet rage-bait to self-hosting compiler with a Panini grammar engine — is what this article is about.

---

## 2. Phase 1: The Prototype — Translated Python

The first iteration was a **line-based C interpreter** — 1878 lines of monolithic C. But the language itself was **literally translated Python**: every Python keyword replaced with a Devanagari word, zero structural changes.

### The prototype = Python mapping

| Python | Prototype `.san` | Same? |
|--------|-----------|-------|
| `def name(params):` | `कार्यम् name(params):` | ✅ same structure |
| `if cond:` | `यदि cond:` | ✅ |
| `elif cond:` | `अथवा_यदि cond:` | ✅ |
| `else:` | `अन्यथा:` | ✅ |
| `while cond:` | `यावत् cond:` | ✅ |
| `return x` | `प्रतिददाति x` | ✅ |
| `break` | `विरम` | ✅ |
| `continue` | `अनुवर्तय` | ✅ |
| `print(x)` | `मुद्रय(x)` | ✅ same C function call style |
| `exit(n)` | `निर्गम(n)` | ✅ |
| `len(x)` | `दीर्घता(x)` | ✅ |
| `list.append(x)` | `योजय(list, x)` | ✅ |
| `x = 1` | `x = 1` | ✅ same `=` operator |
| `x + y` | `x + y` | ✅ same ASCII operators |
| `:` + indentation | `:` + indentation | ✅ identical block model |

```sanskrit
कार्यम् क्रमगुणित(न्):
    यदि न् <= १:
        प्रतिददाति १
    प्रतिददाति न् * क्रमगुणित(न् - १)

मुद्रय(क्रमगुणित(१०))
```

Notice: `:` colon blocks, `=` assignment, C-style `मुद्रय(...)` calls with parentheses, infix `+`, `-`, `*`, `<=`. The only thing Devanagari was the keyword names. Everything else — syntax tree, calling convention, operator precedence, scoping rules — was pure Python.

### The interpreter

The C interpreter (`runtime/sans_runtime.c`) was a single-file beast:
- **Refcounted values**: `RcString` with inline data, dynamic `List` with `list_append`/`list_get`/`list_set`
- **Hash-map scoping**: `Scope` with 256 buckets, parent chain for lexical scope
- **Function table**: global `FuncDef` array with param names and body line ranges
- **Recursive descent parser** embedded in `eval_expr()`: operator-precedence parsing with paren/bracket depth tracking
- **Line-based execution**: `exec_block()` iterates source lines, matches keywords by UTF-8 byte sequences

### The native compiler pipeline

There was a self-hosted compiler (`native/compiler.san`) written in this same Python-translated syntax. It compiled `.san` → x86-64 machine code by emitting hex bytes via xxd:

```
.san source  →  C interpreter (runs compiler.san)  →  hex text  →  xxd  →  ELF binary
```

The compiled binaries linked against `sans_rt.bin` — a minimal C runtime with raw Linux syscalls (no libc). A linker script (`sans_rt.ld`) handled section alignment. It was hacky, fragile, and impressive — but ultimately a dead end.

### Problems with the prototype

- **Just translated keywords**: The language design was Python with a Devanagari skin. No SOV word order, no Sanskrit grammar concepts, no structural innovation.
- **Monolithic C interpreter**: 1878 lines of intertwined lexing, parsing, evaluation, and built-in functions.
- **Brittle compilation**: Native ELF pipeline relied on xxd, temp files, lock files, and linker scripts. One wrong offset and the binary segfaulted.
- **No intermediate representation**: Compiled straight to machine code with no bytecode IR to inspect or optimize.
- **No grammar specification**: No EBNF, no operator precedence table, no language reference beyond the README.
- **Only 3 examples**: Factorial, fibonacci, fizzbuzz — all pure math, no string/list demos.
- **ASCII letter ban**: The `sansc` script used `grep -n "[A-Za-z]"` to reject user files containing Latin letters (except `compiler.san` which needed them for hex strings).

**Verdict**: A translated-Python proof of concept. Impressive for what it was, but not a genuine Sanskrit programming language. Time to burn it down and rebuild from scratch with real linguistic design.

---

## 3. Phase 2: The Rewrite — Architecture Design

I deleted ~5000 lines of code across 3 commits and started over. The new architecture had to satisfy:

1. **Portable bootstrap** — Python toolchain that can run anywhere
2. **Bytecode IR** — platform-independent intermediate representation
3. **Efficient runtime** — C VM for the bytecode
4. **Self-hosting** — the compiler must compile itself
5. **Sanskrit-first syntax** — not just translated keywords, but genuine SOV grammar
6. **Panini integration** — Pāṇinian grammar engine for linguistic computation
7. **Full specification** — EBNF grammar with etymological annotations

The resulting architecture:

```
.sans source
    │
    ├──→ [Python bootstrap]  →  .sanb bytecode  →  [C VM]  →  output
    │
    └──→ [Self-hosted compiler.sans]  →  .sanb bytecode  →  [C VM]  →  output
```

The key insight: **two compilation paths, one bytecode format**. The Python bootstrap gets you started; the self-hosted compiler takes over once bootstrapped.

---

## 4. The Bytecode Format (.sanb)

Before writing any compiler, I designed the bytecode. It had to be:
- Simple enough to emit from a self-hosted compiler
- Efficient enough for a C VM to execute fast
- Extensible for future opcodes

```
.sanb binary layout:
┌──────────────────────────────┐
│ Magic: "सं" (6 bytes, UTF-8)  │
│ Version (u16) = 3             │
│ Strings table                 │
│ Functions table               │
│ Globals table                 │
│ Code blob                     │
│ Entry point index             │
│ Line table                    │
└──────────────────────────────┘
```

The line table maps code offsets to source lines (and, for imported code, to
the file's name in the strings table), so the VM can say where a runtime error
happened.

67 opcodes in 11 categories:

| Category | Opcodes |
|----------|---------|
| Stack | PUSH_INT, PUSH_STR, PUSH_SMALL, PUSH_TRUE/FALSE/NONE, POP, DUP |
| Arithmetic | ADD, SUB, MUL, DIV, MOD, NEG |
| Comparison | EQ, NEQ, LT, GT, LTE, GTE, NOT |
| Variables | LOAD_LOCAL, STORE_LOCAL, LOAD_GLOBAL, STORE_GLOBAL |
| Control | JMP, JMP_IF_FALSE, JMP_IF_TRUE, LOOP, CALL, RETURN, HALT |
| Closures | MAKE_FUNC, LOAD_CAPTURE, LOAD_SELF |
| Lists, maps and iteration | LIST_NEW, MAP_NEW, INDEX_GET, INDEX_SET, APPEND, REMOVE, PROP_GET, ITER_LEN, ITER_GET |
| Errors | TRY_BEGIN, TRY_END |
| Text | TO_STR, TO_INT, SPLIT, CHARCODE, FROMCHARCODE, STR_CHAR, STR_BYTE, STR_BYTE_LEN, BYTES_TO_STR |
| System | PRINT, EXIT, FILE_READ, FILE_WRITE, ARGV, ERROR, TYPE_OF |
| Panini | VIBHAKTI, SANDHI, VERB_FORM, SAMASA, DEVA_DIGITS |

Instructions are variable-length: 1-byte opcode followed by 0–8 bytes of immediates (8-bit, 16-bit, 32-bit, or 64-bit).

---

## 5. The Python Bootstrap Toolchain

Written in Python for maximum portability. Six modules that form a complete compiler + interpreter:

### 5a. Lexer (`lexer.py`, 384 lines)

The tokenizer handles full UTF-8 Devanagari (U+0900–U+097F). It recognizes:

- **36 keyword types**: `मान` (let), `यदि` (if), `तर्हि` (then), `यावत्` (while), `क्रिया` (function), `प्रतिददातु` (return), `इति` (end block), etc.
- **13 Sanskrit operator words**: `योजितम्` (+), `ऊनितम्` (-), `गुणितम्` (*), `भक्तम्` (/), `शेषम्` (%), `समम्` (==), `विषमम्` (!=), `न्यूनम्` (<), `अधिकम्` (>), `न्यूनसमम्` (<=), `अधिकसमम्` (>=), `च` (and), `वा` (or), `न` (not)
- **Boolean literals**: `सत्य` (true), `असत्य` (false)
- **Verb form aliases**: Present indicative forms map to imperative keywords. e.g., `मुद्र्यते` → `मुद्र्यताम्` (print), `प्रतिददाति` → `प्रतिददातु` (return). This lets users write naturally without memorizing imperative forms.
- **Pragmas**: `#!सन्धिः` activates Panini sandhi preprocessing
- **Multi-line comments**: `{- ... -}` with nesting support
- **Devanagari digit literals**: `०` through `९` map to 0–9
- **Both ASCII and Sanskrit operators** are valid: `+` and `योजितम्` mean the same thing

### 5b. Parser (`parser.py`, 456 lines)

Recursive descent parser with Pratt-style expression parsing for operator precedence:

| Level | Operators | Assoc |
|-------|-----------|-------|
| 1 | `()` `[]` `स्य` (call/index/property) | left |
| 2 | unary `-` | right |
| 3 | `*` `/` `%` `गुणितम्` `भक्तम्` `शेषम्` | left |
| 4 | `+` `-` `योजितम्` `ऊनितम्` | left |
| 5 | `==` `!=` `<` `>` `<=` `>=` and Sanskrit equivalents | left |
| 6 | `न` (not) | right |
| 7 | `च` (and) | left |
| 8 | `वा` (or) | left |

Supports `@karaka` annotations on function parameters for Panini integration.

### 5c. AST Nodes (`ast_nodes.py`, 172 lines)

18 node types covering the entire language:
`Program`, `VarDecl`, `Assign`, `If`, `While`, `ForEach`, `FuncDef`, `Param`, `Break`, `Continue`, `Call`, `BinOp`, `UnaryOp`, `IndexGet`, `IndexSet`, `PropGet`, `ListLit`, `Literal`

### 5d. Compiler (`compiler.py`, 460 lines)

AST → `.sanb` bytecode. Key features:
- **Scope management**: stack of `Local` objects tracking name → slot mappings
- **Function contexts**: saves/restores local state when entering/leaving functions
- **Loop patches**: back-patches jump offsets for break/continue
- **Panini validation**: validates kāraka-vibhakti consistency during compilation
- **Max local tracking**: ensures enough stack space is allocated

### 5e. Interpreter (`interpreter.py`, 303 lines)

Tree-walking interpreter for quick execution without compilation. Features:
- **Lexical scoping**: `Environment` class with parent chain
- **Signal-based control flow**: `ReturnSignal`, `BreakSignal`, `ContinueSignal`, `ExitSignal` exceptions
- **Static checks first**: `resolver.py` rejects unknown names, misplaced loop exits, bad kāraka calls and wrong builtin arity before anything runs
- **Full built-in function support**

### 5f. Built-in Functions (`sans_builtins.py`, 343 lines)

19 built-in operations:
- `मुद्र्यताम्` / `मुद्र्यते` (print)
- `निर्गम्यताम्` / `निर्गम्यते` (exit)
- `दीर्घता` (length: string chars or list elements)
- `उपपाठः` (substring by UTF-8 character index)
- `अन्वेषय` (find substring, returns char offset)
- `वर्णाङ्क` / `अंकवर्ण` (charcode / from charcode)
- `पाठरूपम्` / `पाठ_अभि` (int to string)
- `अभि_पाठ` (string to int)
- `योजयतु` / `योजयति` (list append)
- `विभज्यताम्` / `विभज्यते` (string split)
- `सञ्चिका_पठ` / `सञ्चिका_लिख` (file read/write)
- `प्रकार` (type_of)
- `बाइट_दीर्घता` / `बाइट_मान` / `बाइट_पाठ` (byte-level operations)
- `वर्ण` (character at index)
- `स्य` property dispatch (`.length`, `.substring()`, `.find()`, `.toStr()`)

---

## 6. The C Virtual Machine

The VM is a stack-based bytecode interpreter written in C (~1750 lines across 10 files).

### 6a. Value System (`value.c` / `value.h`, 218 lines)

Reference-counted value types:

```c
typedef enum { VAL_INT, VAL_STR, VAL_LIST, VAL_BOOL, VAL_NONE } ValType;

struct Value {
    ValType type;
    union {
        int64_t num;        // VAL_INT
        RcString *str;      // VAL_STR (refcounted)
        List *list;         // VAL_LIST (refcounted)
    };
};
```

- `RcString`: refcounted with inline char array, capacity tracking, copy-on-write semantics
- `List`: refcounted dynamic array of Values with amortized growth
- `val_incref` / `val_decref` for memory management
- `val_print` handles all types including nested lists (recursive print)

### 6b. Execution Engine (`vm.c`, 873 lines)

The execution loop is a classic `fetch → decode → execute`:

```
while (running) {
    uint8_t op = READ_BYTE();
    switch (op) {
        case OP_PUSH_INT:  { int64_t v = READ_I64(); PUSH(val_int(v)); break; }
        case OP_ADD:       { ... POP two, check types, add, PUSH result ... }
        case OP_CALL:      { ... save frame, push new frame, jump ... }
        ...
    }
}
```

Key features:
- **Call frames**: stack of `CallFrame` structs with their own `ip`, `locals`, and `base pointer`
- **Checked arithmetic**: every integer operation detects 64-bit overflow, and every operation checks its operand types
- **Verified bytecode**: the loader rejects a `.sanb` with bad indices, jump targets or truncated instructions before running it
- **UTF-8 awareness**: string operations work on Unicode characters, not bytes
- **Overflow protection**: stack bounds checking on every push
- **Panini opcodes**: `OP_VIBHAKTI` (0x88), `OP_SANDHI` (0x89), `OP_VERB_FORM` (0x8A), `OP_SAMASA` (0x8B) — grammar tables in `panini.c`, mirrored exactly by the Python toolchain

### 6c. Loader (`loader.c`, 210 lines)

Reads `.sanb` files from disk:
- Validates magic bytes and version
- Loads string table into `char**` array
- Loads function table with metadata (name, arity, locals, code offset/length)
- Loads global variable table
- Maps the code blob into memory

### 6d. Opcodes (`opcodes.h`, 81 lines)

All 63 opcodes as a clean enum with hex values. Includes Panini-specific opcodes for vibhakti extraction, sandhi processing, verb form recognition, and samāsa analysis.

---

## 7. The Self-Hosting Compiler

This is the crown jewel: **a complete compiler written in SansScript itself**.

Location: `compiler/compiler.sans` (2198 lines)

### What it implements:

**Lexer** (~400 lines of SansScript):
- Character-by-character scanning of UTF-8 source
- Keyword recognition (all 36+ keywords)
- Number parsing (both ASCII and Devanagari digits)
- String literal parsing with escape sequences
- Comment skipping (both `#` and `{- -}`)
- Operator word recognition (`योजितम्`, `गुणितम्`, etc.)

**Parser** (~700 lines of SansScript):
- Recursive descent parsing matching the EBNF grammar
- Operator precedence handling (8 levels)
- Expression parsing: primary → postfix → unary → multiply → add → comparison → not → and → or
- Statement parsing: declarations, if/else, while, for-each, function definitions, break/continue, return, print, etc.
- Block structure: `॥` to open, `इति ।` to close

**Code Generator** (~500 lines of SansScript):
- Emits variable-length bytecode instructions
- Scope-aware local variable allocation
- Back-patching for jumps (control flow)
- String table and function table management
- Writes binary `.sanb` format

### The Bootstrap Proof:

The regression test verifies **fixed-point compilation**:

```bash
# Step 1: Bootstrap compiler compiles compiler.sans → Gen1
python3 bootstrap/sansc.py compiler/compiler.sans -o /tmp/gen1.sanb

# Step 2: Gen1 (running on VM) compiles compiler.sans → Gen2
vm/sansvm /tmp/gen1.sanb compiler/compiler.sans /tmp/gen2.sanb

# Step 3: Gen2 compiles compiler.sans → Gen3
vm/sansvm /tmp/gen2.sanb compiler/compiler.sans /tmp/gen3.sanb

# Verify: Gen2 == Gen3 (bytecode-identical)
cmp /tmp/gen2.sanb /tmp/gen3.sanb   # must succeed!
```

This proves the compiler can reproduce itself — a genuine self-hosting language.

---

## 8. The Panini Grammar Engine

While building the language, I also implemented a **Panini-style declarative rule engine** (`panini/`) that models Sanskrit grammar computationally.

### Components:

| Module | What it does |
|--------|-------------|
| `rule_engine.py` | Core rule engine with condition-action rules (like Pāṇini's sūtras) |
| `sandhi.py` | External sandhi rules (euphonic combination between words) |
| `internal_sandhi.py` | Internal sandhi rules (within a word) |
| `reverse_sandhi.py` | Splits sandhi-fused tokens back into components |
| `morphology.py` | Morphological analysis engine |
| `paradigms.py` | Verb and noun inflection paradigms (10 lakāras, 3 puruṣas, 3 vacanas) |
| `karaka.py` | Kāraka theory: karta (agent), karma (object), karaṇa (instrument), etc. |
| `samasa.py` | Compound word analysis: tatpuruṣa, dvandva, bahuvrīhi, etc. |
| `krt_taddhita.py` | Derivational morphology (kṛt and taddhita affixes) |
| `lexicon.py` | Lexicon with dhātu (root) entries |
| `valency.py` | Valency frames: which kārakas a verb requires |
| `phonology.py` | Phonological rule application |
| `scoping.py` | Scope resolution for ambiguous constructions |
| `sutras.py` | Pāṇinian sūtra definitions |
| `policies.py` / `ranking.py` | Rule ordering and candidate ranking |

### Integration with the Language:

The `panini_bridge.py` connects all this to the SansScript toolchain:

1. **Sandhi pragma**: `#!सन्धिः` at the top of a `.sans` file activates reverse sandhi preprocessing — fused Devanagari tokens get split before tokenization. `रामोऽत्र` → `रामः अत्र`, `तच्च` → `तत् च`

2. **Kāraka validation**: Function params can annotate their kāraka role:
   ```sanskrit
   क्रिया ददातु (कर्ता @कर्तृ, कर्म @कर्म, सम्प्रदान @सम्प्रदान) ॥
   ```
   The compiler validates that vibhakti (case suffix) matches kāraka role.

3. **Compound analysis**: `समास("रामरक्षा")` splits a compound into its parts and names its kind:
   `[राम, रक्षा, तत्पुरुष]`.

4. **Verb form recognition**: The interpreter recognizes conjugated verb forms through the Panini paradigm engine, returning lemma, lakāra, puruṣa, and vacana.

5. **22 test phases**: The engine is validated through 22 progressive test phases, from basic rule engine to scholarly audit.

---

## 9. The Grammar Specification

The full grammar is documented in `grammar/spec.md` (613 lines) with:

- **EBNF grammar** covering the complete language
- **Operator precedence table** with 8 levels
- **Lexical grammar** with all token types
- **Keyword reference** with Sanskrit etymology for every keyword:
  - `मान` ← √मन् (to think) — "let it be considered"
  - `भवतु` ← √भू (to be), imperative — "let it be"
  - `मुद्र्यताम्` ← √मुद्र् (to print), passive imperative — "let it be printed"
  - `योजयतु` ← √युज् (to join), causative imperative — "let it join" (append)
  - `विरम्यताम्` ← √रम् (to stop), passive imperative — "let it be stopped" (break)
  - `स्य` — genitive case marker (6th vibhakti) for property access
- **Full example programs** demonstrating every construct

### Design principles documented:
- **SOV word order**: verb comes last (Sanskrit natural order)
- **Danda terminators**: `।` ends statements, `॥` opens blocks
- **Block closers**: `इति ।` closes every block (authentic Sanskrit quotative)
- **Vibhakti markers**: `स्य` for genitive property access
- **Dhātu-based keywords**: all from Sanskrit verbal roots

---

## 10. The Complete Syntax in Examples

### Fibonacci (recursive):
```sanskrit
क्रिया फिबोनाची (न्) ॥
    यदि न् <= १ तर्हि ॥
        न् प्रतिददातु ।
    इति ।
    फिबोनाची(न् - १) + फिबोनाची(न् - २) प्रतिददातु ।
इति ।

मान अ ० भवतु ।
यावत् अ < २० ॥
    फिबोनाची(अ) मुद्र्यताम् ।
    अ ← अ + १ ।
इति ।
```

### FizzBuzz:
```sanskrit
मान अ १ भवतु ।
यावत् अ <= १०० ॥
    यदि (अ % १५) == ० तर्हि ॥
        "FizzBuzz" इति मुद्र्यताम् ।
    इति ।
    अथवा यदि (अ % ३) == ० तर्हि ॥
        "Fizz" इति मुद्र्यताम् ।
    इति ।
    अथवा यदि (अ % ५) == ० तर्हि ॥
        "Buzz" इति मुद्र्यताम् ।
    इति ।
    अन्यथा ॥
        अ मुद्र्यताम् ।
    इति ।
    अ ← अ + १ ।
इति ।
```

### String operations with property dispatch:
```sanskrit
मान नाम "संस्कृतम्" भवतु ।
नाम स्य दीर्घता मुद्र्यताम् ।       # length: 9
नाम स्य उपपाठः(०, ४) मुद्र्यताम् ।  # substring: "संस्"
नाम स्य अन्वेषय("कृत") मुद्र्यताम् । # find: 4
```

### List operations:
```sanskrit
मान सूची [१०, २०, ३०] भवतु ।
सूची[१] ← ९९ ।                    # index assignment
सूची ४० योजयतु ।                  # append
प्रत्येकम् सूची ए तत्त्व ॥         # for-each
    तत्त्व मुद्र्यताम् ।
इति ।
```

---

## 11. The Complete Architecture Diagram

```
                     ┌──────────────────────────────────────┐
                     │             SansScript               │
                     └──────────────────────────────────────┘
                                     │
            ┌────────────────────────┼────────────────────────┐
            │                        │                        │
            ▼                        ▼                        ▼
   ┌─────────────────┐    ┌──────────────────┐    ┌──────────────────┐
   │  Python          │    │  Self-Hosted     │    │  Panini          │
   │  Bootstrap       │    │  Compiler        │    │  Grammar Engine  │
   │  (bootstrap/)    │    │  (compiler.sans) │    │  (panini/)       │
   │                  │    │                  │    │                  │
   │  lexer.py        │    │  2198 lines of   │    │  rule_engine.py  │
   │  parser.py       │    │  SansScript      │    │  sandhi.py       │
   │  compiler.py     │    │  that compiles   │    │  karaka.py       │
   │  interpreter.py  │    │  .sans → .sanb   │    │  samasa.py       │
   │  sans_builtins.py│    │                  │    │  paradigms.py    │
   └────────┬────────┘    └────────┬─────────┘    └────────┬─────────┘
            │                      │                       │
            │              ┌───────┴───────┐               │
            │              │               │               │
            ▼              ▼               ▼               ▼
   ┌─────────────────────────────────────────────────────────────┐
   │                    .sanb Bytecode Format                     │
   │                                                              │
   │  Strings │ Functions │ Globals │ Entry Point │ Code Blob     │
   └─────────────────────────────────────────────────────────────┘
                                     │
                                     ▼
   ┌─────────────────────────────────────────────────────────────┐
   │                 C Virtual Machine (vm/)                      │
   │                                                              │
   │  vm.c    → Execution loop, call frames, opcode dispatch      │
   │  value.c → Refcounted Value system (int/str/list/bool/none) │
   │  loader.c→ .sanb file parser                                │
   │  opcodes.h→ 45 opcode definitions                           │
   │  main.c  → CLI entry point                                  │
   └─────────────────────────────────────────────────────────────┘
                                     │
                                     ▼
                              Program Output
```

---

## 12. Prototype vs SansScript: The Real Difference

| Aspect | Prototype (Translated Python) | SansScript (Genuine Sanskrit PL) |
|--------|------------------------|--------------------------|
| **Block structure** | `:` + indentation (Python copy) | `॥` ... `इति ।` (authentic Sanskrit) |
| **Variable declaration** | `x = 1` (Python copy) | `मान x 1 भवतु` (SOV, verb-final) |
| **Assignment** | `=` | `←` (arrow, distinct from comparison) |
| **Print** | `मुद्रय(x)` — C function call style | `x मुद्र्यताम्` — SOV, postfix verb |
| **Operators** | ASCII only (`+`, `-`, `*`) | Sanskrit words (`योजितम्`, `ऊनितम्`, `गुणितम्`) + ASCII |
| **Property access** | Function calls `दीर्घता(x)` | Vibhakti dispatch `x स्य दीर्घता` |
| **Function def** | `कार्यम् name(params):` | `क्रिया name (params) ॥` |
| **Block closer** | Indentation | Explicit `इति ।` (quotative particle) |
| **Grammar spec** | None | ~700-line EBNF and semantics, with etymology |
| **Panini engine** | None | Full kāraka/sandhi/samāsa/valency |
| **Self-hosting** | Native ELF (brittle) | Bytecode `.sanb` (fixed-point verified) |
| **Examples** | 3 math-only | 15 covering strings, lists, maps, errors, grammar |
| **Builtins** | 12 C functions | 17 + property dispatch + Panini bridge + a standard library in SansScript |

## 13. Key Metrics

| Metric | Value |
|--------|-------|
| Total commits | 52 |
| Time span | Feb 26 → Mar 3, 2026 (5 days active, ~13 hours total) |
| Lines of Python (bootstrap) | ~3,700 |
| Lines of C (VM) | ~2,300 |
| Lines of SansScript | ~2,550 (self-hosted compiler) |
| Lines of SansScript examples | ~270 |
| Conformance programs | 86, each checked on all three toolchains and in the browser build |
| Lines of grammar spec | ~700 |
| Lines of Panini engine | ~4,000 |
| Opcodes | 67 |
| Keyword types | 36 |
| Built-in functions | 17 + 22 properties |
| Test phases (Panini) | 22 |
| Total code removed in rewrite | ~5,034 lines |
| Self-hosting fixed point | ✅ Verified (Gen2 == Gen3) |

---

## 14. Lessons Learned

1. **Bytecode IR is worth the complexity**. The `.sanb` format decouples frontend from backend, enables multiple compilation paths (Python + self-hosted), and makes the VM simpler than a native code generator.

2. **Self-hosting isn't just a party trick**. The fixed-point bootstrap test catches real bugs — if Gen2 ≠ Gen3, something is non-deterministic or stateful in the compiler, which is a real correctness issue.

3. **Devanagari keywords + ASCII operators is the right balance**. Users can write `+` for speed or `योजितम्` for authenticity. Both work. This lowers the barrier without sacrificing the Sanskrit aesthetic.

4. **Verb form aliases matter more than expected**. Allowing present indicative forms (`मुद्र्यते`) alongside imperatives (`मुद्र्यताम्`) makes the language feel natural to people familiar with Sanskrit, who don't always remember the exact imperative form.

5. **The Panini integration opens unexpected doors**. The `panini_bridge.py` enables features most languages don't have: kāraka-checked parameters, arguments passed by role, sandhi preprocessing, akshara-aware text. It makes the language genuinely different, not just a reskinned JavaScript.

6. **The prototype was translated Python, and that was the problem**. The original language just swapped English keywords for Devanagari ones — the syntax tree, calling conventions, block structure, and semantics were 1:1 copies of Python. A genuine Indian-language programming language needs to think in SOV word order, use Sanskrit grammatical concepts (kārakas, vibhaktis, sandhi), and feel natural to someone who thinks in Sanskrit or Hindi. SansScript achieves this; the prototype did not.

7. **Burning the prototype was the right call**. The C interpreter was too coupled to its ELF-native pipeline and its Python-translated syntax. Starting fresh with a bytecode design and a genuine Sanskrit syntax gave cleaner separation of concerns and enabled the Python bootstrap + C VM dual implementation.

8. **Critics who called out "translated Python" were right — and that feedback made SansScript better**. The Twitter comments pointing out that the prototype was just a reskin could have been ignored. Instead, they pushed the project from "rage-bait prank" to something with actual linguistic depth. Sometimes the best contributions are the critical ones.

9. **Using AI for a domain you don't master requires honesty**. I don't know Sanskrit. I used AI for translations, grammar concepts, and etymological research. That means the project has blind spots that a genuine scholar would catch. But it also means the barrier to explore cross-disciplinary ideas (programming languages + historical linguistics) is lower than ever. The key is being upfront about it, not pretending the AI work is your own scholarship.

---

## 15. Making It Usable

A language you cannot recover from errors in, or split across files, is a toy.
The next round of work went into what a program needs once it is longer than
a screen:

- **No truthiness.** `यदि 0` is an error; conditions take सत्य or असत्य.
- **Maps** (`कोशः`): `{"राम": 3}`, `m[k] ← v`, `m k अपनयतु ।`, keys in insertion order.
- **Errors you can catch**: `प्रयत्नः ॥ … इति । विफले द ॥ … इति ।`, and
  `त्रुटि(v)` can raise any value, not only text.
- **Errors that point at the problem**: `error: line 9: index 5 out of range`,
  in English, with the source line shown, even from the VM (through the line
  table in `.sanb`).
- **Modules and a standard library**: `"सूची" आनीयताम् ।` for map, filter,
  fold, sort-by-key and more; `पाठ.sans` and `गणित.sans` for text and numbers.
- **Tools**: a REPL (`./sans`), a formatter (`tools/fmt.py`), a VS Code grammar
  (`editors/vscode/`), and a browser playground (`web/`) running the VM and the
  self-hosted compiler in WebAssembly.

### Borrowed, then made Sanskrit

Then came a look at what Rust, Ruby, Python, C, C++ and Go do well, keeping
only what fits a language that reads as sentences. Each one is written the
SansScript way:

| Idea | SansScript |
|---|---|
| String interpolation | `"नमः {नाम}"` |
| Constants | `नित्य सीमा १० भवतु ।` |
| Pattern matching | `म अनुसारम् ॥ [क, ख] चेत् ॥ … इति । इति ।` ("according to म … if it is") |
| Unpacking | `मान [क, ख] युग्म भवतु ।`, `[क, ख] ← [ख, क] ।`, `प्रत्येकम् को ए कु, मू ॥` |
| Repeat n times | `३ वारम् ॥ … इति ।` ("three turns") |
| finally / defer | `सर्वथा ॥ … इति ।` ("in every case"), `अन्ते ॥ … इति ।` ("at the end") |
| Tests next to the code | `परीक्षा "नाम" ॥ (क समम् ख) अपेक्ष्यताम् । इति ।` and `./sans परीक्षा file.sans` |
| Get with a default | `को स्य प्राप्य("क", ०)` |
| Modules as namespaces | `सूची स्य योगः(…)` |
| Did-you-mean errors | `unknown name 'गणन' (did you mean 'गणना'?)` |
| Decimals | `३.१४`, never mixed with integers silently |

Most of these are rewrites in the parser into constructs that already
existed, so the interpreter, the bootstrap compiler and the self-hosted
compiler all gained them with little new machinery; only decimals, `वारम्`
and `सर्वथा` needed new VM instructions.

## 16. What's Next?

- **JIT compilation**: The bytecode is simple enough for a lightweight JIT
- **Package manager**: `संग्रह` (collection) — install community libraries
- **Full Panini-in-the-compiler**: Use the Panini engine during parsing, not just as an optional bridge
- **Type system**: Optional type annotations using vibhakti case markers
- **Language server**: LSP with Panini-powered autocomplete and diagnostics

---

*SansScript is open source under the DBaJ-GPL (Don't Be a Jerk General Public License).*

*Repository: github.com/jaywyawhare/SansScript*
*Inspired by: [NDTV: Delhi CM calls Sanskrit "most scientific" language](https://www.ndtv.com/india-news/delhi-cm-rekha-gupta-calls-sanskrit-the-most-scientific-language-nasa-has-written-papers-8335169) | [WION Tweet](https://x.com/WIONews/status/1919384085736350035) | [YouTube Short](https://www.youtube.com/shorts/qFQGIepz4WA)*
