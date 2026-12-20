"""SansScript built-in functions and property dispatch."""


class SansList:
    """Runtime list wrapper."""
    def __init__(self, elements=None):
        self.elements = list(elements) if elements else []

    def __repr__(self):
        return f"[{', '.join(repr(e) for e in self.elements)}]"

    def __len__(self):
        return len(self.elements)

    def __iter__(self):
        return iter(self.elements)


def builtin_print(value):
    if isinstance(value, bool):
        print("सत्य" if value else "असत्य")
    elif isinstance(value, SansList):
        print(format_value(value))
    else:
        print(value)


def format_value(value):
    if isinstance(value, bool):
        return "सत्य" if value else "असत्य"
    if isinstance(value, SansList):
        inner = ', '.join(format_value(e) for e in value.elements)
        return f"[{inner}]"
    return str(value)


# ── Property dispatch for स्य ──

PROP_DISPATCH = {}


def _str_props():
    return {
        'दीर्घता': lambda s: len(s),
        'उपपाठः': lambda s, start, end: s[start:end],
        'अन्वेषय': lambda s, sub: s.find(sub),
        'वर्णाङ्कः': lambda s: ord(s[0]) if s else 0,
        'पाठरूपम्': lambda s: s,  # already a string
    }


def _int_props():
    return {
        'पाठरूपम्': lambda n: str(n),
    }


def _list_props():
    return {
        'दीर्घता': lambda lst: len(lst.elements),
    }


def prop_get(obj, prop_name, args=None):
    """Dispatch property access: obj स्य prop or obj स्य prop(args)."""
    if isinstance(obj, str):
        props = _str_props()
    elif isinstance(obj, int) and not isinstance(obj, bool):
        props = _int_props()
    elif isinstance(obj, SansList):
        props = _list_props()
    else:
        raise RuntimeError(f"Cannot access property '{prop_name}' on {type(obj).__name__}")

    if prop_name not in props:
        raise RuntimeError(f"Unknown property '{prop_name}' for {type(obj).__name__}")

    fn = props[prop_name]
    if args is not None:
        return fn(obj, *args)
    return fn(obj)


def builtin_split(string, delimiter):
    parts = string.split(delimiter)
    return SansList(parts)


def builtin_file_read(path):
    with open(path, 'r', encoding='utf-8') as f:
        return f.read()


def builtin_int_to_str(n):
    return str(n)


def builtin_str_to_int(s):
    return int(s)


def builtin_charcode(s):
    return ord(s[0]) if s else 0


def builtin_fromcharcode(n):
    return chr(n)


# ── New builtins for self-hosting compiler ──

import sys

def _builtin_file_write(path, data):
    """Write string data to file. If data is a list of ints, write as raw bytes."""
    if isinstance(data, SansList):
        with open(path, 'wb') as f:
            f.write(bytes(int(x) & 0xFF for x in data.elements))
    else:
        with open(path, 'w', encoding='utf-8') as f:
            f.write(str(data))
    return 0


def _builtin_fromcharcode(n):
    """Build single-character string from Unicode codepoint."""
    return chr(int(n))


def _builtin_charcode(s):
    """Get Unicode codepoint of first character."""
    return ord(s[0]) if s else 0


def _builtin_type_of(v):
    """Return type name as string."""
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, int):
        return "int"
    if isinstance(v, str):
        return "str"
    if isinstance(v, SansList):
        return "list"
    return "unknown"


def _builtin_str_byte(s, i):
    """Get byte value at byte index i in UTF-8 encoded string."""
    b = s.encode('utf-8')
    if i < 0 or i >= len(b):
        return -1
    return b[i]


def _builtin_str_byte_len(s):
    """Get byte length of string in UTF-8."""
    return len(s.encode('utf-8'))


def _builtin_bytes_to_str(lst):
    """Build string from list of byte values."""
    return bytes(int(x) & 0xFF for x in lst.elements).decode('utf-8', errors='replace')


