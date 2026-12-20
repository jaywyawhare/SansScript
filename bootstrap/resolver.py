"""SansScript static checks, run before a program is interpreted or compiled.

Reports, with the line number: unknown names (suggesting a close one), use of a
top-level name before its declaration, assignment to a constant or to a captured
name, विरम्यताम्/अनुवर्त्यताम् outside a loop, builtin calls with the wrong number of
arguments, and bad kāraka calls.

It also settles what each name means, so later stages need not:
  - kāraka-labelled arguments are put into parameter order;
  - every top-level name of an imported file is renamed to its stored name,
    '<module>·<name>' (the main program's names stay as written). A bare name
    sees only its own file's top-level names; `<module> स्य <name>` another's.
"""

from ast_nodes import *
from sans_builtins import arity_message, located

BUILTIN_ARITY = {
    'सञ्चिका_पढ़': 1, 'सञ्चिका_लिख': 2, 'प्रकार': 1, 'बाइट_मान': 2,
    'बाइट_दीर्घता': 1, 'बाइट_पाठ': 1, 'तर्काः': 0, 'त्रुटि': 1, 'वर्ण': 2,
    'अंकवर्ण': 1, 'वर्णाङ्क': 1, 'पाठ_अभि': 1, 'अभि_पाठ': 1,
    'विभक्ति': 1, 'सन्धि': 2, 'क्रियारूप': 1, 'समास': 1, '__split__': 2,
    '__वारम्__': 1, 'दशमलव': 1, 'पूर्णम्': 1,
}

SEP = '·'


class StaticError(Exception):
    def __init__(self, line, msg, file=''):
        super().__init__(located(file, line, msg))
        self.line, self.file = line, file


def storage(module, name):
    """The name a top-level definition is kept under."""
    return f"{module}{SEP}{name}" if module else name


def split_storage(stored):
    """(module, name) of a stored top-level name."""
    if stored.startswith(SEP) or SEP not in stored:
        return '', stored
    i = stored.index(SEP)
    return stored[:i], stored[i + 1:]


def hidden(name):
    """Names a program cannot write: the desugarings' temporaries."""
    return SEP in name or name.startswith('_')


