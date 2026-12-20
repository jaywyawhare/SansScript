# SansScript — Full Panini Grammar Specification

## Design Philosophy

SansScript is designed with authentic Panini-inspired grammar:

- **SOV Word Order** (Subject–Object–Verb): The verb comes last, as in Sanskrit
- **Danda Terminators**: `।` (danda) terminates statements; `॥` (double danda) opens blocks
- **Block Closers**: `इति ।` closes every block (if, while, for, function)
- **Vibhakti Case Markers**: `स्य` (genitive) for property access
- **Dhatu-based Keywords**: All keywords derived from Sanskrit verbal roots
- **Devanagari only**: Names and numbers are written in Devanagari. Latin letters and the digits `0-9` may appear only inside text and comments
- **Roles, not positions**: Parameters carry kārakas, and arguments can be passed by role (`"फलम्"@कर्म`)
- **Strict values**: 64-bit integers that never wrap, no implicit type conversion, no negative indexing; mistakes are errors, not surprises
- **Checked before running**: Unknown names, misplaced loop exits and wrong builtin arity are reported before the first statement runs

---

## EBNF Grammar

### Program Structure

```ebnf
program     = { pragma | import_stmt | test_block | statement } EOF ;
pragma      = "#!" IDENT ;
import_stmt = STRING_LIT ( "आनीयताम्" | "आनीयते" ) "।" ;   (* top level only *)
statement   = decl_stmt
            | if_stmt
            | while_stmt
            | foreach_stmt
            | times_stmt
            | match_stmt
            | func_def
            | try_stmt
            | defer_stmt
            | break_stmt
            | continue_stmt
            | expr_stmt ;
```

### Imports

`"पथ" आनीयताम् ।` runs another file's top level once and makes it a
**module**: its names are reached through the file's name with `स्य`. A file
imported a second time, or in a cycle, is skipped. The `.sans` ending may be
left off (`"सूची"` finds `सूची.sans`). The path is relative to the importing file; a bare name that is not found there comes from the standard
library in `lib/`:

| File | Gives |
|---|---|
| `सूची.sans` | `प्रतिचित्रय` (map), `छानय` (filter), `संक्षिप` (fold), `योगः`, `गुणनफलम्`, `अधिकतमः`, `न्यूनतमः`, `परिधिः` (range), `सर्वे`, `केचित्`, `अद्वितीयम्`, `युग्मय` (zip), `क्रमय_द्वारा` (sort by key) |
| `पाठ.sans` | `पुनरावर्तय` (repeat), `वामपूरय`, `दक्षिणपूरय` (pad), `पङ्क्तयः` (lines), `शब्दाः` (words) |
| `गणित.sans` | `निरपेक्षम्` (abs), `अधिकः`, `न्यूनः`, `घातः` (power), `महत्तमापवर्तकः` (gcd), `वर्गमूलम्` (integer square root), `अभाज्यः` (is prime) |

```
"सूची" आनीयताम् ।
सूची स्य योगः([१, २, ३]) मुद्र्यताम् ।        # 6
```

A module's name is its file name without `.sans`, so an imported file must be
named in Devanagari (`modules/bad-name.sans` cannot be imported), and two
imported files cannot share a name. Each module has its own top-level names:
`मान क …` in two files makes two different `क`s. Inside a module, its own
names are used bare. A name used bare that only a module has gets a hint:

```
error: line 2: unknown name 'योगः' (it is in 'सूची': write 'सूची स्य योगः')
error: line 2: module 'सूची' has no 'जोड़'
```

An error inside an imported file names it: `error: सूची.sans: line 12: …`.

### Declarations

```ebnf
decl_stmt   = ( "मान" | "नित्य" ) pattern expr "भवतु" "।" ;
pattern     = IDENT                                   (* "_" ignores the value *)
            | "[" [ pattern { "," pattern } ] "]"     (* a list of exactly that length *)
            | "{" expr ":" pattern { "," expr ":" pattern } "}" ;   (* a map with those keys *)
```

**Example:**
```
मान संख्या ५ भवतु ।
मान नाम "कृष्ण" भवतु ।
मान सूची [१, २, ३] भवतु ।
```

