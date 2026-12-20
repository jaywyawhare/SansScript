"""SansScript runtime values, built-in functions and properties for the interpreter.

Every rule here has a twin in the C VM (vm/vm.c, vm/panini.c); the conformance
suite runs both and compares their output and error messages.
"""

import math
import sys

from panini_bridge import forward_sandhi

INT_MIN, INT_MAX = -(1 << 63), (1 << 63) - 1


def located(file, line, msg):
    """'[file: ]line N: msg', the one form every toolchain reports a located error in."""
    return f"{file + ': ' if file else ''}line {line}: {msg}"


class SansError(Exception):
    """A runtime error. `value` is what a विफले handler receives: the message
    text, or whatever was passed to त्रुटि(). The innermost statement running
    when it is raised stamps its line and file on it."""

    def __init__(self, msg, value=None):
        super().__init__(msg)
        self.msg = msg
        self.value = msg if value is None else value
        self.line = None
        self.file = ''

    def __str__(self):
        return located(self.file, self.line, self.msg) if self.line else self.msg


class SansList:
    def __init__(self, elements=None):
        self.elements = list(elements) if elements else []


class SansMap:
    """Keys are पूर्णाङ्कः or पाठः, kept in insertion order."""

    def __init__(self, entries=None):
        self.entries = dict(entries) if entries else {}
        self._keys = None   # key order, rebuilt after a key is added or removed

    def get(self, k):
        if need_key(k) not in self.entries:
            raise missing_key(k)
        return self.entries[k]

    def set(self, k, v):
        if need_key(k) not in self.entries:
            self._keys = None
        self.entries[k] = v

    def remove(self, k):
        self.get(k)
        del self.entries[k]
        self._keys = None

    def key_at(self, i):
        if self._keys is None:
            self._keys = list(self.entries)
        return self._keys[i]


def need_key(v):
    if not (is_int(v) or isinstance(v, str)):
        raise SansError("map keys must be int or text")
    return v


def missing_key(k):
    return SansError(f"key '{format_value(k)}' not found")


class SansFunction:
    def __init__(self, name, params, body, env):
        self.name = name
        self.params = params
        self.body = body
        self.env = env


ENGLISH_TYPE = {'पूर्णाङ्कः': 'int', 'दशमलवः': 'decimal', 'पाठः': 'text', 'सत्यता': 'bool', 'सूची': 'list',
                'कोशः': 'map', 'क्रिया': 'function', 'शून्यम्': 'nothing'}


def kind(v):
    """English name of v's type, as error messages give it."""
    return ENGLISH_TYPE[type_name(v)]


def type_name(v):
    if isinstance(v, bool):
        return 'सत्यता'
    if isinstance(v, int):
        return 'पूर्णाङ्कः'
    if isinstance(v, float):
        return 'दशमलवः'
    if isinstance(v, str):
        return 'पाठः'
    if isinstance(v, SansList):
        return 'सूची'
    if isinstance(v, SansMap):
        return 'कोशः'
    if isinstance(v, SansFunction):
        return 'क्रिया'
    return 'शून्यम्'


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def is_dec(v):
    return isinstance(v, float)


def checked_dec(x):
    """A decimal result; infinities and NaN are errors, as integer overflow is."""
    if not math.isfinite(x):
        raise SansError("decimal overflow")
    return x


def format_decimal(x):
    """The fewest digits that read back as x: plainly written when the exponent is
    -4 to 15 (with at least one digit after the point), else as d.ddde±NN (vm.c: buf_dec)."""
    for p in range(1, 18):
        sci = f'{x:.{p - 1}e}'
        if float(sci) == x:
            break
    exp = int(sci[sci.index('e') + 1:])
    if -4 <= exp < 16:
        return f'{x:.{max(p - 1 - exp, 1)}f}'
    return sci


def parse_decimal(s):
    """A decimal from ASCII or Devanagari digits: [-]digits[.digits], else None."""
    t = ''.join(chr(ord(c) - ord('०') + ord('0')) if '०' <= c <= '९' else c for c in s)
    body = t.removeprefix('-')
    whole, _, frac = body.partition('.')
    if not whole.isdigit() or not whole.isascii() or ('.' in body and not (frac.isdigit() and frac.isascii())):
        return None
    x = float(t)
    return x if math.isfinite(x) else None


def type_error2(op, a, b):
    return SansError(f"'{op}' cannot take {kind(a)} and {kind(b)}")


def type_error1(op, a):
    return SansError(f"'{op}' cannot take {kind(a)}")


def range_error(i):
    return SansError(f"index {i} out of range")


def arity_error(name, want, got):
    return SansError(arity_message(name, want, got))