def edit_distance(a, b):
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def closest(name, candidates):
    """The candidate nearest to name, if it is near enough to be a likely typo."""
    best, best_d = None, max(1, len(name) // 3) + 1
    for c in sorted(set(candidates)):
        if c == name or hidden(c):
            continue
        d = edit_distance(name, c)
        if d < best_d:
            best, best_d = c, d
    return best


class _Func:
    """Names visible while checking one function body (or the main program)."""

    def __init__(self, enclosing, name, is_main=False, is_local=False):
        self.enclosing = enclosing
        self.name = name
        self.is_main = is_main
        self.is_local = is_local
        self.blocks = []    # each a dict: name -> is it a constant
        self.loops = 0

    def local(self, name):
        """None if name is not a local here, else whether it is a constant."""
        for b in reversed(self.blocks):
            if name in b:
                return b[name]
        return None


class Resolver:
    def __init__(self, program, known_functions=None, known_globals=None):
        self.program = program
        self.functions = dict(known_functions or {})
        known = dict(known_globals or {})
        self.consts = {k for k, c in known.items() if c}
        self.all_globals = set(known)
        self.declared = set(known)
        self.modules = {split_storage(k)[0] for k in known}
        for s in program.stmts:
            self.modules.add(s.module)
            if isinstance(s, (DeclStmt, FuncDef)):
                key = storage(s.module, s.name)
                self.all_globals.add(key)
                if isinstance(s, DeclStmt) and s.const:
                    self.consts.add(key)
                if isinstance(s, FuncDef):
                    self.functions[key] = s
        self.file = ''
        self.module = ''

    def error(self, line, msg):
        return StaticError(line, msg, self.file)

    def run(self):
        main = _Func(None, '__main__', is_main=True)
        for s in self.program.stmts:
            if isinstance(s, TestBlock):
                self.file, self.module = s.file, s.module
                self.function_body(s.body.stmts, [], main, '')
            else:
                self.stmt(s, main)

    # ── scopes ──

    def top_level(self, fn):
        return fn.is_main and not fn.blocks

    def declare(self, name, fn, const, line):
        if self.top_level(fn):
            key = storage(self.module, name)
            if key in self.declared and key in self.consts and not const:
                raise self.error(line, f"cannot declare '{name}' again: it is a constant")
            self.declared.add(key)
            if not const:
                self.consts.discard(key)
            else:
                self.consts.add(key)
            return key
        block = fn.blocks[-1]
        if block.get(name):
            raise self.error(line, f"cannot declare '{name}' again: it is a constant")
        block[name] = const
        return name

    def global_key(self, name, fn):
        """The stored name of this file's top-level `name`, if it is visible from fn."""
        key = storage(self.module, name)
        visible = self.declared if fn.is_main else self.all_globals
        return key if key in visible else None

    def lookup(self, name, fn):
        """('local' | 'self' | 'captured' | 'global', stored name, is constant); None if unknown."""
        const = fn.local(name)
        if const is not None:
            return 'local', name, const
        if fn.is_local and name == fn.name:
            return 'self', name, False
        outer = fn.enclosing
        while outer is not None:
            const = outer.local(name)
            if const is not None or (outer.is_local and name == outer.name):
                return 'captured', name, bool(const)
            outer = outer.enclosing
        key = self.global_key(name, fn)
        if key is not None:
            return 'global', key, key in self.consts
        return None

    def unknown(self, name, fn, line):
        """The error for a name nothing defines, with a hint where one helps."""
        others = sorted(m for m in self.modules
                        if m and m != self.module and storage(m, name) in self.all_globals)
        if others:
            return self.error(line, f"unknown name '{name}' (it is in '{others[0]}': write '{others[0]} स्य {name}')")
        candidates = list(BUILTIN_ARITY)
        f = fn
        while f is not None:
            for b in f.blocks:
                candidates.extend(b)
            if f.is_local:
                candidates.append(f.name)
            f = f.enclosing
        visible = self.declared if fn.is_main else self.all_globals
        candidates.extend(split_storage(k)[1] for k in visible if split_storage(k)[0] == self.module)
        near = closest(name, candidates)
        hint = f" (did you mean '{near}'?)" if near else ''
        return self.error(line, f"unknown name '{name}'{hint}")

    def ident(self, e, fn):
        """Check a name and give it its stored name; returns (kind, is constant)."""
        if isinstance(e, ModuleRef):
            key = storage(e.alias, e.name) if not e.resolved else e.name
            visible = self.declared if fn.is_main else self.all_globals
            if key not in visible:
                if key in self.all_globals:
                    raise self.error(e.line, f"'{e.alias} स्य {e.name}' is used before it is declared")
                raise self.error(e.line, f"module '{e.alias}' has no '{e.name}'")
            e.name, e.resolved = key, True
            return 'global', key in self.consts
        if e.resolved:
            return 'global', e.name in self.consts
        found = self.lookup(e.name, fn)
        if found is None:
            raise self.unknown(e.name, fn, e.line)
        kind, key, const = found
        if kind == 'global':
            e.name, e.resolved = key, True
        return kind, const

    # ── statements ──

    def block(self, stmts, fn, names=None):
        fn.blocks.append(dict(names or {}))
        for s in stmts:
            self.stmt(s, fn)
        fn.blocks.pop()

    def function_body(self, stmts, params, fn, name, is_local=False):
        inner = _Func(fn, name, is_local=is_local)
        inner.blocks.append({p: False for p in params})
        for s in stmts:
            self.stmt(s, inner)

    def stmt(self, s, fn):
        self.file, self.module = s.file, s.module
        if isinstance(s, DeclStmt):
            self.expr(s.value, fn)
            self.file, self.module = s.file, s.module
            s.name = self.declare(s.name, fn, s.const, s.line)
        elif isinstance(s, AssignStmt):
            self.expr(s.value, fn)
            if isinstance(s.target, Ident):
                name = s.target.name
                kind, const = self.assign_target(s, fn)
                if kind in ('captured', 'self'):
                    raise self.error(s.line, f"cannot assign to '{name}': it belongs to an enclosing function")
                if const:
                    raise self.error(s.line, f"cannot assign to constant '{name}'")
            else:
                self.expr(s.target, fn)
        elif isinstance(s, (PrintStmt, ExitStmt, ReturnStmt)):
            self.expr(s.value, fn)
        elif isinstance(s, (BreakStmt, ContinueStmt)):
            if fn.loops == 0:
                word = 'विरम्यताम्' if isinstance(s, BreakStmt) else 'अनुवर्त्यताम्'
                raise self.error(s.line, f"'{word}' outside a loop")
        elif isinstance(s, AppendStmt):
            self.expr(s.lst, fn)
            self.expr(s.value, fn)
        elif isinstance(s, RemoveStmt):
            self.expr(s.target, fn)
            self.expr(s.key, fn)
        elif isinstance(s, IfStmt):
            self.expr(s.condition, fn)
            self.block(s.body.stmts, fn)
            for cond, body in s.elif_clauses:
                self.expr(cond, fn)
                self.block(body.stmts, fn)
            if s.else_body:
                self.block(s.else_body.stmts, fn)
        elif isinstance(s, WhileStmt):
            self.expr(s.condition, fn)
            fn.loops += 1
            self.block(s.body.stmts, fn)
            fn.loops -= 1
        elif isinstance(s, ForEachStmt):
            self.expr(s.iterable, fn)
            fn.loops += 1
            self.block(s.body.stmts, fn, {s.var_name: False})
            fn.loops -= 1
        elif isinstance(s, TryStmt):
            self.block(s.body.stmts, fn)
            if s.handler is not None:
                self.block(s.handler.stmts, fn, {s.var_name: False})
            if s.finally_body is not None:
                self.block(s.finally_body.stmts, fn)
        elif isinstance(s, FuncDef):
            is_local = not self.top_level(fn)
            if not is_local:
                s.name = storage(s.module, s.name)
            self.function_body(s.body.stmts, [p.binding for p in s.params], fn, s.name, is_local)
            self.file, self.module = s.file, s.module
            if is_local:
                self.declare(s.name, fn, False, s.line)
            else:
                self.declared.add(s.name)
                self.consts.discard(s.name)
        elif isinstance(s, TestBlock):
            raise self.error(s.line, "'परीक्षा' only at the top level of a file")
        elif isinstance(s, ExprStmt):
            self.expr(s.expr, fn)

    def assign_target(self, s, fn):
        e = s.target
        if isinstance(e, ModuleRef) or e.resolved:
            kind, const = self.ident(e, fn)
            return kind, const
        found = self.lookup(e.name, fn)
        if found is None:
            raise self.unknown(e.name, fn, s.line)
        kind, key, const = found
        if kind == 'global':
            e.name, e.resolved = key, True
        return kind, const

    # ── expressions ──

    def expr(self, e, fn):
        if isinstance(e, Ident):
            self.ident(e, fn)
        elif isinstance(e, ListExpr):
            for x in e.elements:
                self.expr(x, fn)
        elif isinstance(e, MapExpr):
            for k, v in zip(e.keys, e.values):
                self.expr(k, fn)
                self.expr(v, fn)
        elif isinstance(e, BinOp):
            self.expr(e.left, fn)
            self.expr(e.right, fn)
        elif isinstance(e, UnaryOp):
            self.expr(e.operand, fn)
        elif isinstance(e, CallExpr):
            self.call(e, fn)
        elif isinstance(e, IndexExpr):
            self.expr(e.obj, fn)
            self.expr(e.index, fn)
        elif isinstance(e, PropExpr):
            self.expr(e.obj, fn)
            for a in e.args or []:
                self.expr(a, fn)
        elif isinstance(e, FileReadExpr):
            self.expr(e.path, fn)

    def call(self, e, fn):
        func = e.func
        builtin = (isinstance(func, Ident) and not isinstance(func, ModuleRef)
                   and not func.resolved and func.name in BUILTIN_ARITY)
        kind = None
        if not builtin:
            kind = self.ident(func, fn)[0] if isinstance(func, Ident) else self.expr(func, fn)
        if any(e.karakas):
            self.order_karaka_args(e, kind)
        for a in e.args:
            self.expr(a, fn)
        if builtin and len(e.args) != BUILTIN_ARITY[func.name]:
            raise self.error(e.line, arity_message(func.name, BUILTIN_ARITY[func.name], len(e.args)))

    def order_karaka_args(self, e, kind):
        key = e.func.name if isinstance(e.func, Ident) else None
        if key is None or key not in self.functions or kind != 'global':
            raise self.error(e.line, "kāraka arguments need a top-level function called by name")
        name = split_storage(key)[1]
        params = self.functions[key].params
        if len(e.args) != len(params):
            raise self.error(e.line, arity_message(name, len(params), len(e.args)))
        slots = [None] * len(params)
        for arg, karaka in zip(e.args, e.karakas):
            if not karaka:
                continue
            matches = [i for i, p in enumerate(params) if p.karaka == karaka]
            if not matches:
                raise self.error(e.line, f"'{name}' has no {karaka} parameter")
            if slots[matches[0]] is not None:
                raise self.error(e.line, f"{karaka} given twice")
            slots[matches[0]] = arg
        free = iter(i for i, s in enumerate(slots) if s is None)
        for arg, karaka in zip(e.args, e.karakas):
            if not karaka:
                slots[next(free)] = arg
        e.args = slots
        e.karakas = [''] * len(slots)


def resolve(program, known_functions=None, known_globals=None):
    """Check program; the REPL passes the functions and globals (stored name -> is constant)
    that earlier inputs defined."""
    Resolver(program, known_functions, known_globals).run()


def test_blocks(program):
    """The main file's परीक्षा blocks, in order."""
    return [s for s in program.stmts if isinstance(s, TestBlock) and not s.module]