`नित्य` declares a constant: assigning to it, or declaring it again in the
same block, is an error found before running
(`cannot assign to constant 'सीमा'`). The value itself is not frozen: a
constant list can still be appended to.

```
नित्य सीमा १० भवतु ।
```

A pattern unpacks a list or map into several names at once. A list pattern
needs a list of exactly its length; a map pattern needs every key it names
(other keys are allowed). Anything else is an error (`cannot unpack [1, 2, 3]`).

```
मान [भागफल, शेष] [७ / २, ७ % २] भवतु ।
मान [अ, [ब, _]] [१, [२, ३]] भवतु ।
मान {"नाम": नाम, "आयु": _} व्यक्ति भवतु ।
```

### Assignment

```ebnf
assign_stmt = target "←" expr "।" ;
target      = IDENT | index_expr | "[" target { "," target } "]" ;
```

**Example:**
```
संख्या ← ७ ।
सूची[०] ← ९९ ।
[क, ख] ← [ख, क] ।          # swap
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

foreach_stmt= "प्रत्येकम्" expr "ए" ( pattern | IDENT "," pattern ) "॥" block "इति" "।" ;
times_stmt  = expr "वारम्" "॥" block "इति" "।" ;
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
- **Maps**: each key
- **Integers**: range `[0, n)`

The loop name can be a pattern: `प्रत्येकम् युग्माः ए [सं, अक्ष] ॥`. Two names
separated by a comma take the position and the element of a list or text, or
the key and the value of a map:

```
प्रत्येकम् ["अ", "ब"] ए स्था, मू ॥ "{स्था}={मू}" मुद्र्यताम् । इति ।     # 0=अ, 1=ब
प्रत्येकम् कोश ए कु, मू ॥ "{कु} → {मू}" मुद्र्यताम् । इति ।
```

`स वारम् ॥ … इति ।` runs the block `स` times (none if `स` is 0 or less);
`स` must be a पूर्णाङ्कः. `विरम्यताम्` and `अनुवर्त्यताम्` work inside it.

```
३ वारम् ॥ "नमः" मुद्र्यताम् । इति ।
```

### Matching: `अनुसारम्` … `चेत्`

```ebnf
match_stmt  = expr "अनुसारम्" "॥" { case } [ "अन्यथा" "॥" block "इति" "।" ] "इति" "।" ;
case        = case_pattern "चेत्" "॥" block "इति" "।" ;
case_pattern= literal { "वा" literal }        (* any of these values *)
            | pattern ;                       (* with literals allowed inside *)
literal     = [ "-" ] INT_LIT | [ "-" ] DEC_LIT | STRING_LIT | "सत्य" | "असत्य" ;
```

The value is compared with each case in order, and the first that fits runs.
A literal fits an equal value; a name fits anything and is bound for that
case's block only; list and map patterns fit as in `मान`, and nest. If no case
fits and there is no `अन्यथा`, it is an error (`no case matches 4`).

```
आकृति अनुसारम् ॥
    ० चेत् ॥ "शून्य" मुद्र्यताम् । इति ।
    १ वा २ वा ३ चेत् ॥ "लघु" मुद्र्यताम् । इति ।
    [अ, ब] चेत् ॥ "युग्म: {अ}, {ब}" मुद्र्यताम् । इति ।
    {"प्रकार": "वृत्त", "त्रिज्या": त्र} चेत् ॥ "वृत्त {त्र}" मुद्र्यताम् । इति ।
    अन्यथा ॥ "अन्य" मुद्र्यताम् । इति ।
इति ।
```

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

### Errors: `प्रयत्नः` … `विफले` … `सर्वथा`

```ebnf
try_stmt    = "प्रयत्नः" "॥" block "इति" "।"
              [ "विफले" IDENT "॥" block "इति" "।" ]
              [ "सर्वथा" "॥" block "इति" "।" ] ;      (* at least one of the two *)
