"""SansScript Lexer — UTF-8 tokenizer with Devanagari keyword/operator recognition."""

from enum import Enum, auto
from dataclasses import dataclass
from typing import List

from sans_builtins import located


class TT(Enum):
    # Literals
    INT = auto()
    DECIMAL = auto()
    STRING = auto()
    TRUE = auto()
    FALSE = auto()

    # Identifiers
    IDENT = auto()

    # Keywords
    MAAN = auto()          # मान (let)
    BHAVATU = auto()       # भवतु (be)
    YADI = auto()          # यदि (if)
    TARHI = auto()         # तर्हि (then)
    ATHAVA = auto()        # अथवा (else-if prefix)
    ANYATHA = auto()       # अन्यथा (else)
    YAAVAT = auto()        # यावत् (while)
    PRATYEKAM = auto()     # प्रत्येकम् (for-each)
    E = auto()             # ए (in, for for-each)
    KRIYA = auto()         # क्रिया (function)
    PRATIDADAATU = auto()  # प्रतिददातु (return)
    VIRAMYATAAM = auto()   # विरम्यताम् (break)
    ANUVARTYATAAM = auto() # अनुवर्त्यताम् (continue)
    ITI = auto()           # इति (end block / quotative)
    MUDRYATAAM = auto()    # मुद्र्यताम् (print)
    NIRGAMYATAAM = auto()  # निर्गम्यताम् (exit)
    YOJAYATU = auto()      # योजयतु (append)
    VIBHAJYATAAM = auto()  # विभज्यताम् (split)
    SANCHIKA = auto()      # सञ्चिका (file)
    PATHYATAAM = auto()    # पठ्यताम् (read)
    NITYA = auto()         # नित्य (constant declaration)
    ANUSARAM = auto()      # अनुसारम् (match)
    CHET = auto()          # चेत् (a match case)
    VAARAM = auto()        # वारम् (repeat N times)
    APEKSHYATAAM = auto()  # अपेक्ष्यताम् (expect / assert)
    ANTE = auto()          # अन्ते (run at the end of the block)
    SARVATHA = auto()      # सर्वथा (finally)
    PARIKSHA = auto()      # परीक्षा (test block)
    SYA = auto()           # स्य (genitive, "of")
    PRAYATNAH = auto()     # प्रयत्नः (try)
    VIPHALE = auto()       # विफले (on failure)
    APANAYATU = auto()     # अपनयतु (remove)
    ANIYATAAM = auto()     # आनीयताम् (import)

    # Sanskrit operator words
    YOJITAM = auto()       # योजितम् (+)
    UNITAM = auto()        # ऊनितम् (-)
    GUNITAM = auto()       # गुणितम् (*)
    BHAKTAM = auto()       # भक्तम् (/)
    SHESHAM = auto()       # शेषम् (%)
    SAMAM = auto()         # समम् (==)
    VISHAMAM = auto()      # विषमम् (!=)
    NYUNAM = auto()        # न्यूनम् (<)
    ADHIKAM = auto()       # अधिकम् (>)
    NYUNASAMAM = auto()    # न्यूनसमम् (<=)
    ADHIKASAMAM = auto()   # अधिकसमम् (>=)
    CHA = auto()           # च (and)
    VA = auto()            # वा (or)
    NA = auto()            # न (not)

    # Symbols
    DANDA = auto()         # ।
    DOUBLE_DANDA = auto()  # ॥
    LARROW = auto()        # ←
    LPAREN = auto()
    RPAREN = auto()
    LBRACKET = auto()
    RBRACKET = auto()
    LBRACE = auto()
    RBRACE = auto()
    COLON = auto()
    COMMA = auto()
    PLUS = auto()
    MINUS = auto()
    STAR = auto()
    SLASH = auto()
    PERCENT = auto()
    EQ = auto()            # ==
    NEQ = auto()           # !=
    LT = auto()
    GT = auto()
    LTE = auto()
    GTE = auto()

    # Panini grammar tokens
    AT = auto()            # @ (kāraka annotation)
    PRAGMA = auto()        # #!directive

    # Special
    EOF = auto()
    NEWLINE = auto()


@dataclass
class Token:
    type: TT
    value: str
    line: int
    col: int

    def __repr__(self):
        return f"Token({self.type.name}, {self.value!r}, L{self.line})"


