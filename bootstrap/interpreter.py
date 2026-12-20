"""SansScript Tree-walking Interpreter."""

import sys
from ast_nodes import *
from resolver import resolve
import math

from resolver import split_storage
from sans_builtins import (BUILTINS, INT_MIN, Output, SansError, SansFunction, SansList, SansMap,
                           arity_error, checked, checked_dec, kind, format_value, is_dec, is_int,
                           need_index, prop_get, range_error, type_error1, type_error2, values_equal)

FRAMES_MAX = 1024   # same call-depth limit as the VM, counting the main program


class ReturnSignal(Exception):
    def __init__(self, value):
        self.value = value


class BreakSignal(Exception):
    pass


class ContinueSignal(Exception):
    pass


class ExitSignal(Exception):
    def __init__(self, code):
        self.code = code


class Environment:
    def __init__(self, parent=None):
        self.vars = {}
        self.parent = parent

    def get(self, name):
        env = self
        while env is not None:
            if name in env.vars:
                return env.vars[name]
            env = env.parent
        raise SansError(f"'{name}' is used before it is set")

    def set(self, name, value):
        env = self
        while env.parent is not None and name not in env.vars:
            env = env.parent
        env.vars[name] = value

    def define(self, name, value):
        self.vars[name] = value


def truncdiv(a, b):
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


