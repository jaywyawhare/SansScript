# SansScript

A Devanagari-based programming language with a self-hosted native compiler.

## Architecture

```
                     +-----------------------+
                     |  .san source file      |
                     +-----------+-----------+
                                 |
                  +--------------+--------------+
                  |                             |
          ./sansc (compile)            ./runtime/sans_runtime (interpret)
                  |                             |
    +-------------+-------------+               |
    |             |             |          runs directly
  compiler.san   sans_runtime   xxd
  (SansScript)   (C interpreter)
    |
    v
  x86-64 ELF binary
  (linked with sans_rt.bin)
```

**Three layers:**

1. **Interpreter** (`runtime/sans_runtime`) — C program that executes `.san` files directly. Built from `runtime/sans_runtime.c`.
2. **Self-hosted compiler** (`native/compiler.san`) — a SansScript program that compiles `.san` files to x86-64 machine code. Runs inside the interpreter.
3. **Native runtime** (`native/sans_rt.bin`) — minimal C runtime with direct Linux syscalls (no libc). Linked into compiled binaries.

## Quick Start

### Compile and run

```bash
./sansc your_program.san -o your_program
./your_program
```

### Interpret directly

```bash
./runtime/sans_runtime examples/fizzbuzz.san
```

## Language Reference

### Keywords

| Keyword | Meaning |
|---------|---------|
| `यदि <शर्त>:` | if |
| `अथवा_यदि <शर्त>:` | else-if |
| `अन्यथा:` | else |
| `यावत् <शर्त>:` | while |
| `कार्यम् नाम(पर१, पर२):` | function definition |
| `प्रतिददाति अभिव्यक्ति` | return |
| `विरम` | break |
| `अनुवर्तय` | continue |

### Built-in Functions

| Function | Description |
|----------|-------------|
| `मुद्रय(x)` | print value + newline |
| `निर्गम(n)` | exit with code n |
| `दीर्घता(x)` | string character count or list length |
| `योजय(list, val)` | append to list |
| `उपपाठ(s, start, end)` | substring by character index |
| `अन्वेषय(s, needle)` | find substring, returns character offset or -1 |
| `वर्णाङ्क(s)` | Unicode codepoint of first character |
| `अंकवर्ण(n)` | character from Unicode codepoint |
| `पाठ्य(n)` | integer to string |
| `पूर्णाङ्क(x)` | to integer |
| `पूर्णाङ्क_पाठ_से(s)` | parse string to integer |
| `विभज(s, delim)` | split string into list |
| `सञ्चिका_पठ(path)` | read file contents |

### Operators

- Arithmetic: `+`, `-`, `*`, `/`, `%`
- Comparison: `==`, `!=`, `<`, `>`, `<=`, `>=`
- Logical: `च` (and), `वा` (or), `न` (not)
- Assignment: `नाम = अभिव्यक्ति`

### Data Types

- Integers (Devanagari digits `०-९` or ASCII `0-9`)
- Strings (`"..."`)
- Lists (`[a, b, c]`, indexing with `list[i]`, assignment with `list[i] = val`)
- Booleans (`सत्यम्` / `असत्यम्`)

### Other Rules

- Comments start with `#`
- Blocks use indentation (spaces or tabs)
- `sansc` rejects ASCII letters in user `.san` files (compiler.san is exempt)

## Examples

```bash
./sansc examples/fizzbuzz.san -o fizzbuzz && ./fizzbuzz
./sansc examples/factorial.san -o factorial && ./factorial
./sansc examples/fibonacci.san -o fibonacci && ./fibonacci
```

## Building the Interpreter

The interpreter is built from C source:

```bash
gcc -O2 -D_GNU_SOURCE -o runtime/sans_runtime runtime/sans_runtime.c
```

## Building the Native Runtime

Only needed if you modify `native/sans_rt.c`:

```bash
cd native && make
```

## Regression Tests

```bash
bash tools/regression.sh
```

Runs 21 tests covering arithmetic, functions, strings, lists, conditionals, loops, and compilation.

## License

MIT