KEYWORDS = {
    'मान': TT.MAAN,
    'भवतु': TT.BHAVATU,
    'यदि': TT.YADI,
    'तर्हि': TT.TARHI,
    'अथवा': TT.ATHAVA,
    'अन्यथा': TT.ANYATHA,
    'यावत्': TT.YAAVAT,
    'प्रत्येकम्': TT.PRATYEKAM,
    'ए': TT.E,
    'क्रिया': TT.KRIYA,
    'प्रतिददातु': TT.PRATIDADAATU,
    'विरम्यताम्': TT.VIRAMYATAAM,
    'अनुवर्त्यताम्': TT.ANUVARTYATAAM,
    'इति': TT.ITI,
    'मुद्र्यताम्': TT.MUDRYATAAM,
    'निर्गम्यताम्': TT.NIRGAMYATAAM,
    'योजयतु': TT.YOJAYATU,
    'विभज्यताम्': TT.VIBHAJYATAAM,
    'सञ्चिका': TT.SANCHIKA,
    'पठ्यताम्': TT.PATHYATAAM,
    'स्य': TT.SYA,
    'प्रयत्नः': TT.PRAYATNAH,
    'विफले': TT.VIPHALE,
    'अपनयतु': TT.APANAYATU,
    'आनीयताम्': TT.ANIYATAAM,
    'नित्य': TT.NITYA,
    'अनुसारम्': TT.ANUSARAM,
    'चेत्': TT.CHET,
    'वारम्': TT.VAARAM,
    'अपेक्ष्यताम्': TT.APEKSHYATAAM,
    'अन्ते': TT.ANTE,
    'सर्वथा': TT.SARVATHA,
    'परीक्षा': TT.PARIKSHA,
    # Sanskrit operator words
    'योजितम्': TT.YOJITAM,
    'ऊनितम्': TT.UNITAM,
    'गुणितम्': TT.GUNITAM,
    'भक्तम्': TT.BHAKTAM,
    'शेषम्': TT.SHESHAM,
    'समम्': TT.SAMAM,
    'विषमम्': TT.VISHAMAM,
    'न्यूनम्': TT.NYUNAM,
    'अधिकम्': TT.ADHIKAM,
    'न्यूनसमम्': TT.NYUNASAMAM,
    'अधिकसमम्': TT.ADHIKASAMAM,
    'च': TT.CHA,
    'वा': TT.VA,
    'न': TT.NA,
    # Boolean literals
    'सत्य': TT.TRUE,
    'असत्य': TT.FALSE,
}

# Conjugated verb forms mapping to their imperative equivalents.
# These allow using present indicative forms interchangeably with
# the imperative forms already in the language.
VERB_FORM_ALIASES = {
    'मुद्र्यते': TT.MUDRYATAAM,       # present indicative → print
    'निर्गम्यते': TT.NIRGAMYATAAM,    # present indicative → exit
    'विभज्यते': TT.VIBHAJYATAAM,     # present indicative → split
    'प्रतिददाति': TT.PRATIDADAATU,    # present indicative → return
    'विरम्यते': TT.VIRAMYATAAM,      # present indicative → break
    'अनुवर्त्यते': TT.ANUVARTYATAAM,  # present indicative → continue
    'योजयति': TT.YOJAYATU,           # present indicative → append
    'पठ्यते': TT.PATHYATAAM,         # present indicative → read
    'अपनयति': TT.APANAYATU,          # present indicative → remove
    'आनीयते': TT.ANIYATAAM,          # present indicative → import
    'अपेक्ष्यते': TT.APEKSHYATAAM,    # present indicative → expect
}
# Merge into KEYWORDS for lookup
KEYWORDS.update(VERB_FORM_ALIASES)


SIMPLE = {
    '(': TT.LPAREN, ')': TT.RPAREN, '[': TT.LBRACKET, ']': TT.RBRACKET,
    '{': TT.LBRACE, '}': TT.RBRACE, ':': TT.COLON, ',': TT.COMMA,
    '+': TT.PLUS, '-': TT.MINUS, '*': TT.STAR, '/': TT.SLASH, '%': TT.PERCENT,
    '<': TT.LT, '>': TT.GT, '@': TT.AT,
}

# How each symbol token is written, for error messages.
SYMBOLS = {tt: ch for ch, tt in SIMPLE.items()}
SYMBOLS.update({TT.DANDA: '।', TT.DOUBLE_DANDA: '॥', TT.LARROW: '←', TT.EQ: '==', TT.NEQ: '!=',
                TT.LTE: '<=', TT.GTE: '>='})