def arity_message(name, want, got):
    return f"'{name}' takes {want} argument{'' if want == 1 else 's'}, got {got}"


def checked(n):
    if n < INT_MIN or n > INT_MAX:
        raise SansError("integer overflow")
    return n


def need_int(op, v):
    if not is_int(v):
        raise type_error1(op, v)
    return v


def need_index(v):
    if not is_int(v):
        raise SansError("index must be an int")
    return v


def need_str(op, v):
    if not isinstance(v, str):
        raise type_error1(op, v)
    return v


# ── Text form ──

DEVA_DIGITS = str.maketrans('0123456789', '०१२३४५६७८९')


class Output:
    deva_digits = False


def format_value(v, depth=0):
    if isinstance(v, bool):
        return 'सत्य' if v else 'असत्य'
    if isinstance(v, int):
        return str(v).translate(DEVA_DIGITS) if Output.deva_digits else str(v)
    if isinstance(v, float):
        text = format_decimal(v)
        return text.translate(DEVA_DIGITS) if Output.deva_digits else text
    if isinstance(v, str):
        return v
    if isinstance(v, SansList):
        if depth > 64:
            return '[...]'
        return '[' + ', '.join(format_value(e, depth + 1) for e in v.elements) + ']'
    if isinstance(v, SansMap):
        if depth > 64:
            return '{...}'
        return '{' + ', '.join(f'{format_value(k, depth + 1)}: {format_value(x, depth + 1)}'
                               for k, x in v.entries.items()) + '}'
    if isinstance(v, SansFunction):
        return f'<क्रिया {v.name}>'
    return 'शून्यम्'


def values_equal(a, b):
    if type_name(a) != type_name(b):
        return False
    if isinstance(a, SansList):
        return a is b or (len(a.elements) == len(b.elements) and
                          all(values_equal(x, y) for x, y in zip(a.elements, b.elements)))
    if isinstance(a, SansMap):
        return a is b or (len(a.entries) == len(b.entries) and
                          all(k in b.entries and values_equal(x, b.entries[k]) for k, x in a.entries.items()))
    if isinstance(a, SansFunction):
        return a is b
    return a == b


def parse_int(s):
    """Integer from ASCII or Devanagari digits with an optional leading '-', else None."""
    body = s[1:] if s.startswith('-') else s
    if not body:
        return None
    digits = []
    for ch in body:
        if '0' <= ch <= '9':
            digits.append(ch)
        elif '०' <= ch <= '९':
            digits.append(chr(ord(ch) - ord('०') + ord('0')))
        else:
            return None
    n = int(''.join(digits)) * (-1 if s.startswith('-') else 1)
    return n if INT_MIN <= n <= INT_MAX else None


# ── Devanagari grammar tables (twins of vm/panini.c) ──

VIBHAKTI_SUFFIXES = [
    ('ेन', 'तृतीया'), ('ना', 'तृतीया'), ('ाय', 'चतुर्थी'), ('ात्', 'पञ्चमी'),
    ('स्य', 'षष्ठी'), ('ः', 'प्रथमा'), ('म्', 'द्वितीया'), ('े', 'सप्तमी'), ('ि', 'सप्तमी'),
]

VERB_FORMS = {
    'भवति': ('भू', 'लट्'), 'भवतः': ('भू', 'लट्'), 'भवन्ति': ('भू', 'लट्'),
    'गच्छति': ('गम्', 'लट्'), 'पठति': ('पठ्', 'लट्'), 'करोति': ('कृ', 'लट्'),
    'ददाति': ('दा', 'लट्'), 'नयति': ('नी', 'लट्'), 'वदति': ('वद्', 'लट्'),
    'लिखति': ('लिख्', 'लट्'), 'पश्यति': ('दृश्', 'लट्'),
}

COMPOUNDS = {
    'राजपुत्रः': ('राज', 'पुत्र', 'तत्पुरुष'),
    'महात्मा': ('महा', 'आत्मा', 'कर्मधारय'),
    'विद्यालयः': ('विद्या', 'आलय', 'तत्पुरुष'),
    'देवालयः': ('देव', 'आलय', 'तत्पुरुष'),
    'सूर्योदयः': ('सूर्य', 'उदय', 'तत्पुरुष'),
    'नीलकमलम्': ('नील', 'कमल', 'कर्मधारय'),
}


def split_vibhakti(word):
    """(stem, vibhakti name); the name is '' when no case ending is recognised."""
    for suffix, name in VIBHAKTI_SUFFIXES:
        if word.endswith(suffix) and len(word) > len(suffix):
            return word[:-len(suffix)], name
    return word, ''