defer_stmt  = "अन्ते" "॥" block "इति" "।" ;
```

If anything in the first block fails, the rest of it is skipped and the second
block runs with the error bound to the name. A runtime error arrives as its
message text; `त्रुटि(v)` arrives as `v` itself, so an error can carry a list or
a map. Errors found before running (unknown names and the like) cannot be caught.

```
प्रयत्नः ॥
    १ / ० मुद्र्यताम् ।
इति । विफले द ॥
    "दोषः: " + द मुद्र्यताम् ।        # दोषः: division by zero
इति ।
```

The `सर्वथा` block ("in every case") runs last, however the `प्रयत्नः` part
ends: normally, with an error (which, if not caught by `विफले`, carries on after
`सर्वथा` finishes), or by `प्रतिददातु`, `विरम्यताम्` or `अनुवर्त्यताम्`. It does
not run when the program ends with `निर्गम्यताम्`.

```
प्रयत्नः ॥
    सञ्चिका_काम() ।
इति । सर्वथा ॥
    "साफ़ किया" मुद्र्यताम् ।
इति ।
```

`अन्ते ॥ … इति ।` ("at the end") inside a block saves its body to run when that
block ends, by any of the same routes. Several run last-first. It is shorthand
for wrapping the rest of the block in `प्रयत्नः … सर्वथा`, so it is not allowed
at the top level of a file.

```
क्रिया काम () ॥
    "आरम्भ" मुद्र्यताम् ।
    अन्ते ॥ "समापन" मुद्र्यताम् । इति ।
    "मध्य" मुद्र्यताम् ।
इति ।                     # आरम्भ, मध्य, समापन
```

### Tests: `परीक्षा` and `अपेक्ष्यताम्`

```ebnf
test_block  = "परीक्षा" STRING_LIT "॥" block "इति" "।" ;   (* top level only *)
```

`(शर्त) अपेक्ष्यताम् ।` ("let it be expected") is an error
(`expectation failed`) unless the condition is `सत्य`. It works anywhere.

A `परीक्षा` block is a named test. Running a file normally skips its tests;
`sans परीक्षा फ़ाइल.sans` runs the file's top level once, then each test in
order, and prints one line per test (`✓ name` or `✗ name: error`), then a count. It exits with 1 if any
failed.

```
क्रिया जोड़ (क, ख) ॥ क + ख प्रतिददातु । इति ।
परीक्षा "जोड़" ॥
    (जोड़(२, ३) समम् ५) अपेक्ष्यताम् ।
इति ।
```
```
$ ./sans परीक्षा गणना.sans
✓ जोड़
1 passed, 0 failed
```

The standard library files in `lib/` carry their own tests.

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
            | expr expr "अपनयतु" "।"                 (* remove a map key or list index *)
            | expr "अपेक्ष्यताम्" "।"                (* expect: error unless सत्य *)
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

call        = "(" [ call_arg { "," call_arg } ] ")" ;
call_arg    = expr [ "@" IDENT ] ;                  (* optional kāraka label *)
index       = "[" expr "]" ;
prop_access = "स्य" IDENT [ "(" [ arg_list ] ")" ] ;
arg_list    = expr { "," expr } ;

primary     = INT_LIT
            | DEC_LIT
            | STRING_LIT
            | "सत्य"
            | "असत्य"
            | IDENT
            | IDENT "स्य" IDENT                     (* a module's name *)
            | "(" expr ")"
            | "[" [ expr { "," expr } ] "]"
            | "{" [ expr ":" expr { "," expr ":" expr } ] "}" ;   (* map *)
```

