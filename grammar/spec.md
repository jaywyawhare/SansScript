# SansScript v2 — Full Panini Grammar Specification

## Design Philosophy

SansScript v2 is designed with authentic Panini-inspired grammar:

- **SOV Word Order** (Subject–Object–Verb): The verb comes last, as in Sanskrit
- **Danda Terminators**: `।` (danda) terminates statements; `॥` (double danda) opens blocks
- **Block Closers**: `इति ।` closes every block (if, while, for, function)
- **Vibhakti Case Markers**: `स्य` (genitive) for property access
- **Dhatu-based Keywords**: All keywords derived from Sanskrit verbal roots
- **Devanagari-native**: Identifiers use Devanagari script; ASCII digits also allowed

---

## EBNF Grammar

### Program Structure

```ebnf
program     = { pragma | statement } EOF ;
pragma      = "#!" IDENT ;
statement   = decl_stmt
            | if_stmt
            | while_stmt
            | foreach_stmt
            | func_def
            | break_stmt
            | continue_stmt
            | expr_stmt ;
```

### Declarations

```ebnf
decl_stmt   = "मान" IDENT expr "भवतु" "।" ;
```

**Example:**
```
मान संख्या ५ भवतु ।
मान नाम "कृष्ण" भवतु ।
मान सूची [१, २, ३] भवतु ।
```

### Assignment

```ebnf
assign_stmt = ( IDENT | index_expr ) "←" expr "।" ;
```

**Example:**
```
संख्या ← ७ ।
सूची[०] ← ९९ ।
```

### Conditionals

```ebnf
if_stmt     = "यदि" expr "तर्हि" "॥" block "इति" "।"
              { "अथवा" "यदि" expr "तर्हि" "॥" block "इति" "।" }
              [ "अन्यथा" "॥" block "इति" "।" ] ;
block       = { statement } ;
```

**Example:**
```
यदि अ > १० तर्हि ॥
    "बड़ा" इति मुद्र्यताम् ।
इति ।
अथवा यदि अ > ५ तर्हि ॥
    "मध्यम" इति मुद्र्यताम् ।
इति ।
अन्यथा ॥
    "छोटा" इति मुद्र्यताम् ।
इति ।
```

### Loops

```ebnf
while_stmt  = "यावत्" expr "॥" block "इति" "।" ;

foreach_stmt= "प्रत्येकम्" expr "ए" IDENT "॥" block "इति" "।" ;
```

**While example:**
```
यावत् अ < १०० ॥
    अ मुद्र्यताम् ।
    अ ← अ + १ ।
इति ।
```

**For-each example:**
```
प्रत्येकम् सूची ए तत्त्व ॥
    तत्त्व मुद्र्यताम् ।
इति ।
```

For-each iterates over:
- **Lists**: each element
- **Strings**: each character
- **Integers**: range `[0, n)`

### Functions

```ebnf
func_def    = "क्रिया" IDENT "(" [ param_list ] ")" "॥" block "इति" "।" ;
param_list  = param { "," param } ;
param       = IDENT [ "@" IDENT ] ;
```

**Example:**
```
क्रिया क्रमगुणितम् (न्) ॥
    यदि न् <= १ तर्हि ॥
        १ प्रतिददातु ।
    इति ।
    न् * क्रमगुणितम्(न् - १) प्रतिददातु ।
इति ।
```

### Expression-led Statements

```ebnf
expr_stmt   = expr "←" expr "।"                     (* assignment *)
            | expr "इति" "मुद्र्यताम्" "।"           (* print with इति *)
            | expr "मुद्र्यताम्" "।"                 (* print *)
            | expr "निर्गम्यताम्" "।"                (* exit *)
            | expr "प्रतिददातु" "।"                  (* return *)
            | expr expr "योजयतु" "।"                 (* append *)
            | expr expr "विभज्यताम्" "।"             (* split *)
            | expr "सञ्चिका" "पठ्यताम्" "।"          (* file read *)
            | expr "।" ;                             (* bare expression *)

break_stmt  = "विरम्यताम्" "।" ;
continue_stmt = "अनुवर्त्यताम्" "।" ;
```

### Expressions