def _is_combining(cp):
    return (0x0900 <= cp <= 0x0903 or 0x093A <= cp <= 0x093C or 0x093E <= cp <= 0x094F or
            0x0951 <= cp <= 0x0957 or 0x0962 <= cp <= 0x0963 or cp in (0x200C, 0x200D))


def aksharas(s):
    """Written syllables: a new one starts at every code point except a combining
    sign or a consonant after a virāma."""
    out = []
    prev = 0
    for ch in s:
        cp = ord(ch)
        joins = _is_combining(cp) or (prev == 0x094D and (0x0915 <= cp <= 0x0939 or 0x0958 <= cp <= 0x095F))
        if joins and out:
            out[-1] += ch
        else:
            out.append(ch)
        prev = cp
    return out


# ── Properties (obj स्य name) ──

def _sorted(prop, items):
    """Ascending copy of a list of all पूर्णाङ्कः or all पाठः."""
    if items:
        first = items[0]
        kind = (is_int if is_int(first) else is_dec if is_dec(first)
                else (lambda v: isinstance(v, str)) if isinstance(first, str) else None)
        for v in items:
            if kind is None or not kind(v):
                raise type_error1(prop, v)
    return sorted(items)


WHITESPACE = ' \t\n\r'


def prop_get(obj, prop, args):
    argc = len(args)

    def arity(n):
        if argc != n:
            raise arity_error(prop, n, argc)

    if prop == 'पाठरूपम्':
        arity(0)
        return format_value(obj)
    if prop == 'दीर्घता' and isinstance(obj, (str, SansList, SansMap)):
        arity(0)
        return len(obj.entries) if isinstance(obj, SansMap) else len(obj) if isinstance(obj, str) else len(obj.elements)
    if prop == 'प्राप्य' and isinstance(obj, (SansMap, SansList)):
        arity(2)
        if isinstance(obj, SansMap):
            return obj.entries.get(need_key(args[0]), args[1])
        i = need_index(args[0])
        return obj.elements[i] if 0 <= i < len(obj.elements) else args[1]
    if isinstance(obj, SansMap):
        if prop == 'कुञ्जिकाः':
            arity(0)
            return SansList(obj.entries.keys())
        if prop == 'मूल्यानि':
            arity(0)
            return SansList(obj.entries.values())
        if prop == 'अस्ति':
            arity(1)
            return need_key(args[0]) in obj.entries
    if isinstance(obj, SansList):
        items = obj.elements
        if prop == 'अस्ति':
            arity(1)
            return any(values_equal(v, args[0]) for v in items)
        if prop == 'अन्वेषय':
            arity(1)
            return next((i for i, v in enumerate(items) if values_equal(v, args[0])), -1)
        if prop == 'संयोजय':
            arity(1)
            return need_str(prop, args[0]).join(format_value(v) for v in items)
        if prop == 'क्रमितम्':
            arity(0)
            return SansList(_sorted(prop, items))
        if prop == 'विपरीतम्':
            arity(0)
            return SansList(reversed(items))
        if prop == 'उपसूची':
            arity(2)
            a, b = need_index(args[0]), need_index(args[1])
            if a < 0 or a > len(items):
                raise range_error(a)
            if b < a or b > len(items):
                raise range_error(b)
            return SansList(items[a:b])
    if isinstance(obj, str):
        if prop == 'अस्ति':
            arity(1)
            return need_str(prop, args[0]) in obj
        if prop == 'प्रतिस्थापय':
            arity(2)
            old, new = need_str(prop, args[0]), need_str(prop, args[1])
            if not old:
                raise SansError("'प्रतिस्थापय' cannot replace empty text")
            return obj.replace(old, new)
        if prop == 'विभाजय':
            arity(1)
            return _split(obj, args[0], prop)
        if prop == 'रिक्तहीनम्':
            arity(0)
            return obj.strip(WHITESPACE)
        if prop == 'आरभते':
            arity(1)
            return obj.startswith(need_str(prop, args[0]))
        if prop == 'समाप्यते':
            arity(1)
            return obj.endswith(need_str(prop, args[0]))
        if prop == 'उपपाठः':
            if argc != 2:
                raise arity_error(prop, 2, argc)
            a, b = need_index(args[0]), need_index(args[1])
            if a < 0 or a > len(obj):
                raise range_error(a)
            if b < a or b > len(obj):
                raise range_error(b)
            return obj[a:b]
        if prop == 'अन्वेषय':
            if argc != 1:
                raise arity_error(prop, 1, argc)
            return obj.find(need_str(prop, args[0]))
        if prop == 'वर्णाङ्कः':
            if argc != 0:
                raise arity_error(prop, 0, argc)
            if not obj:
                raise range_error(0)
            return ord(obj[0])
        if prop == 'अक्षराणि':
            if argc != 0:
                raise arity_error(prop, 0, argc)
            return SansList(aksharas(obj))
    raise SansError(f"{kind(obj)} has no property '{prop}'")