def _is_devanagari(ch: str) -> bool:
    cp = ord(ch)
    return 0x0900 <= cp <= 0x097F or cp == 0x200D  # Devanagari block + ZWJ


def _is_ident_start(ch: str) -> bool:
    return _is_devanagari(ch) or ch == '_'


def _is_ident_char(ch: str) -> bool:
    return _is_devanagari(ch) or ch == '_'


# Code is written in Devanagari: Latin letters and the digits 0-9 are allowed only
# inside text and comments.
PRAGMAS = ('कठोरम्', 'सन्धिः', 'देवाङ्काः')


def _latin_error(ch, line, col):
    if '0' <= ch <= '9':
        return LexerError(f"digit '{ch}': write numbers with ०-९", line, col)
    return LexerError(f"Latin letter '{ch}': write names in Devanagari", line, col)


class LexerError(Exception):
    def __init__(self, msg, line, col, file=''):
        super().__init__(located(file, line, msg))
        self.msg = msg
        self.line = line
        self.col = col
        self.file = file


def preprocess_sandhi(source: str) -> str:
    """Apply reverse sandhi to source when #!सन्धिः pragma is active.

    This is called externally by the parser/driver after detecting the pragma.
    """
    from panini_bridge import apply_sandhi_to_source
    return apply_sandhi_to_source(source)


def _interpolation_end(source, i, line, col):
    """Index of the } closing the {…} that starts at source[i]; text inside it is skipped."""
    depth, j = 0, i
    while j < len(source) and source[j] != '\n':
        ch = source[j]
        if ch == '"':
            j += 1
            while j < len(source) and source[j] not in '"\n':
                j += 2 if source[j] == '\\' else 1
            if j >= len(source) or source[j] != '"':
                break
        elif ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                return j
        j += 1
    raise LexerError("unterminated {…} in text; write \\{ for a brace", line, col)