```ebnf
expr        = or_expr ;
or_expr     = and_expr { "वा" and_expr } ;
and_expr    = not_expr { "च" not_expr } ;
not_expr    = "न" not_expr | comparison ;
comparison  = addition { comp_op addition } ;
addition    = multiply { add_op multiply } ;
multiply    = unary { mul_op unary } ;
unary       = "-" unary | postfix ;
postfix     = primary { call | index | prop_access } ;

call        = "(" [ arg_list ] ")" ;
index       = "[" expr "]" ;
prop_access = "स्य" IDENT [ "(" [ arg_list ] ")" ] ;
arg_list    = expr { "," expr } ;

primary     = INT_LIT
            | STRING_LIT
            | "सत्य"
            | "असत्य"
            | IDENT
            | "(" expr ")"
            | "[" [ expr { "," expr } ] "]" ;
```

---

## Operator Precedence (high → low)

| Precedence | Operators | Associativity | Description |
|:---:|---|:---:|---|
| 1 | `()` `[]` `स्य` | left | call, index, property |
| 2 | `-` (unary) | right | negation |
| 3 | `*` `/` `%` `गुणितम्` `भक्तम्` `शेषम्` | left | multiplicative |
| 4 | `+` `-` `योजितम्` `ऊनितम्` | left | additive |
| 5 | `==` `!=` `<` `>` `<=` `>=` | left | comparison |
|   | `समम्` `विषमम्` `न्यूनम्` `अधिकम्` `न्यूनसमम्` `अधिकसमम्` | | (Sanskrit equivalents) |
| 6 | `न` | right | logical NOT |
| 7 | `च` | left | logical AND (short-circuit) |
| 8 | `वा` | left | logical OR (short-circuit) |

---

## Lexical Grammar

### Token Types

#### Punctuation
| Token | Symbol | Description |
|---|---|---|
| DANDA | `।` | Statement terminator |
| DOUBLE_DANDA | `॥` | Block header terminator |
| LARROW | `←` | Assignment arrow |
| LPAREN | `(` | Left parenthesis |
| RPAREN | `)` | Right parenthesis |
| LBRACKET | `[` | Left bracket |
| RBRACKET | `]` | Right bracket |
| COMMA | `,` | Separator |

#### Infix Operators
| Token | Symbol |
|---|---|
| PLUS | `+` |
| MINUS | `-` |
| STAR | `*` |
| SLASH | `/` |
| PERCENT | `%` |
| EQ | `==` |
| NEQ | `!=` |
| LT | `<` |
| GT | `>` |
| LTE | `<=` |
| GTE | `>=` |

#### Keywords

| Keyword | Token | Meaning | Sanskrit Root |
|---|---|---|---|
| `मान` | MAAN | let (declaration) | √मन् (to think/consider) |
| `भवतु` | BHAVATU | let it be | √भू (to be), imperative |
| `यदि` | YADI | if | conditional particle |
| `तर्हि` | TARHI | then | correlative of यदि |
| `अथवा` | ATHAVA | or/else-if | disjunctive particle |
| `अन्यथा` | ANYATHA | otherwise/else | अन्य + था |
| `यावत्` | YAAVAT | while/as long as | √या (to go) + वत् |
| `प्रत्येकम्` | PRATYEKAM | for each | प्रति + एक |
| `ए` | E | in (iteration marker) | locative particle |
| `क्रिया` | KRIYA | function | √कृ (to do) |
| `प्रतिददातु` | PRATIDADAATU | return (let give back) | √दा (to give), imperative |
| `विरम्यताम्` | VIRAMYATAAM | break (let stop) | √रम् (to stop), passive imp. |
| `अनुवर्त्यताम्` | ANUVARTYATAAM | continue | √वृत् (to turn), passive imp. |
| `इति` | ITI | end/thus (block closer) | quotative particle |
| `मुद्र्यताम्` | MUDRYATAAM | print (let be printed) | √मुद्र् (to print), passive imp. |
| `निर्गम्यताम्` | NIRGAMYATAAM | exit (let depart) | √गम् (to go), passive imp. |
| `योजयतु` | YOJAYATU | append (let join) | √युज् (to join), causative imp. |
| `विभज्यताम्` | VIBHAJYATAAM | split (let be divided) | √भज् (to divide), passive imp. |
| `सञ्चिका` | SANCHIKA | file | सम् + √चि (to collect) |
| `पठ्यताम्` | PATHYATAAM | read (let be read) | √पठ् (to read), passive imp. |
| `स्य` | SYA | of (genitive marker) | 6th vibhakti suffix |