Write `{ -१: …}` with a space: `{-` opens a comment.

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
| LBRACE | `{` | Map start |
| RBRACE | `}` | Map end |
| COLON | `:` | Key–value separator |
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
| `प्रयत्नः` | PRAYATNAH | try (an attempt) | प्र + √यत् (to strive) |
| `विफले` | VIPHALE | on failure | वि + फल, locative |
| `अपनयतु` | APANAYATU | remove (let take away) | अप + √नी (to lead), imperative |
| `आनीयताम्` | ANIYATAAM | import (let be brought) | आ + √नी, passive imp. |
| `नित्य` | NITYA | constant (declaration) | नित्य (eternal) |
| `अनुसारम्` | ANUSAARAM | match (according to) | अनु + √सृ (to follow) |
| `चेत्` | CHET | case (if it is) | conditional particle |
| `वारम्` | VAARAM | times (repeat) | वार (a turn) |
| `सर्वथा` | SARVATHAA | finally (in every case) | सर्व + था |
| `अन्ते` | ANTE | defer (at the end) | अन्त, locative |
| `परीक्षा` | PAREEKSHAA | test block | परि + √ईक्ष् (to examine) |
| `अपेक्ष्यताम्` | APEKSHYATAAM | expect (let be expected) | अप + √ईक्ष्, passive imp. |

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
ident_char  = devanagari_char | "_" ;
IDENT       = ident_start { ident_char } ;
```

Devanagari range: U+0900–U+097F (includes ZWJ U+200D for conjunct consonants,
and the digits `०-९` after the first character).

Code is written in Devanagari. Outside text and comments, a Latin letter or a
digit `0-9` is an error: `मान count १ भवतु ।` gives
`Latin letter 'c': write names in Devanagari`, and `अ योजितम् 2` gives
`digit '2': write numbers with ०-९`. Every operator also has a word form
(`योजितम्` for `+`, `न्यूनसमम्` for `<=`), so a program needs nothing outside
Devanagari except punctuation. `tools/devanagarify.py` rewrites older code.

### Number Literals

```
INT_LIT     = deva_digit { deva_digit } ;
deva_digit  = "०" | "१" | ... | "९" ;
```

```
DEC_LIT     = deva_digit { deva_digit } "." deva_digit { deva_digit } ;
```

`४२` is the integer 42; `३.१४` is a decimal. Both digits sides are needed: `१.`
and `.५` are errors. Output uses `0-9` unless the program has `#!देवाङ्काः`.

### String Literals

```
STRING_LIT  = '"' { string_char } '"' ;
string_char = escape_seq | any_char_except_quote_or_newline ;
escape_seq  = "\" ( "n" | "t" | "\" | '"' | "{" | "}" ) ;
```

`{expr}` inside text puts the value of `expr` there, formatted as
`मुद्र्यताम्` would. `"नमः {नाम}!"` is `("नमः " + (नाम) + "!")`, so any
expression works, including one with its own text: `"{"[" + नाम + "]"}"`.
Write `\{` for a literal brace; `{}` with nothing inside, or a `{` without
its `}`, is an error.