class Interpreter:
    def __init__(self):
        self.global_env = Environment()
        self.depth = 1

    def run(self, program: Program):
        resolve(program)
        Output.deva_digits = 'देवाङ्काः' in getattr(program, 'pragmas', [])
        try:
            self.exec_block(program.stmts, self.global_env)
        except ExitSignal as e:
            sys.stdout.flush()
            sys.exit(e.code)

    def exec_block(self, stmts, env):
        for stmt in stmts:
            self.exec_stmt(stmt, env)

    def exec_stmt(self, stmt, env):
        try:
            self.exec_stmt_inner(stmt, env)
        except SansError as e:
            if e.line is None:
                e.line, e.file = stmt.line, stmt.file
            raise

    def exec_stmt_inner(self, stmt, env):
        if isinstance(stmt, DeclStmt):
            env.define(stmt.name, self.eval(stmt.value, env))

        elif isinstance(stmt, AssignStmt):
            val = self.eval(stmt.value, env)
            if isinstance(stmt.target, Ident):
                env.set(stmt.target.name, val)
            else:
                obj = self.eval(stmt.target.obj, env)
                idx = self.eval(stmt.target.index, env)
                if isinstance(obj, SansMap):
                    obj.set(idx, val)
                    return
                if not isinstance(obj, SansList):
                    raise SansError(f"cannot index {kind(obj)}")
                i = need_index(idx)
                if not 0 <= i < len(obj.elements):
                    raise range_error(i)
                obj.elements[i] = val

        elif isinstance(stmt, PrintStmt):
            print(format_value(self.eval(stmt.value, env)))

        elif isinstance(stmt, ExitStmt):
            val = self.eval(stmt.value, env)
            if not is_int(val):
                raise type_error1('निर्गम्यताम्', val)
            raise ExitSignal(val & 0xFF)

        elif isinstance(stmt, ReturnStmt):
            raise ReturnSignal(self.eval(stmt.value, env))

        elif isinstance(stmt, BreakStmt):
            raise BreakSignal()

        elif isinstance(stmt, ContinueStmt):
            raise ContinueSignal()

        elif isinstance(stmt, AppendStmt):
            lst = self.eval(stmt.lst, env)
            val = self.eval(stmt.value, env)
            if not isinstance(lst, SansList):
                raise SansError("'योजयतु' needs a list")
            lst.elements.append(val)

        elif isinstance(stmt, RemoveStmt):
            obj = self.eval(stmt.target, env)
            key = self.eval(stmt.key, env)
            if isinstance(obj, SansMap):
                obj.remove(key)
            elif isinstance(obj, SansList):
                i = need_index(key)
                if not 0 <= i < len(obj.elements):
                    raise range_error(i)
                del obj.elements[i]
            else:
                raise SansError("'अपनयतु' needs a list or a map")

        elif isinstance(stmt, IfStmt):
            for k, (cond, body) in enumerate([(stmt.condition, stmt.body)] + list(stmt.elif_clauses)):
                try:
                    taken = truthy(self.eval(cond, env))
                except SansError as e:
                    if k and e.line is None:   # an अथवा यदि condition is located on its own line
                        e.line, e.file = cond.line, stmt.file
                    raise
                if taken:
                    self.exec_block(body.stmts, Environment(env))
                    return
            if stmt.else_body:
                self.exec_block(stmt.else_body.stmts, Environment(env))

        elif isinstance(stmt, WhileStmt):
            while truthy(self.eval(stmt.condition, env)):
                try:
                    self.exec_block(stmt.body.stmts, Environment(env))
                except BreakSignal:
                    break
                except ContinueSignal:
                    continue

        elif isinstance(stmt, ForEachStmt):
            iterable = self.eval(stmt.iterable, env)
            i = 0
            while i < iter_len(iterable):
                if isinstance(iterable, SansList):
                    item = iterable.elements[i]
                elif isinstance(iterable, SansMap):
                    item = iterable.key_at(i)
                elif isinstance(iterable, str):
                    item = iterable[i]
                else:
                    item = i
                loop_env = Environment(env)
                loop_env.define(stmt.var_name, item)
                try:
                    self.exec_block(stmt.body.stmts, loop_env)
                except BreakSignal:
                    break
                except ContinueSignal:
                    pass
                i += 1

        elif isinstance(stmt, TryStmt):
            try:
                try:
                    self.exec_block(stmt.body.stmts, Environment(env))
                except SansError as e:
                    if stmt.handler is None:
                        raise
                    handler_env = Environment(env)
                    handler_env.define(stmt.var_name, e.value)
                    self.exec_block(stmt.handler.stmts, handler_env)
            except (SansError, ReturnSignal, BreakSignal, ContinueSignal):
                # सर्वथा runs however the block is left, except by निर्गम्यताम्
                if stmt.finally_body is not None:
                    self.exec_block(stmt.finally_body.stmts, Environment(env))
                raise
            if stmt.finally_body is not None:
                self.exec_block(stmt.finally_body.stmts, Environment(env))

        elif isinstance(stmt, TestBlock):
            pass   # run only by `sans परीक्षा`

        elif isinstance(stmt, FuncDef):
            params = [p.binding for p in stmt.params]
            if env is self.global_env:
                display = split_storage(stmt.name)[1]
                env.define(stmt.name, SansFunction(display, params, stmt.body, env))
            else:
                # Nested functions capture the values visible here, read-only.
                snapshot = Environment(self.global_env)
                chain = []
                e = env
                while e is not self.global_env:
                    chain.append(e)
                    e = e.parent
                for e in reversed(chain):
                    snapshot.vars.update(e.vars)
                fn = SansFunction(stmt.name, params, stmt.body, snapshot)
                snapshot.define(stmt.name, fn)
                env.define(stmt.name, fn)

        elif isinstance(stmt, ExprStmt):
            self.eval(stmt.expr, env)

    def eval(self, expr, env):
        if isinstance(expr, (IntLit, StrLit, BoolLit, DecLit)):
            return expr.value

        if isinstance(expr, Ident):
            return env.get(expr.name)

        if isinstance(expr, ListExpr):
            return SansList([self.eval(e, env) for e in expr.elements])

        if isinstance(expr, MapExpr):
            m = SansMap()
            for k, v in zip(expr.keys, expr.values):
                key = self.eval(k, env)
                m.set(key, self.eval(v, env))
            return m

        if isinstance(expr, BinOp):
            return self.eval_binop(expr, env)

        if isinstance(expr, UnaryOp):
            val = self.eval(expr.operand, env)
            if expr.op == 'न':
                return not truthy(val)
            if is_dec(val):
                return -val
            if not is_int(val):
                raise type_error1('-', val)
            return checked(-val)

        if isinstance(expr, CallExpr):
            return self.eval_call(expr, env)

        if isinstance(expr, IndexExpr):
            obj = self.eval(expr.obj, env)
            idx = self.eval(expr.index, env)
            if isinstance(obj, SansMap):
                return obj.get(idx)
            if not isinstance(obj, (SansList, str)):
                raise SansError(f"cannot index {kind(obj)}")
            i = need_index(idx)
            items = obj.elements if isinstance(obj, SansList) else obj
            if not 0 <= i < len(items):
                raise range_error(i)
            return items[i]

        if isinstance(expr, PropExpr):
            obj = self.eval(expr.obj, env)
            args = [self.eval(a, env) for a in expr.args or []]
            return prop_get(obj, expr.prop, args)

        if isinstance(expr, FileReadExpr):
            return BUILTINS['सञ्चिका_पढ़'](self.eval(expr.path, env))

        raise SansError(f"Unknown expression type: {type(expr).__name__}")

    def eval_binop(self, expr: BinOp, env):
        op = expr.op
        if op == 'च':
            return truthy(self.eval(expr.left, env)) and truthy(self.eval(expr.right, env))
        if op == 'वा':
            return truthy(self.eval(expr.left, env)) or truthy(self.eval(expr.right, env))

        a = self.eval(expr.left, env)
        b = self.eval(expr.right, env)
        if op == '==':
            return values_equal(a, b)
        if op == '!=':
            return not values_equal(a, b)
        if op in ('<', '>', '<=', '>='):
            if not ((is_int(a) and is_int(b)) or (is_dec(a) and is_dec(b))
                    or (isinstance(a, str) and isinstance(b, str))):
                raise type_error2(op, a, b)
            return {'<': a < b, '>': a > b, '<=': a <= b, '>=': a >= b}[op]
        if op == '+' and (isinstance(a, str) or isinstance(b, str)):
            return format_value(a) + format_value(b)
        if is_dec(a) and is_dec(b):
            return dec_arith(op, a, b)
        if not (is_int(a) and is_int(b)):
            raise type_error2(op, a, b)
        if op == '+':
            return checked(a + b)
        if op == '-':
            return checked(a - b)
        if op == '*':
            return checked(a * b)
        if b == 0:
            raise SansError("division by zero")
        if a == INT_MIN and b == -1:
            if op == '/':
                raise SansError("integer overflow")
            return 0
        q = truncdiv(a, b)
        return q if op == '/' else a - b * q

    def eval_call(self, expr: CallExpr, env):
        args = [self.eval(a, env) for a in expr.args]
        if isinstance(expr.func, Ident) and expr.func.name in BUILTINS:
            return BUILTINS[expr.func.name](*args)

        func = self.eval(expr.func, env)
        if not isinstance(func, SansFunction):
            raise SansError(f"cannot call {kind(func)}")
        if len(args) != len(func.params):
            raise arity_error(func.name, len(func.params), len(args))
        if self.depth >= FRAMES_MAX:
            raise SansError("call depth limit (1024) exceeded")
        call_env = Environment(func.env)
        for name, val in zip(func.params, args):
            call_env.define(name, val)
        self.depth += 1
        try:
            self.exec_block(func.body.stmts, call_env)
        except ReturnSignal as r:
            return r.value
        finally:
            self.depth -= 1
        return 0


def dec_arith(op, a, b):
    if op == '+':
        return checked_dec(a + b)
    if op == '-':
        return checked_dec(a - b)
    if op == '*':
        return checked_dec(a * b)
    if b == 0:
        raise SansError("division by zero")
    return checked_dec(a / b if op == '/' else math.fmod(a, b))


def truthy(val):
    if isinstance(val, bool):
        return val
    raise SansError(f"condition must be a bool, got {kind(val)}")


def iter_len(v):
    if isinstance(v, SansList):
        return len(v.elements)
    if isinstance(v, SansMap):
        return len(v.entries)
    if isinstance(v, str):
        return len(v)
    if is_int(v):
        return max(v, 0)
    raise SansError(f"cannot iterate over {kind(v)}")