#### Sanskrit Operator Words

| Word | Token | Equivalent | Sanskrit Root |
|---|---|---|---|
| `योजितम्` | YOJITAM | `+` | √युज् (to join), past passive |
| `ऊनितम्` | UNITAM | `-` | √ऊन (to diminish) |
| `गुणितम्` | GUNITAM | `*` | √गुण् (to multiply) |
| `भक्तम्` | BHAKTAM | `/` | √भज् (to divide), past passive |
| `शेषम्` | SHESHAM | `%` | शेष (remainder) |
| `समम्` | SAMAM | `==` | सम (equal) |
| `विषमम्` | VISHAMAM | `!=` | विषम (unequal) |
| `न्यूनम्` | NYUNAM | `<` | न्यून (less) |
| `अधिकम्` | ADHIKAM | `>` | अधिक (more) |
| `न्यूनसमम्` | NYUNASAMAM | `<=` | न्यून + सम |
| `अधिकसमम्` | ADHIKASAMAM | `>=` | अधिक + सम |
| `च` | CHA | `and` | conjunction particle |
| `वा` | VA | `or` | disjunction particle |
| `न` | NA | `not` | negation particle |

#### Booleans
| Word | Token | Value |
|---|---|---|
| `सत्य` | TRUE | true |
| `असत्य` | FALSE | false |

### Identifiers

```
ident_start = devanagari_char | "_" ;
ident_char  = devanagari_char | "_" | digit ;
IDENT       = ident_start { ident_char } ;
```

Devanagari range: U+0900–U+097F (includes ZWJ U+200D for conjunct consonants).

### Number Literals

```
INT_LIT     = digit { digit }
            | deva_digit { deva_digit } ;
digit       = "0" | "1" | ... | "9" ;
deva_digit  = "०" | "१" | ... | "९" ;
```

Both `42` and `४२` are valid integer literals with value 42.

### String Literals

```
STRING_LIT  = '"' { string_char } '"' ;
string_char = escape_seq | any_char_except_quote_or_newline ;
escape_seq  = "\" ( "n" | "t" | "\" | '"' ) ;
```

### Comments

```
line_comment  = "#" { any_char } NEWLINE ;
block_comment = "{-" { any_char | block_comment } "-}" ;
```

Block comments nest: `{- outer {- inner -} still outer -}`.

---

## Built-in Properties (via `स्य`)

### String Properties

| Property | Syntax | Returns | Description |
|---|---|---|---|
| `दीर्घता` | `स्ट् स्य दीर्घता` | int | Character count (UTF-8 aware) |
| `उपपाठः` | `स्ट् स्य उपपाठः(start, end)` | str | Substring by char indices |
| `अन्वेषय` | `स्ट् स्य अन्वेषय(sub)` | int | Find substring, -1 if not found |
| `वर्णाङ्कः` | `स्ट् स्य वर्णाङ्कः` | int | Unicode codepoint of first char |
| `पाठरूपम्` | `स्ट् स्य पाठरूपम्` | str | Identity (already a string) |

### Integer Properties

| Property | Syntax | Returns | Description |
|---|---|---|---|
| `पाठरूपम्` | `स् स्य पाठरूपम्` | str | Convert to string (`42` → `"42"`) |

### List Properties

| Property | Syntax | Returns | Description |
|---|---|---|---|
| `दीर्घता` | `सू स्य दीर्घता` | int | Number of elements |

---

## Type System

### Types

| Type | Description | Truthiness |
|---|---|---|
| `int` | 64-bit signed integer | `0` is falsy |
| `str` | UTF-8 string | `""` is falsy |
| `bool` | `सत्य` / `असत्य` | as-is |
| `list` | Dynamic array | `[]` is falsy |
| `func` | Function reference | always truthy |

