#!/usr/bin/env python3
"""Rewrite SansScript source written with Latin letters or digits 0-9 into the
all-Devanagari form the language requires.

Usage: devanagarify.py FILE...      (rewrites each file in place)

Outside strings and comments: digits become ०-९, the old pragmas become
#!कठोरम् and #!सन्धिः, and each Latin part of a name is replaced from NAMES.
A name with a Latin part that NAMES does not know, or a new name that is
already used in the file, stops the tool without writing anything.
"""

import re
import sys

DIGITS = str.maketrans('0123456789', '०१२३४५६७८९')

PRAGMAS = {'strict': 'कठोरम्', 'sandhi': 'सन्धिः'}

# Latin parts of names, as used by the self-hosted compiler and the library.
NAMES = {
    'ADD': 'योग', 'ADHIKAM': 'अधिकम्', 'ADHIKASAMAM': 'अधिकसमम्', 'ANIYATAAM': 'आनीयताम्',
    'ANUVARTYATAAM': 'अनुवर्त्यताम्', 'ANYATHA': 'अन्यथा', 'APANAYATU': 'अपनयतु',
    'APPEND': 'जोड़', 'ARGV': 'तर्क', 'ASSIGN': 'निर्धारण', 'AT': 'कारकचिह्न',
    'ATHAVA': 'अथवा', 'BEGIN': 'आरम्भ', 'BHAKTAM': 'भक्तम्', 'BHAVATU': 'भवतु',
    'BINOP': 'द्विक्रिया', 'BOOL': 'सत्यता', 'BREAK': 'विराम', 'BYTE': 'बाइट',
    'BYTES': 'बाइट्स', 'CALL': 'आह्वान', 'CAPTURE': 'ग्रहण', 'CHA': 'च', 'CHAR': 'वर्ण',
    'CHARCODE': 'वर्णाङ्क', 'COLON': 'द्विबिन्दु', 'COMMA': 'अल्पविराम',
    'CONTINUE': 'अनुवर्तन', 'DANDA': 'दण्ड', 'DDANDA': 'द्विदण्ड', 'DECL': 'घोषणा',
    'DEVA': 'देव', 'DIGITS': 'अङ्क', 'DIV': 'भाग', 'DUP': 'द्विगुण', 'E': 'ए',
    'END': 'अन्त', 'EOF': 'समाप्ति', 'EQ': 'सम', 'ERROR': 'त्रुटि', 'EXIT': 'निर्गम',
    'EXPRSTMT': 'व्यञ्जककथन', 'FALSE': 'असत्य', 'FILE': 'सञ्चिका',
    'FILEREAD': 'सञ्चिकापठन', 'FOREACH': 'प्रत्येक', 'FORM': 'रूप',
    'FROMCHARCODE': 'अङ्कवर्ण', 'FUNC': 'क्रिया', 'FUNCDEF': 'क्रियापरिभाषा',
    'GET': 'प्राप्ति', 'GLOBAL': 'वैश्विक', 'GT': 'अधिक', 'GTE': 'अधिकसम',
    'GUNITAM': 'गुणितम्', 'HALT': 'स्थगन', 'IDENT': 'नाम', 'IF': 'यदि', 'IMPORT': 'आयात',
    'INDEX': 'सूचकाङ्क', 'INT': 'पूर्णाङ्क', 'ITER': 'आवृत्त', 'ITI': 'इति', 'JMP': 'कूद',
    'KRIYA': 'क्रिया', 'LARROW': 'वामबाण', 'LBRACE': 'वामपुष्पकोष्ठ',
    'LBRACKET': 'वामवर्गकोष्ठ', 'LEN': 'दीर्घता', 'LIST': 'सूची', 'LIT': 'स्थिर',
    'LOAD': 'पठ', 'LOCAL': 'स्थानीय', 'LOOP': 'आवृत्ति', 'LPAREN': 'वामकोष्ठ',
    'LT': 'न्यून', 'LTE': 'न्यूनसम', 'MAAN': 'मान', 'MAKE': 'रचना', 'MAP': 'कोश',
    'MINUS': 'ऋण', 'MOD': 'शेष', 'MUDRYATAAM': 'मुद्र्यताम्', 'MUL': 'गुणन', 'NA': 'न',
    'NEG': 'ऋणात्मक', 'NEQ': 'विषम', 'NEW': 'नव', 'NIRGAMYATAAM': 'निर्गम्यताम्',
    'NONE': 'रिक्त', 'NOT': 'नहि', 'NYUNAM': 'न्यूनम्', 'NYUNASAMAM': 'न्यूनसमम्',
    'OF': 'का', 'PATHYATAAM': 'पठ्यताम्', 'PERCENT': 'प्रतिशत', 'PLUS': 'धन',
    'POP': 'निष्कास', 'PRAGMA': 'निर्देश', 'PRATIDADAATU': 'प्रतिददातु',
    'PRATYEKAM': 'प्रत्येकम्', 'PRAYATNAH': 'प्रयत्नः', 'PRINT': 'मुद्रण', 'PROP': 'गुण',
    'PUSH': 'स्थापन', 'RBRACE': 'दक्षिणपुष्पकोष्ठ', 'RBRACKET': 'दक्षिणवर्गकोष्ठ',
    'READ': 'पठन', 'REMOVE': 'अपनयन', 'RETURN': 'प्रत्यर्पण', 'RPAREN': 'दक्षिणकोष्ठ',
    'SAMAM': 'समम्', 'SAMASA': 'समास', 'SANCHIKA': 'सञ्चिका', 'SANDHI': 'सन्धि',
    'SELF': 'स्व', 'SET': 'स्थापय', 'SHESHAM': 'शेषम्', 'SLASH': 'तिर्यक्',
    'SMALL': 'लघु', 'SPLIT': 'विभाजन', 'STAR': 'तारक', 'STORE': 'संग्रह', 'STR': 'पाठ',
    'SUB': 'व्यवकलन', 'SYA': 'स्य', 'TARHI': 'तर्हि', 'TO': 'प्रति', 'TRUE': 'सत्य',
    'TRY': 'प्रयत्न', 'TYPE': 'प्रकार', 'UNARYOP': 'एकक्रिया', 'UNITAM': 'ऊनितम्',
    'VA': 'वा', 'VERB': 'धातु', 'VIBHAJYATAAM': 'विभज्यताम्', 'VIBHAKTI': 'विभक्ति',
    'VIPHALE': 'विफले', 'VIRAMYATAAM': 'विरम्यताम्', 'VISHAMAM': 'विषमम्',
    'WHILE': 'यावत्', 'WRITE': 'लेखन', 'YAAVAT': 'यावत्', 'YADI': 'यदि',
    'YOJAYATU': 'योजयतु', 'YOJITAM': 'योजितम्',
    'i': 'इ', 'j': 'ज', 'x': 'य', 'i32': 'स३२', 'i64': 'स६४', 'u16': 'अ१६', 'sanb': 'संब',
}

