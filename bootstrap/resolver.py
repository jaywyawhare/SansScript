"""SansScript static checks, run before a program is interpreted or compiled.

Reports, with the line number: unknown names, use of a top-level name before
its declaration, विरम्यताम्/अनुवर्त्यताम् outside a loop, assignment to a captured
name, builtin calls with the wrong number of arguments, and bad kāraka calls.
Kāraka-labelled arguments are put into parameter order here, so later stages
only ever see positional calls.
"""

from ast_nodes import *
from sans_builtins import arity_message, located

BUILTIN_ARITY = {
    'सञ्चिका_पढ़': 1, 'सञ्चिका_लिख': 2, 'प्रकार': 1, 'बाइट_मान': 2,
    'बाइट_दीर्घता': 1, 'बाइट_पाठ': 1, 'तर्काः': 0, 'त्रुटि': 1, 'वर्ण': 2,
    'अंकवर्ण': 1, 'वर्णाङ्क': 1, 'पाठ_अभि': 1, 'अभि_पाठ': 1,
    'विभक्ति': 1, 'सन्धि': 2, 'क्रियारूप': 1, 'समास': 1, '__split__': 2,
}


class StaticError(Exception):
    def __init__(self, line, msg, file=''):
        super().__init__(located(file, line, msg))
        self.line, self.file = line, file




class _Func:
    """Names visible while checking one function body (or the main program)."""

    def __init__(self, enclosing, name, is_main=False, is_local=False):
        self.enclosing = enclosing
        self.name = name
        self.is_main = is_main
        self.is_local = is_local
        self.blocks = []
        self.loops = 0

    def has_local(self, name):
        return any(name in b for b in self.blocks)


class Resolver:
    def __init__(self, program, known_functions=None, known_globals=()):
        self.program = program
        self.functions = dict(known_functions or {})
        self.all_globals = set(known_globals)
        for s in program.stmts:
            if isinstance(s, DeclStmt):
                self.all_globals.add(s.name)
            elif isinstance(s, FuncDef):
                self.all_globals.add(s.name)
                self.functions[s.name] = s
        self.declared = set(known_globals)
        self.file = ''

    def error(self, line, msg):
        return StaticError(line, msg, self.file)

    def run(self):
        main = _Func(None, '__main__', is_main=True)
        self.block(self.program.stmts, main, new_scope=False)

    # ── scopes ──

    def declare(self, name, fn):
        if fn.is_main and not fn.blocks:
            self.declared.add(name)
        else:
            fn.blocks[-1].add(name)

    def lookup(self, name, fn):
        """'local', 'self', 'captured' or 'global'; None if unknown."""
        if fn.has_local(name):
            return 'local'
        if fn.is_local and name == fn.name:
            return 'self'
        outer = fn.enclosing
        while outer is not None:
            if outer.has_local(name) or (outer.is_local and name == outer.name):
                return 'captured'
            outer = outer.enclosing
        if fn.is_main:
            return 'global' if name in self.declared else None
        return 'global' if name in self.all_globals else None

    # ── statements ──

    def block(self, stmts, fn, new_scope=True):
        if new_scope:
            fn.blocks.append(set())
        for s in stmts:
            self.stmt(s, fn)
        if new_scope:
            fn.blocks.pop()

    def stmt(self, s, fn):
        self.file = s.file
        if isinstance(s, DeclStmt):
            self.expr(s.value, fn)
            self.declare(s.name, fn)
        elif isinstance(s, AssignStmt):
            self.expr(s.value, fn)
            if isinstance(s.target, Ident):
                kind = self.lookup(s.target.name, fn)
                if kind is None:
                    raise self.error(s.line, f"unknown name '{s.target.name}'")
                if kind in ('captured', 'self'):
                    raise self.error(s.line, f"cannot assign to '{s.target.name}': it belongs to an enclosing function")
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
            fn.blocks.append({s.var_name})
            self.block(s.body.stmts, fn, new_scope=False)
            fn.blocks.pop()
            fn.loops -= 1
        elif isinstance(s, TryStmt):
            self.block(s.body.stmts, fn)
            fn.blocks.append({s.var_name})
            self.block(s.handler.stmts, fn, new_scope=False)
            fn.blocks.pop()
        elif isinstance(s, FuncDef):
            is_local = not (fn.is_main and not fn.blocks)
            inner = _Func(fn, s.name, is_local=is_local)
            inner.blocks.append({p.binding for p in s.params})
            self.block(s.body.stmts, inner, new_scope=False)
            self.declare(s.name, fn)
        elif isinstance(s, ExprStmt):
            self.expr(s.expr, fn)

    # ── expressions ──

    def expr(self, e, fn):
        if isinstance(e, Ident):
            if self.lookup(e.name, fn) is None:
                raise self.error(e.line, f"unknown name '{e.name}'")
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
        name = e.func.name if isinstance(e.func, Ident) else None
        if any(e.karakas):
            self.order_karaka_args(e, fn)
        for a in e.args:
            self.expr(a, fn)
        if name in BUILTIN_ARITY:
            if len(e.args) != BUILTIN_ARITY[name]:
                raise self.error(e.line, arity_message(name, BUILTIN_ARITY[name], len(e.args)))
        else:
            self.expr(e.func, fn)

    def order_karaka_args(self, e, fn):
        name = e.func.name if isinstance(e.func, Ident) else None
        if name is None or name not in self.functions or self.lookup(name, fn) != 'global':
            raise self.error(e.line, "kāraka arguments need a top-level function called by name")
        params = self.functions[name].params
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


def resolve(program, known_functions=None, known_globals=()):
    """Check program; the REPL passes the functions and globals earlier inputs defined."""
    Resolver(program, known_functions, known_globals).run()