### Type Coercion

- `+` with any string operand: both sides coerced to string (concatenation)
- Division of two integers: integer division (truncating)
- For-each over an integer `n`: iterates `0, 1, ..., n-1`

---

## Scoping Rules

- **Lexical scoping**: Variables resolved in the nearest enclosing scope
- **Block scope**: `यदि`, `यावत्`, `प्रत्येकम्` create new scopes
- **Closures**: Functions capture their defining environment
- **मान creates**: A new binding in the current scope
- **← assigns**: To the nearest enclosing scope where the variable exists

---

## Grammatical Design Notes

### Why SOV?

Sanskrit is canonically SOV (Subject–Object–Verb). In SansScript:

```
"नमस्ते" इति मुद्र्यताम् ।
 ^^^^^^^^      ^^^^^^^^^^^
 Object        Verb (passive imperative)
```

This reads: "Let 'namaste' be printed" — a passive imperative construction, natural in Sanskrit.

### Why Passive Imperative?

Most verb-keywords use the passive imperative (लोट् लकार, कर्मणि प्रयोग):

- `मुद्र्यताम्` = "let it be printed" (√मुद्र् + यताम्)
- `निर्गम्यताम्` = "let there be departure" (निर् + √गम् + यताम्)
- `विरम्यताम्` = "let there be cessation" (वि + √रम् + यताम्)

This is the polite/formal register in Sanskrit, appropriate for commands to a machine.

### Why `इति`?

`इति` is Sanskrit's quotative particle ("thus"), used to close quotations and mark boundaries. It naturally serves as a block closer:

```
यदि अ > ५ तर्हि ॥
    अ मुद्र्यताम् ।
इति ।
```

Reading: "If a > 5, then: [print a]. Thus."

### Why `स्य`?

`स्य` is the genitive (6th vibhakti) suffix meaning "of". Property access becomes:

```
नाम स्य दीर्घता     # "length of name"
४२ स्य पाठरूपम्     # "string-form of 42"
```

This mirrors Sanskrit compound formation where the genitive shows possession/relation.

---

## Complete Keyword Reference

### Control Flow
```
मान ... भवतु ।          # declaration
← ।                     # assignment
यदि ... तर्हि ॥ ... इति ।  # if
अथवा यदि               # else-if
अन्यथा ॥ ... इति ।      # else
यावत् ... ॥ ... इति ।    # while
प्रत्येकम् ... ए ... ॥ ... इति ।  # for-each
क्रिया ... () ॥ ... इति ।  # function
```

### Actions (Verbs)
```
मुद्र्यताम् ।            # print
निर्गम्यताम् ।           # exit
प्रतिददातु ।             # return
विरम्यताम् ।            # break
अनुवर्त्यताम् ।          # continue
योजयतु ।               # append
विभज्यताम् ।            # split
पठ्यताम् ।              # read (with सञ्चिका)
```

### Operators (Sanskrit)
```
योजितम् ऊनितम् गुणितम् भक्तम् शेषम्    # + - * / %
समम् विषमम्                            # == !=
न्यूनम् अधिकम् न्यूनसमम् अधिकसमम्       # < > <= >=
च वा न                                # and or not
```

---

## Panini Grammar Integration

SansScript v2 integrates the Panini grammar engine (`panini/`) at the syntax level,
providing authentic Pāṇinian features. All features are **opt-in and backward-compatible**.

### Pragmas

```
#!sandhi       # Enable reverse sandhi preprocessing
#!strict       # Treat karaka/valency mismatches as errors
```

Pragmas appear at any point in the source file and are parsed as `PRAGMA` tokens.

### Phase 1: Vibhakti (Case Suffix) Annotations

Function parameters can carry vibhakti suffixes and kāraka annotations:

```ebnf
param       = IDENT [ "@" IDENT ] ;
param_list  = param { "," param } ;
func_def    = "क्रिया" IDENT "(" [ param_list ] ")" "॥" block "इति" "।" ;
```

**Vibhakti suffixes** are automatically detected:

| Suffix | Vibhakti | Case | Example |
|--------|----------|------|---------|
| `ः`    | प्रथमा   | Nominative | `रामः` → stem `राम` |
| `म्`   | द्वितीया  | Accusative | `फलम्` → stem `फल` |
| `एन/ना` | तृतीया  | Instrumental | `रामेन` → stem `राम` |
| `आय`   | चतुर्थी   | Dative | `रामाय` → stem `राम` |
| `आत्`  | पञ्चमी   | Ablative | `रामात्` → stem `राम` |
| `स्य`  | षष्ठी    | Genitive | (also handled by `स्य` token) |
| `ए/इ`  | सप्तमी   | Locative | `रामे` → stem `राम` |

**Kāraka annotations** (`@`) specify the semantic role:

| Kāraka | Vibhakti | Meaning |
|--------|----------|---------|
| `कर्तृ` | प्रथमा | Agent (doer) |
| `कर्म`  | द्वितीया | Object (patient) |
| `करण`  | तृतीया | Instrument |
| `सम्प्रदान` | चतुर्थी | Recipient |
| `अपादान` | पञ्चमी | Source |
| `सम्बन्ध` | षष्ठी | Relation |
| `अधिकरण` | सप्तमी | Location |

**Example:**
```
क्रिया गणय(सूचीः@कर्तृ, फलम्@कर्म) ॥
    सूची स्य दीर्घता मुद्र्यताम् ।
इति ।
```

The parameter `सूचीः@कर्तृ` is parsed as: name=`सूचीः`, stem=`सूची`, vibhakti=`प्रथमा`, karaka=`कर्तृ`.
The stem (`सूची`) is used for variable binding inside the function body.

Mismatches (e.g., `फलम्@कर्तृ` — accusative tagged as agent) produce:
- **Warnings** by default
- **Errors** with `#!strict` pragma

### Phase 2: Sandhi Preprocessing

When `#!sandhi` is active, the source is preprocessed through reverse sandhi
before tokenization. Fused Devanagari sequences are split into their component tokens.

```
#!sandhi
# रामोऽत्र would be split to रामः अत्र before tokenization
```

The `forward_sandhi(word1, word2)` function applies sandhi to combine two words.

### Phase 3: Verb Conjugation Aliases

Present indicative forms are accepted as aliases for their imperative equivalents:

| Conjugated Form | Equivalent Keyword | Meaning |
|----------------|-------------------|---------|
| `मुद्र्यते`     | `मुद्र्यताम्`      | print |
| `निर्गम्यते`    | `निर्गम्यताम्`     | exit |
| `प्रतिददाति`    | `प्रतिददातु`       | return |
| `विरम्यते`     | `विरम्यताम्`      | break |
| `अनुवर्त्यते`   | `अनुवर्त्यताम्`    | continue |
| `योजयति`       | `योजयतु`          | append |
| `विभज्यते`     | `विभज्यताम्`      | split |
| `पठ्यते`       | `पठ्यताम्`        | read |

**Example:**
```
"नमस्ते" इति मुद्र्यते ।    # same as मुद्र्यताम्
अ * अ प्रतिददाति ।          # same as प्रतिददातु
```

### Phase 4: Samasa Compound Diagnostics

When an undefined variable is encountered, the interpreter runs compound (samāsa) analysis
and suggests possible decompositions:

```
त्रुटि: अज्ञात चर: 'राजपुत्रः'
सूचना: समास विश्लेषण: राज + पुत्रः (तत्पुरुष)
```

In `#!strict` mode, the compiler also emits compound analysis hints for globals.

### Phase 5: Valency Frame Validation

With `#!strict` pragma, function definitions are validated against kāraka valency frames
from the Panini engine. Missing required kārakas or unexpected kārakas produce warnings.

### Panini Built-in Functions

| Function | Signature | Returns | Description |
|----------|-----------|---------|-------------|
| `विभक्ति` | `विभक्ति(word)` | `[stem, vibhakti]` | Extract vibhakti from word |
| `सन्धि` | `सन्धि(w1, w2)` | `str` | Apply forward sandhi |
| `क्रियारूप` | `क्रियारूप(word)` | `[lemma, lakara]` | Recognize verb conjugation |
| `समास` | `समास(word)` | `[left, right, type]` | Analyze compound |