WORD = re.compile(r'[ऀ-ॿ‍_A-Za-z0-9]+')
LATIN_PART = re.compile(r'[A-Za-z][A-Za-z0-9]*')


class Unknown(Exception):
    pass


def new_name(word):
    def part(m):
        p = m.group()
        if p not in NAMES:
            raise Unknown(f"no Devanagari name for '{p}' in '{word}'")
        return NAMES[p]
    return LATIN_PART.sub(part, word).translate(DIGITS)


def code_spans(src):
    """(is_code, text) pieces of src: strings, comments and pragmas are not code."""
    i, n, start = 0, len(src), 0
    out = []
    while i < n:
        ch = src[i]
        end = None
        if ch == '"':
            j = i + 1
            while j < n and src[j] != '"':
                j += 2 if src[j] == '\\' else 1
            end = j + 1
        elif ch == '#':
            j = src.find('\n', i)
            end = n if j == -1 else j
        elif src.startswith('{-', i):
            depth, j = 1, i + 2
            while j < n and depth:
                if src.startswith('{-', j):
                    depth, j = depth + 1, j + 2
                elif src.startswith('-}', j):
                    depth, j = depth - 1, j + 2
                else:
                    j += 1
            end = j
        if end is None:
            i += 1
            continue
        out.append((True, src[start:i]))
        out.append((False, src[i:end]))
        i = start = end
    out.append((True, src[start:]))
    return out


def convert(src):
    words = set(WORD.findall(src))
    renamed = {}
    pieces = []
    for is_code, text in code_spans(src):
        if not is_code:
            m = re.match(r'#!\s*(\w+)\s*$', text)
            if m and m.group(1) in PRAGMAS:
                text = '#!' + PRAGMAS[m.group(1)]
            pieces.append(text)
            continue

        def word(m):
            w = m.group()
            if w[0].isdigit():
                return w.translate(DIGITS)
            if not re.search(r'[A-Za-z0-9]', w):
                return w
            nw = new_name(w)
            if nw in words:
                raise Unknown(f"'{w}' would become '{nw}', which the file already uses")
            if renamed.setdefault(nw, w) != w:
                raise Unknown(f"'{w}' and '{renamed[nw]}' would both become '{nw}'")
            return nw
        pieces.append(WORD.sub(word, text))
    return ''.join(pieces)


def main(paths):
    if not paths:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    results = {}
    for path in paths:
        with open(path, encoding='utf-8') as f:
            src = f.read()
        try:
            results[path] = (src, convert(src))
        except Unknown as e:
            print(f"{path}: {e}", file=sys.stderr)
            return 1
    for path, (src, out) in results.items():
        if out != src:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(out)
            print(f"rewrote {path}")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
