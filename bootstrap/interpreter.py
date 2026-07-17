"""SansScript v2 Tree-walking Interpreter."""

import sys
from ast_nodes import *
from sans_builtins import (SansList, builtin_print, prop_get, builtin_split,
                           builtin_file_read, BUILTINS)

try:
    from panini_bridge import (
        validate_params_karaka, format_compound_suggestion,
        validate_call_frame, PANINI_AVAILABLE
    )
except ImportError:
    PANINI_AVAILABLE = False
    validate_params_karaka = None
    format_compound_suggestion = None
    validate_call_frame = None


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
        if name in self.vars:
            return self.vars[name]
        if self.parent:
            return self.parent.get(name)
        msg = f"अज्ञात चर: '{name}'"
        # Samāsa compound analysis diagnostics
        if format_compound_suggestion:
            suggestion = format_compound_suggestion(name)
            if suggestion:
                msg += f"\n{suggestion}"
        raise RuntimeError(msg)

    def set(self, name, value):
        """Set in the scope where the variable exists, or raise."""
        if name in self.vars:
            self.vars[name] = value
            return
        if self.parent:
            self.parent.set(name, value)
            return
        raise RuntimeError(f"Undefined variable: {name}")

    def define(self, name, value):
        self.vars[name] = value


class SansFunction:
    def __init__(self, name, params, body, closure_env):
        self.name = name
        self.params = params
        self.body = body
        self.closure_env = closure_env

    def __repr__(self):
        return f"<क्रिया {self.name}>"


