#!/usr/bin/env python3
"""Format SansScript source: 4-space block indentation (one level more for a line that
continues an open ( [ {), one space between words, a space before । and ॥, no trailing
spaces, at most one blank line in a row.

Usage: fmt.py [--check] FILE...
  default   rewrite each file in place
  --check   change nothing; list the files that are not formatted and exit 1

Comments and the text inside strings are kept exactly as written.
"""

import sys

PRINT_WORDS = ('मुद्र्यताम्', 'मुद्र्यते')   # "<expr> इति मुद्र्यताम्" is a print, not a block end
INDENT = '    '


def is_word_char(ch):
    if ch in '।॥':
        return False
    return ch.isalnum() or ch == '_' or 0x0900 <= ord(ch) <= 0x097F or ch == '‍'


def split_code(line, in_comment):
    """Pieces of a line as (kind, text): 'code', 'str' or 'comment'; and whether a
    {- comment is still open at the end of the line."""
    pieces = []
    i, n = 0, len(line)
    buf = ''

    def flush():
        nonlocal buf
        if buf:
            pieces.append(('code', buf))
            buf = ''

    while i < n:
        if in_comment:
            depth_end = line.find('-}', i)
            start = line.find('{-', i)
            if start != -1 and (depth_end == -1 or start < depth_end):
                in_comment += 1
                j = start + 2
            elif depth_end != -1:
                in_comment -= 1
                j = depth_end + 2
            else:
                j = n
            pieces.append(('comment', line[i:j]))
            i = j
            continue
        ch = line[i]
        if ch == '#':
            flush()
            pieces.append(('comment', line[i:]))
            break
        if line.startswith('{-', i):
            flush()
            in_comment = 1
            pieces.append(('comment', '{-'))
            i += 2
            continue
        if ch == '"':
            flush()
            j = i + 1
            while j < n and line[j] != '"':
                j += 2 if line[j] == '\\' else 1
            pieces.append(('str', line[i:j + 1]))
            i = j + 1
            continue
        buf += ch
        i += 1
    flush()
    return pieces, in_comment


def words(code):
    """Words of a code piece (identifiers and keywords)."""
    out, cur = [], ''
    for ch in code:
        if is_word_char(ch):
            cur += ch
        else:
            if cur:
                out.append(cur)
            cur = ''
            if not ch.isspace():
                out.append(ch)
    if cur:
        out.append(cur)
    return out


def tidy(code):
    """One space between words, a space before । and ॥."""
    out = ''
    for ch in code:
        if ch in ' \t':
            if not out.endswith(' '):
                out += ' '
            continue
        if ch in '।॥' and not out.endswith(' '):
            out += ' '
        out += ch
    return out


def block_change(pieces):
    """(closes at the start of the line, net depth change) for a line's code."""
    toks = []
    for kind, text in pieces:
        if kind == 'code':
            toks.extend(words(text))
        elif kind == 'str':
            toks.append('"')
    leading = 0
    change = 0
    seen_other = False
    for k, t in enumerate(toks):
        if t == '॥':
            change += 1
            seen_other = True
        elif t == 'इति' and (k + 1 >= len(toks) or toks[k + 1] not in PRINT_WORDS):
            change -= 1
            if not seen_other:
                leading += 1
        elif t != '।':
            seen_other = True
    return leading, change


def bracket_change(pieces):
    """How many more ( [ { the line's code opens than it closes."""
    n = 0
    for kind, text in pieces:
        if kind == 'code':
            n += sum(text.count(c) for c in '([{') - sum(text.count(c) for c in ')]}')
    return n


def format_source(text):
    out = []
    depth = 0
    open_brackets = 0   # a line that starts inside ( [ { continues the one before: one level more
    in_comment = 0
    blank = 0
    for raw in text.split('\n'):
        line = raw.rstrip()
        if in_comment:
            pieces, in_comment = split_code(line, in_comment)
            out.append(line)
            blank = 0
            continue
        if not line.strip():
            blank += 1
            if blank == 1 and out:
                out.append('')
            continue
        blank = 0
        pieces, in_comment = split_code(line.strip(), 0)
        leading, change = block_change(pieces)
        body = ''
        for kind, piece in pieces:
            if kind == 'code':
                piece = tidy(piece)
                if body.endswith(' ') and piece.startswith(' '):
                    piece = piece[1:]
            elif body and not body.endswith(' ') and kind == 'comment' and piece.startswith('#'):
                body += ' '
            body += piece
        level = max(depth - leading, 0) + (1 if open_brackets > 0 else 0)
        out.append(INDENT * level + body.strip())
        depth = max(depth + change, 0)
        open_brackets = max(open_brackets + bracket_change(pieces), 0)
    while out and out[-1] == '':
        out.pop()
    return '\n'.join(out) + '\n'


def main(argv):
    check = '--check' in argv
    files = [a for a in argv if a != '--check']
    if not files:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    bad = []
    for path in files:
        with open(path, encoding='utf-8') as f:
            text = f.read()
        formatted = format_source(text)
        if formatted != text:
            if check:
                bad.append(path)
            else:
                with open(path, 'w', encoding='utf-8') as f:
                    f.write(formatted)
    for path in bad:
        print(f"not formatted: {path}")
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