```
"{सङ्ख्या} + {सङ्ख्या} = {सङ्ख्या + सङ्ख्या}" मुद्र्यताम् ।     # 3 + 3 = 6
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
| `दीर्घता` | `स्ट् स्य दीर्घता` | पूर्णाङ्कः | Number of code points |
| `उपपाठः` | `स्ट् स्य उपपाठः(आ, अं)` | पाठः | Code points `आ` up to `अं`; out of range is an error |
| `अन्वेषय` | `स्ट् स्य अन्वेषय(उप)` | पूर्णाङ्कः | Position of `उप`, -1 if absent |
| `वर्णाङ्कः` | `स्ट् स्य वर्णाङ्कः` | पूर्णाङ्कः | Code point of the first character |
| `अक्षराणि` | `स्ट् स्य अक्षराणि` | सूची | Written syllables (aksharas): `"नमस्ते"` → `[न, म, स्ते]` |
| `पाठरूपम्` | `स्ट् स्य पाठरूपम्` | पाठः | The string itself |
| `अस्ति` | `स्ट् स्य अस्ति(उप)` | सत्यता | Whether `उप` occurs in it |
| `आरभते` / `समाप्यते` | `स्ट् स्य आरभते(उप)` | सत्यता | Starts / ends with `उप` |
| `प्रतिस्थापय` | `स्ट् स्य प्रतिस्थापय(पु, न)` | पाठः | Every `पु` replaced by `न`; `पु` must not be empty |
| `विभाजय` | `स्ट् स्य विभाजय(वि)` | सूची | Pieces between each `वि`; with `""`, the characters |
| `रिक्तहीनम्` | `स्ट् स्य रिक्तहीनम्` | पाठः | Without spaces, tabs and line breaks at either end |

An akshara starts at every code point except a combining sign (vowel signs,
virāma, nukta, anusvāra, visarga, ZWJ/ZWNJ) or a consonant that follows a virāma.

### Properties of Other Types

| Property | Types | Returns | Description |
|---|---|---|---|
| `दीर्घता` | सूची, कोशः | पूर्णाङ्कः | Number of elements or keys |
| `अस्ति(x)` | सूची | सत्यता | Whether some element `== x` |
| `अन्वेषय(x)` | सूची | पूर्णाङ्कः | Position of the first element `== x`, -1 if none |
| `उपसूची(आ, अं)` | सूची | सूची | Elements `आ` up to `अं`, as a new list |
| `क्रमितम्` | सूची | सूची | Sorted copy; all पूर्णाङ्कः or all पाठः |
| `विपरीतम्` | सूची | सूची | Reversed copy |
| `संयोजय(वि)` | सूची | पाठः | Elements as text, joined with `वि` |
| `कुञ्जिकाः` | कोशः | सूची | Keys, in insertion order |
| `मूल्यानि` | कोशः | सूची | Values, in insertion order |
| `प्राप्य(k, d)` | कोशः, सूची | any | The value at key or index `k`, or `d` if there is none |
| `अस्ति(k)` | कोशः | सत्यता | Whether `k` is a key |
| `पाठरूपम्` | any | पाठः | The value as `मुद्र्यताम्` prints it |

Any other property is an error: `int has no property 'दीर्घता'`.

---

## Values and Operations

SansScript does not convert between types behind your back. Every operation
says which types it takes, and anything else stops the program with an error.

### Types

`प्रकार(x)` names the type of a value:

| Type | Values |
|---|---|
| `पूर्णाङ्कः` | 64-bit signed integers |
| `दशमलवः` | Decimals (64-bit floating point) |
| `पाठः` | Unicode text |
| `सत्यता` | `सत्य`, `असत्य` |
| `सूची` | Lists (shared when assigned) |
| `कोशः` | Maps from पूर्णाङ्कः or पाठः keys to any value, in insertion order (shared when assigned) |
| `क्रिया` | Functions and closures |

There is no truthiness. Conditions (`यदि`, `यावत्`) and the operands of `च`, `वा`, `न` must be a सत्यता; anything else is an error (`condition must be a bool, got int`). Write `स स्य दीर्घता > ०`, not `स`.

### Arithmetic

- `+ - * / %` take two पूर्णाङ्कः; `-x` takes one.
- A result outside the 64-bit range is an error (`integer overflow`), not a wrap or a bignum.
- `/` truncates toward zero: `-७ / २` is `-3`. `%` takes the sign of the dividend: `-७ % २` is `-1`.
- Dividing by zero is an error (`division by zero`).
- `+` with a पाठः on either side joins the two as text, formatting the other side as `मुद्र्यताम्` would. No other operator accepts text: `"क" * ३` is an error.
- The same operators take two दशमलवः. Integers and decimals never mix (`'+' cannot take decimal and int`): convert with `दशमलव(न)` or `पूर्णम्(द)`, which drops the fraction toward zero. `दशमलव` also reads text (`दशमलव("-१२.५")`).
- A decimal division by zero is an error, and so is a result too large to hold (`decimal overflow`); there is no infinity or NaN.
- Decimals print in the shortest form that reads back as the same number, with at least one digit after the point: `२.०` prints `2.0`, `०.१ + ०.२` prints `0.30000000000000004`, very large or small ones in exponent form (`1e+21`).

### Comparison and Logic

- `< > <= >=` compare पूर्णाङ्कः with पूर्णाङ्कः, दशमलवः with दशमलवः, or पाठः with पाठः (by code point). Anything else is an error.
- `==` and `!=` never fail. Values of different types are unequal (`१ == सत्य` is `असत्य`, `३ == "3"` is `असत्य`); lists compare element by element, maps key by key in any order; functions are equal only to themselves.
- `च`, `वा`, `न` take and give a सत्यता. `च` and `वा` evaluate their right side only when needed, so `असत्य च ५` is `असत्य` without an error.

### Indexing and Iteration

- `x[i]` takes a पूर्णाङ्कः `i` with `0 <= i < x स्य दीर्घता`, on a सूची or a पाठः (one character). A negative or too-large index is an error; there is no counting from the end.
- `m[k]` on a कोशः gives the value for key `k`; a missing key is an error (`key 'b' not found`), so check with `m स्य अस्ति(k)`. `m[k] ← v` adds or replaces.
- `x k अपनयतु ।` removes key `k` from a कोशः, or the element at index `k` from a सूची.
- `प्रत्येकम्` goes over a सूची (elements), a पाठः (characters), a कोशः (keys) or a पूर्णाङ्कः `n` (`0` to `n-1`). Anything else is an error.

### Integers in Devanagari

Integer literals use `०-९`. `अभि_पाठ` reads text with either `०-९` or `0-9`, and nothing
else: `"१२"` gives 12, `"12क"` is an error. With the pragma `#!देवाङ्काः`, every
integer the program turns into text (printing, `+` with text, `पाठ_अभि`,
`पाठरूपम्`) is written with Devanagari digits.