class Interpreter:
    def __init__(self):
        self.global_env = Environment()
        self.pragmas: list = []

    def run(self, program: Program):
        self.pragmas = getattr(program, 'pragmas', [])
        try:
            self.exec_block_stmts(program.stmts, self.global_env)
        except ExitSignal as e:
            sys.exit(e.code)

    def exec_block_stmts(self, stmts, env):
        for stmt in stmts:
            self.exec_stmt(stmt, env)

    def exec_stmt(self, stmt, env):
        if isinstance(stmt, DeclStmt):
            val = self.eval_expr(stmt.value, env)
            env.define(stmt.name, val)

        elif isinstance(stmt, AssignStmt):
            val = self.eval_expr(stmt.value, env)
            if isinstance(stmt.target, Ident):
                env.set(stmt.target.name, val)
            elif isinstance(stmt.target, IndexExpr):
                obj = self.eval_expr(stmt.target.obj, env)
                idx = self.eval_expr(stmt.target.index, env)
                if isinstance(obj, SansList):
                    obj.elements[idx] = val
                else:
                    raise RuntimeError(f"Cannot index-assign to {type(obj).__name__}")
            else:
                raise RuntimeError("Invalid assignment target")

        elif isinstance(stmt, PrintStmt):
            val = self.eval_expr(stmt.value, env)
            builtin_print(val)

        elif isinstance(stmt, ExitStmt):
            val = self.eval_expr(stmt.value, env)
            raise ExitSignal(int(val))

        elif isinstance(stmt, ReturnStmt):
            val = self.eval_expr(stmt.value, env)
            raise ReturnSignal(val)

        elif isinstance(stmt, BreakStmt):
            raise BreakSignal()

        elif isinstance(stmt, ContinueStmt):
            raise ContinueSignal()

        elif isinstance(stmt, AppendStmt):
            lst = self.eval_expr(stmt.lst, env)
            val = self.eval_expr(stmt.value, env)
            if not isinstance(lst, SansList):
                raise RuntimeError("योजयतु requires a list")
            lst.elements.append(val)

        elif isinstance(stmt, IfStmt):
            cond = self.eval_expr(stmt.condition, env)
            if self._truthy(cond):
                self.exec_block_stmts(stmt.body.stmts, Environment(env))
            else:
                done = False
                for econd, ebody in stmt.elif_clauses:
                    if self._truthy(self.eval_expr(econd, env)):
                        self.exec_block_stmts(ebody.stmts, Environment(env))
                        done = True
                        break
                if not done and stmt.else_body:
                    self.exec_block_stmts(stmt.else_body.stmts, Environment(env))

        elif isinstance(stmt, WhileStmt):
            while self._truthy(self.eval_expr(stmt.condition, env)):
                try:
                    self.exec_block_stmts(stmt.body.stmts, Environment(env))
                except BreakSignal:
                    break
                except ContinueSignal:
                    continue

        elif isinstance(stmt, ForEachStmt):
            iterable = self.eval_expr(stmt.iterable, env)
            if isinstance(iterable, SansList):
                items = iterable.elements
            elif isinstance(iterable, str):
                items = list(iterable)
            elif isinstance(iterable, int):
                items = list(range(iterable))
            else:
                raise RuntimeError(f"Cannot iterate over {type(iterable).__name__}")
            for item in items:
                loop_env = Environment(env)
                loop_env.define(stmt.var_name, item)
                try:
                    self.exec_block_stmts(stmt.body.stmts, loop_env)
                except BreakSignal:
                    break
                except ContinueSignal:
                    continue

        elif isinstance(stmt, FuncDef):
            # Validate kāraka-vibhakti consistency
            if validate_params_karaka and PANINI_AVAILABLE:
                param_nodes = [p for p in stmt.params if isinstance(p, Param)]
                if param_nodes:
                    warnings = validate_params_karaka(param_nodes)
                    is_strict = 'strict' in self.pragmas
                    for w in warnings:
                        if is_strict:
                            raise RuntimeError(w)
                        else:
                            print(f"चेतावनी: {w}", file=sys.stderr)
            # Valency frame validation (Phase 5)
            if validate_call_frame and PANINI_AVAILABLE and 'strict' in self.pragmas:
                param_nodes = [p for p in stmt.params if isinstance(p, Param)]
                if param_nodes:
                    valency_warnings = validate_call_frame(stmt.name, param_nodes)
                    for w in valency_warnings:
                        print(f"वैधता चेतावनी: {w}", file=sys.stderr)
            # Extract param names for binding (use stem for Param nodes)
            param_names = []
            for p in stmt.params:
                if isinstance(p, Param):
                    param_names.append(p.stem if p.stem else p.name)
                else:
                    param_names.append(p)
            fn = SansFunction(stmt.name, param_names, stmt.body, env)
            env.define(stmt.name, fn)

        elif isinstance(stmt, ExprStmt):
            self.eval_expr(stmt.expr, env)

        else:
            raise RuntimeError(f"Unknown statement type: {type(stmt).__name__}")

    def eval_expr(self, expr, env):
        if isinstance(expr, IntLit):
            return expr.value

        if isinstance(expr, StrLit):
            return expr.value

        if isinstance(expr, BoolLit):
            return expr.value

        if isinstance(expr, Ident):
            return env.get(expr.name)

        if isinstance(expr, ListExpr):
            return SansList([self.eval_expr(e, env) for e in expr.elements])

        if isinstance(expr, BinOp):
            return self._eval_binop(expr, env)

        if isinstance(expr, UnaryOp):
            val = self.eval_expr(expr.operand, env)
            if expr.op == '-':
                return -val
            if expr.op == 'न':
                return not self._truthy(val)
            raise RuntimeError(f"Unknown unary op: {expr.op}")

        if isinstance(expr, CallExpr):
            return self._eval_call(expr, env)

        if isinstance(expr, IndexExpr):
            obj = self.eval_expr(expr.obj, env)
            idx = self.eval_expr(expr.index, env)
            if isinstance(obj, SansList):
                return obj.elements[idx]
            if isinstance(obj, str):
                return obj[idx]
            raise RuntimeError(f"Cannot index {type(obj).__name__}")

        if isinstance(expr, PropExpr):
            obj = self.eval_expr(expr.obj, env)
            args = [self.eval_expr(a, env) for a in expr.args] if expr.args is not None else None
            return prop_get(obj, expr.prop, args)

        if isinstance(expr, FileReadExpr):
            path = self.eval_expr(expr.path, env)
            return builtin_file_read(path)

        raise RuntimeError(f"Unknown expression type: {type(expr).__name__}")

    def _eval_binop(self, expr: BinOp, env):
        # Short-circuit for logical ops
        if expr.op == 'च':
            left = self.eval_expr(expr.left, env)
            if not self._truthy(left):
                return left
            return self.eval_expr(expr.right, env)
        if expr.op == 'वा':
            left = self.eval_expr(expr.left, env)
            if self._truthy(left):
                return left
            return self.eval_expr(expr.right, env)

        left = self.eval_expr(expr.left, env)
        right = self.eval_expr(expr.right, env)

        op = expr.op
        if op == '+':
            if isinstance(left, str) or isinstance(right, str):
                return str(left) + str(right)
            return left + right
        if op == '-': return left - right
        if op == '*': return left * right
        if op == '/': return left // right if isinstance(left, int) and isinstance(right, int) else left / right
        if op == '%': return left % right
        if op == '==': return left == right
        if op == '!=': return left != right
        if op == '<': return left < right
        if op == '>': return left > right
        if op == '<=': return left <= right
        if op == '>=': return left >= right

        raise RuntimeError(f"Unknown operator: {op}")

    def _eval_call(self, expr: CallExpr, env):
        # Check for built-in __split__
        if isinstance(expr.func, Ident) and expr.func.name == '__split__':
            args = [self.eval_expr(a, env) for a in expr.args]
            return builtin_split(*args)

        # Built-in functions by name
        if isinstance(expr.func, Ident) and expr.func.name in BUILTINS:
            args = [self.eval_expr(a, env) for a in expr.args]
            return BUILTINS[expr.func.name](*args)

        func = self.eval_expr(expr.func, env)
        args = [self.eval_expr(a, env) for a in expr.args]

        if isinstance(func, SansFunction):
            if len(args) != len(func.params):
                raise RuntimeError(
                    f"{func.name}: expected {len(func.params)} args, got {len(args)}")
            call_env = Environment(func.closure_env)
            for name, val in zip(func.params, args):
                call_env.define(name, val)
            try:
                self.exec_block_stmts(func.body.stmts, call_env)
            except ReturnSignal as r:
                return r.value
            return 0  # default return value
        else:
            raise RuntimeError(f"Not callable: {func!r}")

    def _truthy(self, val):
        if isinstance(val, bool):
            return val
        if isinstance(val, int):
            return val != 0
        if isinstance(val, str):
            return len(val) > 0
        if isinstance(val, SansList):
            return len(val.elements) > 0
        return val is not None