def _builtin_argv():
    """Return command-line arguments as a list (excluding interpreter/script args)."""
    # sys.argv[0] is sans.py, sys.argv[1] is the .sans file
    # Return args starting from index 2
    return SansList(sys.argv[2:] if len(sys.argv) > 2 else [])


def _builtin_str_to_int(s):
    """Convert string to integer."""
    return int(s)


def _builtin_int_to_str(n):
    """Convert integer to string."""
    return str(int(n))


def _builtin_error(msg):
    """Print error message to stderr and exit."""
    print(str(msg), file=sys.stderr)
    sys.exit(1)
    return 0


def _builtin_str_char(s, i):
    """Get the i-th Unicode character of string as a single-char string."""
    if i < 0 or i >= len(s):
        return ""
    return s[i]


# ── Panini grammar builtins ──

try:
    from panini_bridge import (
        extract_vibhakti, forward_sandhi, recognize_verb_form,
        PANINI_AVAILABLE as _panini_ok
    )
except ImportError:
    _panini_ok = False

def _builtin_vibhakti(word):
    """Extract vibhakti (case suffix) from a word. Returns [stem, vibhakti_name]."""
    if not _panini_ok:
        return SansList([word, ""])
    result = extract_vibhakti(word)
    return SansList([result.stem, result.vibhakti])

def _builtin_sandhi(word1, word2):
    """Apply forward sandhi to combine two words."""
    if not _panini_ok:
        return str(word1) + str(word2)
    return forward_sandhi(str(word1), str(word2))

def _builtin_verb_form(word):
    """Recognize a conjugated verb form. Returns [lemma, lakara] or empty list."""
    if not _panini_ok:
        return SansList([])
    result = recognize_verb_form(str(word))
    if result is None:
        return SansList([])
    return SansList([result.get('lemma', ''), result.get('lakara', '')])

_COMPOUNDS = {
    'राजपुत्रः': ('राज', 'पुत्र', 'तत्पुरुष'),
    'महात्मा': ('महा', 'आत्मा', 'कर्मधारय'),
    'विद्यालयः': ('विद्या', 'आलय', 'तत्पुरुष'),
    'देवालयः': ('देव', 'आलय', 'तत्पुरुष'),
    'सूर्योदयः': ('सूर्य', 'उदय', 'तत्पुरुष'),
    'नीलकमलम्': ('नील', 'कमल', 'कर्मधारय'),
}

def _builtin_samasa(word):
    """Look up a known compound; mirrors the VM's OP_SAMASA table. Returns [left, right, type] or empty."""
    parts = _COMPOUNDS.get(word) if isinstance(word, str) else None
    return SansList(list(parts) if parts else [])


# ── Builtin dispatch table ──
# These are called by name from the interpreter's _eval_call

BUILTINS = {
    'सञ्चिका_पढ़': builtin_file_read,           # file_read(path)
    'सञ्चिका_लिख': _builtin_file_write,      # file_write(path, data)
    'अंकवर्ण': _builtin_fromcharcode,          # chr(n)
    'वर्णाङ्क': _builtin_charcode,             # ord(s)
    'प्रकार': _builtin_type_of,                # type_of(v)
    'बाइट_मान': _builtin_str_byte,             # str_byte(s, i)
    'बाइट_दीर्घता': _builtin_str_byte_len,     # str_byte_len(s)
    'बाइट_पाठ': _builtin_bytes_to_str,         # bytes_to_str(list)
    'तर्काः': _builtin_argv,                    # argv()
    'पाठ_अभि': _builtin_int_to_str,           # int_to_str(n)
    'अभि_पाठ': _builtin_str_to_int,           # str_to_int(s)
    'त्रुटि': _builtin_error,                   # error(msg)
    'वर्ण': _builtin_str_char,                  # str_char(s, i)
    # Panini grammar builtins
    'विभक्ति': _builtin_vibhakti,              # vibhakti(word) → [stem, case]
    'सन्धि': _builtin_sandhi,                  # sandhi(w1, w2) → combined
    'क्रियारूप': _builtin_verb_form,            # verb_form(word) → [lemma, lakara]
    'समास': _builtin_samasa,                    # samasa(word) → [left, right, type]
}