---

## Scoping Rules

- `मान` creates a name in the current block; `←` changes an existing one. Assigning to a name that was never declared is an error.
- `यदि`, `यावत्`, `प्रत्येकम्` and function bodies are blocks; a name declared inside one is gone after `इति`.
- At the top level, a name can be used only after its `मान`. Inside a function body, every top-level name can be used, since the body runs later; reading one that has not been set yet is an error (`'x' is used before it is set`).
- A function defined inside another sees the enclosing function's names as they were when it was defined (captured by value). It cannot assign to them. It can call itself by name.
- `विरम्यताम्` and `अनुवर्त्यताम्` must be inside a loop of the same function.
- These checks run before the program starts: a program with an unknown name does not run at all.

### Functions and Calls

- Calling with the wrong number of arguments is an error. Builtins are checked before the program runs.
- A function without `प्रतिददातु` returns `0`.
- Calls nest at most 1024 deep (`call depth limit (1024) exceeded`).

---

## Errors

An error that is not caught stops the program with exit code 1. It names the
line (and the file, for an imported one) on standard error; the command-line
tools also show the line itself:

```
error: line 4: unknown name 'फलम' (did you mean 'फलम्'?)   (found before running)
     4 | फलम मुद्र्यताम् ।
error: line 9: index 5 out of range             (found while running)
error: सूची.sans: line 12: division by zero     (inside an imported file)
```

The messages are in English; type names in them are `int`, `text`, `bool`,
`decimal`, `list`, `map`, `function`. `त्रुटि(सन्देश)` raises an error with your own value,
printed as given (`error: मेरा दोष`), and `प्रयत्नः` … `विफले` catches errors.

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
प्रयत्नः ॥ ... इति । विफले द ॥ ... इति ।  # try / catch
"पथ" आनीयताम् ।          # import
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
अपनयतु ।               # remove (map key or list index)
```

### Operators (Sanskrit)
```
योजितम् ऊनितम् गुणितम् भक्तम् शेषम्    # + - * / %
समम् विषमम्                            # == !=
न्यूनम् अधिकम् न्यूनसमम् अधिकसमम्       # < > <= >=
च वा न                                # and or not
```

---

## Pāṇinian Features

These are part of the language, not a library: the case endings of names and
the roles of arguments are checked by the parser.

### Pragmas

```
#!कठोरम्       # Check verb frames (valency) of kāraka functions
#!सन्धिः        # Split known fused words in the source before tokenizing
#!देवाङ्काः     # Write integers with Devanagari digits
```

Pragmas may appear anywhere in the file and apply to the whole program. Any other
`#!` line is an error.

### Kāraka Parameters

A parameter may name its semantic role (kāraka) with `@`:

```ebnf
param       = IDENT [ "@" IDENT ] ;
```