def tokenize(source: str, first_line: int = 1) -> List[Token]:
    tokens: List[Token] = []
    i = 0
    line = first_line
    col = 1

    while i < len(source):
        ch = source[i]

        # Newlines
        if ch == '\n':
            line += 1
            col = 1
            i += 1
            continue

        # Whitespace
        if ch in ' \t\r':
            i += 1
            col += 1
            continue

        # Pragma or single-line comment
        if ch == '#':
            if i + 1 < len(source) and source[i + 1] == '!':
                # Pragma: #!directive
                start_col = col
                i += 2
                col += 2
                pragma = []
                while i < len(source) and source[i] != '\n':
                    pragma.append(source[i])
                    i += 1
                    col += 1
                name = ''.join(pragma).strip()
                if name not in PRAGMAS:
                    raise LexerError(f"unknown pragma '#!{name}' (known: "
                                     + ', '.join('#!' + p for p in PRAGMAS) + ")", line, start_col)
                tokens.append(Token(TT.PRAGMA, name, line, start_col))
                continue
            while i < len(source) and source[i] != '\n':
                i += 1
            continue

        # Multi-line comment {- ... -}
        if ch == '{' and i + 1 < len(source) and source[i + 1] == '-':
            start_line = line
            i += 2
            col += 2
            depth = 1
            while i < len(source) and depth > 0:
                if source[i] == '{' and i + 1 < len(source) and source[i + 1] == '-':
                    depth += 1
                    i += 2
                    col += 2
                elif source[i] == '-' and i + 1 < len(source) and source[i + 1] == '}':
                    depth -= 1
                    i += 2
                    col += 2
                elif source[i] == '\n':
                    line += 1
                    col = 1
                    i += 1
                else:
                    i += 1
                    col += 1
            if depth > 0:
                raise LexerError("unterminated comment", start_line, 1)
            continue

        # Double danda ॥
        if ch == '॥':
            tokens.append(Token(TT.DOUBLE_DANDA, '॥', line, col))
            i += 1
            col += 1
            continue

        # Single danda ।
        if ch == '।':
            tokens.append(Token(TT.DANDA, '।', line, col))
            i += 1
            col += 1
            continue

        # Left arrow ←
        if ch == '←':
            tokens.append(Token(TT.LARROW, '←', line, col))
            i += 1
            col += 1
            continue

        # String literals
        if ch == '"':
            start_col = col
            i += 1
            col += 1
            s = []
            parts = []     # for "…{expr}…": text pieces and the tokens of each {expr}
            while i < len(source) and source[i] != '"':
                if source[i] == '\\' and i + 1 < len(source):
                    nxt = source[i + 1]
                    if nxt == 'n':
                        s.append('\n')
                    elif nxt == 't':
                        s.append('\t')
                    elif nxt in '\\"{}':
                        s.append(nxt)
                    else:
                        s.append('\\')
                        s.append(nxt)
                    i += 2
                    col += 2
                elif source[i] == '{':
                    end = _interpolation_end(source, i, line, col)
                    inner = source[i + 1:end]
                    if not inner.strip():
                        raise LexerError("empty {} in text; write \\{ for a brace", line, col)
                    parts.append(''.join(s))
                    s = []
                    parts.append(tokenize(inner, line)[:-1])
                    col += end + 1 - i
                    i = end + 1
                elif source[i] == '\n':
                    raise LexerError("unterminated text", line, start_col)
                else:
                    s.append(source[i])
                    i += 1
                    col += 1
            if i >= len(source):
                raise LexerError("unterminated text", line, start_col)
            i += 1  # closing quote
            col += 1
            if not parts:
                tokens.append(Token(TT.STRING, ''.join(s), line, start_col))
                continue
            # "a{x}b" is ("a" + (x) + "b"): + with text on the left writes x as text.
            parts.append(''.join(s))
            tokens.append(Token(TT.LPAREN, '(', line, start_col))
            for k, part in enumerate(parts):
                if isinstance(part, str):
                    if part or k == 0:
                        if k:
                            tokens.append(Token(TT.PLUS, '+', line, start_col))
                        tokens.append(Token(TT.STRING, part, line, start_col))
                else:
                    tokens.append(Token(TT.PLUS, '+', line, start_col))
                    tokens.append(Token(TT.LPAREN, '(', line, start_col))
                    tokens.extend(part)
                    tokens.append(Token(TT.RPAREN, ')', line, start_col))
            tokens.append(Token(TT.RPAREN, ')', line, start_col))
            continue

        if ch.isascii() and ch.isalnum():
            raise _latin_error(ch, line, col)

        # Devanagari digit literals (०-९)
        if '\u0966' <= ch <= '\u096F':
            start_col = col
            num = []
            while i < len(source) and '\u0966' <= source[i] <= '\u096F':
                num.append(str(ord(source[i]) - 0x0966))
                i += 1
                col += 1
            # ३.१४ — a decimal: digits on both sides of the point
            if (i + 1 < len(source) and source[i] == '.' and '\u0966' <= source[i + 1] <= '\u096F'):
                num.append('.')
                i += 1
                col += 1
                while i < len(source) and '\u0966' <= source[i] <= '\u096F':
                    num.append(str(ord(source[i]) - 0x0966))
                    i += 1
                    col += 1
                tokens.append(Token(TT.DECIMAL, ''.join(num), line, start_col))
                continue
            tokens.append(Token(TT.INT, ''.join(num), line, start_col))
            continue

        # Identifiers and keywords
        if _is_ident_start(ch):
            start_col = col
            ident = []
            while i < len(source) and _is_ident_char(source[i]):
                ident.append(source[i])
                i += 1
                col += 1
            word = ''.join(ident)
            tt = KEYWORDS.get(word, TT.IDENT)
            tokens.append(Token(tt, word, line, start_col))
            continue

        # Two-character operators
        if ch == '=' and i + 1 < len(source) and source[i + 1] == '=':
            tokens.append(Token(TT.EQ, '==', line, col))
            i += 2
            col += 2
            continue
        if ch == '!' and i + 1 < len(source) and source[i + 1] == '=':
            tokens.append(Token(TT.NEQ, '!=', line, col))
            i += 2
            col += 2
            continue
        if ch == '<' and i + 1 < len(source) and source[i + 1] == '=':
            tokens.append(Token(TT.LTE, '<=', line, col))
            i += 2
            col += 2
            continue
        if ch == '>' and i + 1 < len(source) and source[i + 1] == '=':
            tokens.append(Token(TT.GTE, '>=', line, col))
            i += 2
            col += 2
            continue

        # Single-character operators/symbols
        if ch in SIMPLE:
            tokens.append(Token(SIMPLE[ch], ch, line, col))
            i += 1
            col += 1
            continue

        raise LexerError(f"unexpected character '{ch}'", line, col)

    tokens.append(Token(TT.EOF, '', line, col))
    return tokens