# ── Built-in functions ──

def _file_read(path):
    try:
        with open(need_str('सञ्चिका_पढ़', path), encoding='utf-8', errors='replace', newline='') as f:
            return f.read()
    except OSError:
        raise SansError(f"cannot read file: {path}")


def _file_write(path, data):
    need_str('सञ्चिका_लिख', path)
    try:
        if isinstance(data, SansList):
            with open(path, 'wb') as f:
                f.write(bytes(need_int('सञ्चिका_लिख', x) & 0xFF for x in data.elements))
        else:
            with open(path, 'w', encoding='utf-8', newline='') as f:
                f.write(format_value(data))
    except OSError:
        raise SansError(f"cannot write file: {path}")
    return 0


def _fromcharcode(n):
    cp = need_int('अंकवर्ण', n)
    if cp < 0 or cp > 0x10FFFF or 0xD800 <= cp <= 0xDFFF:
        raise SansError(f"'अंकवर्ण': invalid code point {cp}")
    return chr(cp)


def _charcode(s):
    s = need_str('वर्णाङ्क', s)
    return ord(s[0]) if s else 0


def _str_byte(s, i):
    b = need_str('बाइट_मान', s).encode('utf-8')
    i = need_index(i)
    return b[i] if 0 <= i < len(b) else -1


def _bytes_to_str(lst):
    if not isinstance(lst, SansList):
        raise type_error1('बाइट_पाठ', lst)
    return bytes(need_int('बाइट_पाठ', x) & 0xFF for x in lst.elements).decode('utf-8', errors='replace')


def _to_int(v):
    if is_int(v):
        return v
    if not isinstance(v, str):
        raise type_error1('अभि_पाठ', v)
    n = parse_int(v)
    if n is None:
        raise SansError(f"'{v}' is not an integer")
    return n


def _times(n):
    if not is_int(n):
        raise SansError(f"'वारम्' needs int, got {kind(n)}")
    return n


def _to_decimal(v):
    if is_dec(v):
        return v
    if is_int(v):
        return float(v)
    if not isinstance(v, str):
        raise type_error1('दशमलव', v)
    x = parse_decimal(v)
    if x is None:
        raise SansError(f"'{v}' is not a decimal")
    return x


def _whole(v):
    if is_int(v):
        return v
    if not is_dec(v):
        raise type_error1('पूर्णम्', v)
    return checked(int(v)) if abs(v) < 2.0 ** 64 else checked(1 << 64)


def _error(value):
    e = SansError(format_value(value), value)
    e.line = 0   # a program's own error message is printed as given, with no location
    raise e


def _str_char(s, i):
    s = need_str('वर्ण', s)
    i = need_index(i)
    return s[i] if 0 <= i < len(s) else ''


def _split(s, delim, op='विभज्यताम्'):
    s, d = need_str(op, s), need_str(op, delim)
    return SansList(list(s) if d == '' else s.split(d))


def _vibhakti(word):
    return SansList(split_vibhakti(need_str('विभक्ति', word)))


def _sandhi(a, b):
    return forward_sandhi(need_str('सन्धि', a), need_str('सन्धि', b))


def _verb_form(word):
    return SansList(VERB_FORMS.get(need_str('क्रियारूप', word), ()))


def _samasa(word):
    return SansList(COMPOUNDS.get(need_str('समास', word), ()))


BUILTINS = {
    'सञ्चिका_पढ़': _file_read,
    'सञ्चिका_लिख': _file_write,
    'अंकवर्ण': _fromcharcode,
    'वर्णाङ्क': _charcode,
    'प्रकार': lambda v: type_name(v),
    'बाइट_मान': _str_byte,
    'बाइट_दीर्घता': lambda s: len(need_str('बाइट_दीर्घता', s).encode('utf-8')),
    'बाइट_पाठ': _bytes_to_str,
    'तर्काः': lambda: SansList(sys.argv[2:]),
    'पाठ_अभि': lambda v: format_value(v),
    'अभि_पाठ': _to_int,
    'त्रुटि': _error,
    'वर्ण': _str_char,
    'विभक्ति': _vibhakti,
    'सन्धि': _sandhi,
    'क्रियारूप': _verb_form,
    'समास': _samasa,
    '__split__': _split,
    '__वारम्__': _times,
    'दशमलव': _to_decimal,
    'पूर्णम्': _whole,
}