| Kāraka | Required case (vibhakti) | Role |
|--------|----------|---------|
| `कर्तृ` | प्रथमा | Agent |
| `कर्म`  | द्वितीया | Object |
| `करण`  | तृतीया | Instrument |
| `सम्प्रदान` | चतुर्थी | Recipient |
| `अपादान` | पञ्चमी | Source |
| `सम्बन्ध` | षष्ठी | Relation |
| `अधिकरण` | सप्तमी | Location |

The case of a parameter is read from its ending:

| Ending | Vibhakti | Example |
|--------|----------|---------|
| `ेन`, `ना` | तृतीया | `बालेन` → `बाल` |
| `ाय`   | चतुर्थी | `मित्राय` → `मित्र` |
| `ात्`  | पञ्चमी | `ग्रामात्` → `ग्राम` |
| `स्य`  | षष्ठी | `रामस्य` → `राम` |
| `ः`    | प्रथमा | `रामः` → `राम` |
| `म्`   | द्वितीया | `फलम्` → `फल` |
| `े`, `ि` | सप्तमी | `वने` → `वन` |

The first ending that matches, in this order, wins. A parameter with a kāraka
is bound to its stem: in `क्रिया दा (फलम्@कर्म) ॥ … इति ।` the body uses `फल`. A
parameter without a kāraka is bound to the word as written.

An unknown kāraka (`फलम्@पुस्तक`) and a case that does not fit the role
(`ग्रन्थेन@कर्म`: तृतीया where द्वितीया is required) are always errors.

### Kāraka Calls

An argument may be labelled with the role it fills, and then its position does
not matter:

```
क्रिया दा (दाता@कर्तृ, फलम्@कर्म, मित्राय@सम्प्रदान) ॥
    दाता + " " + मित्र + " " + फल + " ददाति" मुद्र्यताम् ।
इति ।

दा("सीतायै"@सम्प्रदान, "फलम्"@कर्म, "रामः"@कर्तृ) ।   # रामः सीतायै फलम् ददाति
दा("गुरुः", "पुस्तकम्"@कर्म, "शिष्याय"@सम्प्रदान) ।
```

Labelled arguments go to the parameter with that kāraka; unlabelled ones fill
the remaining parameters in order. Arguments are evaluated in parameter order.
Labels are allowed only when calling a top-level function by name, with exactly
as many arguments as it has parameters. A label the function does not have, or
the same label twice, is an error.

### Verb Frames (`#!कठोरम्`)

Under `#!कठोरम्`, a function that declares any kāraka and is named after one of
these verb roots must declare the kārakas the root needs:

| Root | Required |
|------|----------|
| `दा` (give) | `कर्म`, `सम्प्रदान` |
| `पठ्`, `कृ`, `वद्`, `दृश्`, `श्रु`, `मुद्र्`, `युज्`, `भज्`, `लिख्`, `नी`, `ज्ञा` | `कर्म` |

### Sandhi Preprocessing (`#!सन्धिः`)

Before tokenizing, each word found in a fixed table of fused forms is replaced
by its parts, outside strings and comments: `रामश्च` → `रामः च`, `सोऽपि` → `सः अपि`,
`देवालयः` → `देव आलयः`, and so on (`REVERSE_SANDHI` in
`bootstrap/panini_bridge.py`). Words not in the table are read as written; the
pass never guesses.

### Verb Conjugation Aliases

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
| `अपनयति`       | `अपनयतु`          | remove |
| `आनीयते`       | `आनीयताम्`        | import |

### Grammar Builtins

| Function | Signature | Returns | Description |
|----------|-----------|---------|-------------|
| `विभक्ति` | `विभक्ति(word)` | `[stem, vibhakti]` | Extract vibhakti from word |
| `सन्धि` | `सन्धि(w1, w2)` | `str` | Join two words with vowel sandhi (savarṇa-dīrgha, guṇa, vṛddhi, yaṇ); other junctions are joined with a space |
| `क्रियारूप` | `क्रियारूप(word)` | `[lemma, lakara]` | Root and tense of a known verb form; `[]` if unknown |
| `समास` | `समास(word)` | `[left, right, type]` | Parts of a known compound; `[]` if unknown |
