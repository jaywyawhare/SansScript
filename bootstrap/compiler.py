"""SansScript Bytecode Compiler — AST to .sanb bytecode."""

import struct
from ast_nodes import *
from bytecode import NO_FILE, Op, FuncInfo, SanbFile
from resolver import resolve, split_storage

BUILTIN_OPS = {
    'सञ्चिका_पढ़': Op.FILE_READ, 'सञ्चिका_लिख': Op.FILE_WRITE, 'प्रकार': Op.TYPE_OF,
    'बाइट_मान': Op.STR_BYTE, 'बाइट_दीर्घता': Op.STR_BYTE_LEN, 'बाइट_पाठ': Op.BYTES_TO_STR,
    'तर्काः': Op.ARGV, 'त्रुटि': Op.ERROR, 'वर्ण': Op.STR_CHAR, 'अंकवर्ण': Op.FROMCHARCODE,
    'वर्णाङ्क': Op.CHARCODE, 'पाठ_अभि': Op.TO_STR, 'अभि_पाठ': Op.TO_INT,
    'विभक्ति': Op.VIBHAKTI, 'सन्धि': Op.SANDHI, 'क्रियारूप': Op.VERB_FORM, 'समास': Op.SAMASA,
    '__split__': Op.SPLIT, '__वारम्__': Op.TIMES, 'दशमलव': Op.TO_DEC, 'पूर्णम्': Op.TO_WHOLE,
}

BINARY_OPS = {
    '+': Op.ADD, '-': Op.SUB, '*': Op.MUL, '/': Op.DIV, '%': Op.MOD,
    '==': Op.EQ, '!=': Op.NEQ, '<': Op.LT, '>': Op.GT, '<=': Op.LTE, '>=': Op.GTE,
}


class CompileError(Exception):
    pass


class Local:
    def __init__(self, name: str, slot: int, depth: int):
        self.name = name
        self.slot = slot
        self.depth = depth


class FuncState:
    """Compile-time state of one function body (or the main program)."""

    def __init__(self, enclosing, name, is_local):
        self.enclosing = enclosing
        self.name = name
        self.is_local = is_local
        self.locals: list[Local] = []
        self.local_count = 0
        self.max_local_count = 0
        self.scope_depth = 0
        self.loops = []
        self.try_depth = 0    # प्रयत्नः blocks open at this point
        self.finallies = []   # (सर्वथा body, try_depth outside its प्रयत्नः), innermost last
        self.captures = []  # (name, kind, index): kind is 'local', 'capture' or 'self'

    def resolve_local(self, name):
        for local in reversed(self.locals):
            if local.name == name:
                return local.slot
        return -1

    def resolve_capture(self, name):
        """Index of name among this function's captures, adding it if needed; -1 if not enclosed."""
        for i, (n, _, _) in enumerate(self.captures):
            if n == name:
                return i
        outer = self.enclosing
        if outer is None:
            return -1
        slot = outer.resolve_local(name)
        if slot >= 0:
            source = ('local', slot)
        elif outer.is_local and outer.name == name:
            source = ('self', 0)
        else:
            idx = outer.resolve_capture(name)
            if idx < 0:
                return -1
            source = ('capture', idx)
        self.captures.append((name, *source))
        return len(self.captures) - 1


class Loop:
    def __init__(self, start, depth, try_depth):
        self.start = start            # backward target for अनुवर्त्यताम्, or None
        self.depth = depth
        self.try_depth = try_depth    # leaving the loop closes the प्रयत्नः blocks opened inside it
        self.breaks = []
        self.continues = []           # forward jumps patched to the step code


class Compiler:
    def __init__(self):
        self.sanb = SanbFile()
        self.code = bytearray()
        self.fs = FuncState(None, '__main__', is_local=False)
        self.stmt_stack = []

    def compile(self, program: Program) -> SanbFile:
        resolve(program)
        if 'देवाङ्काः' in getattr(program, 'pragmas', []):
            self.emit(Op.DEVA_DIGITS)
        for stmt in program.stmts:
            self.compile_stmt(stmt)
        self.emit(Op.HALT)
        self.sanb.functions.append(FuncInfo(
            name_idx=self.sanb.add_string('__main__'), arity=0,
            locals_count=self.fs.max_local_count, code_offset=0, code_length=len(self.code)))
        self.sanb.entry_point = len(self.sanb.functions) - 1
        self.sanb.code = self.code
        return self.sanb

    # ── Emit helpers ──

    def emit(self, op):
        self.code.append(op)

    def emit_byte(self, b: int):
        self.code.append(b & 0xFF)

    def emit_u16(self, v: int):
        self.code.extend(struct.pack('<H', v))

    def emit_i32(self, v: int):
        self.code.extend(struct.pack('<i', v))

    def emit_i64(self, v: int):
        self.code.extend(struct.pack('<q', v))

    def emit_jump(self, op: Op) -> int:
        self.emit(op)
        pos = len(self.code)
        self.emit_i32(0)
        return pos

    def patch_jump(self, pos: int):
        struct.pack_into('<i', self.code, pos, len(self.code) - (pos + 4))

    def emit_loop(self, target: int):
        self.emit(Op.LOOP)
        self.emit_i32(target - (len(self.code) + 4))

    def mark_line(self, line, file):
        """Code from here on belongs to this source line, until the next mark."""
        entry = (len(self.code), line, self.sanb.add_string(file) if file else NO_FILE)
        lines = self.sanb.lines
        if lines and lines[-1][1:] == entry[1:]:
            return
        if lines and lines[-1][0] == entry[0]:
            lines[-1] = entry
        else:
            lines.append(entry)

    # ── Scope / locals ──

    def begin_scope(self):
        self.fs.scope_depth += 1

    def end_scope(self):
        fs = self.fs
        while fs.locals and fs.locals[-1].depth == fs.scope_depth:
            fs.locals.pop()
            fs.local_count -= 1
            self.emit(Op.POP)
        fs.scope_depth -= 1

    def add_local(self, name: str) -> int:
        fs = self.fs
        slot = fs.local_count
        fs.locals.append(Local(name, slot, fs.scope_depth))
        fs.local_count += 1
        fs.max_local_count = max(fs.max_local_count, fs.local_count)
        return slot

    def emit_scope_pops(self, depth: int):
        for local in reversed(self.fs.locals):
            if local.depth <= depth:
                break
            self.emit(Op.POP)

    def at_top_level(self):
        return self.fs.enclosing is None and self.fs.scope_depth == 0

    def load_name(self, name):
        fs = self.fs
        slot = fs.resolve_local(name)
        if slot >= 0:
            self.emit(Op.LOAD_LOCAL)
            self.emit_u16(slot)
        elif fs.is_local and fs.name == name:
            self.emit(Op.LOAD_SELF)
        else:
            idx = fs.resolve_capture(name)
            if idx >= 0:
                self.emit(Op.LOAD_CAPTURE)
                self.emit_byte(idx)
            else:
                self.emit(Op.LOAD_GLOBAL)
                self.emit_u16(self.sanb.add_global(name))

    def store_name(self, name):
        slot = self.fs.resolve_local(name)
        if slot >= 0:
            self.emit(Op.STORE_LOCAL)
            self.emit_u16(slot)
        else:
            self.emit(Op.STORE_GLOBAL)
            self.emit_u16(self.sanb.add_global(name))

    # ── Statements ──

    def compile_block(self, stmts):
        self.begin_scope()
        for s in stmts:
            self.compile_stmt(s)
        self.end_scope()

    def compile_stmt(self, stmt):
        self.mark_line(stmt.line, stmt.file)
        self.stmt_stack.append(stmt)
        self.compile_stmt_inner(stmt)
        self.stmt_stack.pop()
        if self.stmt_stack:
            self.mark_line(self.stmt_stack[-1].line, self.stmt_stack[-1].file)

    def compile_stmt_inner(self, stmt):
        if isinstance(stmt, DeclStmt):
            self.compile_expr(stmt.value)
            if self.at_top_level():
                self.emit(Op.STORE_GLOBAL)
                self.emit_u16(self.sanb.add_global(stmt.name))
            else:
                self.add_local(stmt.name)

        elif isinstance(stmt, AssignStmt):
            self.compile_expr(stmt.value)
            if isinstance(stmt.target, Ident):
                self.store_name(stmt.target.name)
            elif isinstance(stmt.target, IndexExpr):
                self.compile_expr(stmt.target.obj)
                self.compile_expr(stmt.target.index)
                self.emit(Op.INDEX_SET)
            else:
                raise CompileError(f"line {stmt.line}: cannot assign to this")

        elif isinstance(stmt, PrintStmt):
            self.compile_expr(stmt.value)
            self.emit(Op.PRINT)

        elif isinstance(stmt, ExitStmt):
            self.compile_expr(stmt.value)
            self.emit(Op.EXIT)

        elif isinstance(stmt, ReturnStmt):
            self.compile_expr(stmt.value)
            if self.fs.finallies:
                # run the open सर्वथा blocks first, keeping the value in a slot meanwhile
                fs = self.fs
                slot = self.add_local(' ret')
                self.run_finallies(0)
                fs.locals.pop()
                fs.local_count -= 1
                self.emit(Op.LOAD_LOCAL)
                self.emit_u16(slot)
            self.emit(Op.RETURN)

        elif isinstance(stmt, BreakStmt):
            loop = self.fs.loops[-1]
            closed = self.run_finallies(loop.try_depth)
            self.emit_scope_pops(loop.depth)
            self.emit_try_ends(loop, closed)
            loop.breaks.append(self.emit_jump(Op.JMP))

        elif isinstance(stmt, ContinueStmt):
            loop = self.fs.loops[-1]
            closed = self.run_finallies(loop.try_depth)
            self.emit_scope_pops(loop.depth)
            self.emit_try_ends(loop, closed)
            if loop.start is not None:
                self.emit_loop(loop.start)
            else:
                loop.continues.append(self.emit_jump(Op.JMP))

        elif isinstance(stmt, AppendStmt):
            self.compile_expr(stmt.lst)
            self.compile_expr(stmt.value)
            self.emit(Op.APPEND)

        elif isinstance(stmt, RemoveStmt):
            self.compile_expr(stmt.target)
            self.compile_expr(stmt.key)
            self.emit(Op.REMOVE)

        elif isinstance(stmt, IfStmt):
            self.compile_if(stmt)

        elif isinstance(stmt, WhileStmt):
            self.compile_while(stmt)

        elif isinstance(stmt, ForEachStmt):
            self.compile_foreach(stmt)

        elif isinstance(stmt, TryStmt):
            self.compile_try(stmt)

        elif isinstance(stmt, FuncDef):
            self.compile_funcdef(stmt)

        elif isinstance(stmt, TestBlock):
            pass   # run only by `sans परीक्षा`

        elif isinstance(stmt, ExprStmt):
            self.compile_expr(stmt.expr)
            self.emit(Op.POP)

        else:
            raise CompileError(f"Unknown statement: {type(stmt).__name__}")

    def compile_if(self, stmt: IfStmt):
        end_jumps = []
        branches = [(stmt.condition, stmt.body)] + list(stmt.elif_clauses)
        for k, (cond, body) in enumerate(branches):
            if k:   # an अथवा यदि condition is located on its own line
                self.mark_line(cond.line, stmt.file)
            self.compile_expr(cond)
            skip = self.emit_jump(Op.JMP_IF_FALSE)
            self.compile_block(body.stmts)
            self.mark_line(stmt.line, stmt.file)
            end_jumps.append(self.emit_jump(Op.JMP))
            self.patch_jump(skip)
        if stmt.else_body:
            self.compile_block(stmt.else_body.stmts)
        for j in end_jumps:
            self.patch_jump(j)

    def compile_while(self, stmt: WhileStmt):
        start = len(self.code)
        loop = Loop(start, self.fs.scope_depth, self.fs.try_depth)
        self.fs.loops.append(loop)
        self.compile_expr(stmt.condition)
        exit_jump = self.emit_jump(Op.JMP_IF_FALSE)
        self.compile_block(stmt.body.stmts)
        self.emit_loop(start)
        self.patch_jump(exit_jump)
        for b in loop.breaks:
            self.patch_jump(b)
        self.fs.loops.pop()

    def compile_foreach(self, stmt: ForEachStmt):
        self.begin_scope()
        self.compile_expr(stmt.iterable)
        iter_slot = self.add_local(' iter')
        self.emit(Op.PUSH_SMALL)
        self.emit_byte(0)
        idx_slot = self.add_local(' idx')

        start = len(self.code)
        loop = Loop(None, self.fs.scope_depth, self.fs.try_depth)
        self.fs.loops.append(loop)

        self.emit(Op.LOAD_LOCAL); self.emit_u16(idx_slot)
        self.emit(Op.LOAD_LOCAL); self.emit_u16(iter_slot)
        self.emit(Op.ITER_LEN)
        self.emit(Op.LT)
        exit_jump = self.emit_jump(Op.JMP_IF_FALSE)

        self.begin_scope()
        self.emit(Op.LOAD_LOCAL); self.emit_u16(iter_slot)
        self.emit(Op.LOAD_LOCAL); self.emit_u16(idx_slot)
        self.emit(Op.ITER_GET)
        self.add_local(stmt.var_name)
        for s in stmt.body.stmts:
            self.compile_stmt(s)
        self.end_scope()

        for c in loop.continues:
            self.patch_jump(c)
        self.emit(Op.LOAD_LOCAL); self.emit_u16(idx_slot)
        self.emit(Op.PUSH_SMALL); self.emit_byte(1)
        self.emit(Op.ADD)
        self.emit(Op.STORE_LOCAL); self.emit_u16(idx_slot)
        self.emit_loop(start)

        self.patch_jump(exit_jump)
        for b in loop.breaks:
            self.patch_jump(b)
        self.fs.loops.pop()
        self.end_scope()

    def emit_try_ends(self, loop, closed=0):
        for _ in range(self.fs.try_depth - loop.try_depth - closed):
            self.emit(Op.TRY_END)

    def run_finallies(self, try_depth):
        """Before a jump out of प्रयत्नः blocks opened above try_depth: close them, innermost
        first, running each one's सर्वथा body on the way."""
        fs = self.fs
        saved_depth, saved = fs.try_depth, fs.finallies
        for body, outside in reversed(saved):
            if outside < try_depth:
                break
            while fs.try_depth > outside:
                self.emit(Op.TRY_END)
                fs.try_depth -= 1
            fs.finallies = [f for f in saved if f[1] < outside]
            self.compile_block(body.stmts)
        closed = saved_depth - fs.try_depth
        fs.try_depth, fs.finallies = saved_depth, saved
        return closed

    def compile_try(self, stmt: TryStmt):
        fs = self.fs
        final = stmt.finally_body
        if final is not None:
            # प्रयत्नः ॥ A इति । [विफले …] सर्वथा ॥ C इति ।  is
            #   TRY_BEGIN F; (A with its विफले); TRY_END; C; JMP end
            #   F: C, then the error is thrown again from where it began.
            on_error = self.emit_jump(Op.TRY_BEGIN)
            fs.finallies.append((final, fs.try_depth))
            fs.try_depth += 1
        if stmt.handler is None:
            self.compile_block(stmt.body.stmts)
        else:
            handler = self.emit_jump(Op.TRY_BEGIN)
            fs.try_depth += 1
            self.compile_block(stmt.body.stmts)
            fs.try_depth -= 1
            self.emit(Op.TRY_END)
            done = self.emit_jump(Op.JMP)
            self.patch_jump(handler)
            # The VM unwinds to this statement's stack height and pushes the error value,
            # which becomes the handler's first local.
            self.begin_scope()
            self.add_local(stmt.var_name)
            for s in stmt.handler.stmts:
                self.compile_stmt(s)
            self.end_scope()
            self.patch_jump(done)
        if final is None:
            return
        fs.try_depth -= 1
        fs.finallies.pop()
        self.emit(Op.TRY_END)
        self.compile_block(final.stmts)
        end = self.emit_jump(Op.JMP)
        self.patch_jump(on_error)
        self.begin_scope()
        err = self.add_local(' err')
        self.emit(Op.ERR_LOC)
        loc = self.add_local(' loc')
        self.compile_block(final.stmts)
        self.emit(Op.LOAD_LOCAL)
        self.emit_u16(err)
        self.emit(Op.LOAD_LOCAL)
        self.emit_u16(loc)
        self.emit(Op.RETHROW)
        self.end_scope()
        self.patch_jump(end)

    def compile_funcdef(self, stmt: FuncDef):
        top_level = self.at_top_level()
        outer = self.fs
        self.fs = FuncState(outer, stmt.name, is_local=not top_level)
        self.fs.scope_depth = 1

        skip = self.emit_jump(Op.JMP)
        start = len(self.code)
        for p in stmt.params:
            self.add_local(p.binding)
        for s in stmt.body.stmts:
            self.compile_stmt(s)
        self.emit(Op.PUSH_SMALL)
        self.emit_byte(0)
        self.emit(Op.RETURN)
        end = len(self.code)
        inner = self.fs
        self.fs = outer
        self.patch_jump(skip)

        self.sanb.functions.append(FuncInfo(
            name_idx=self.sanb.add_string(split_storage(stmt.name)[1]), arity=len(stmt.params),
            locals_count=inner.max_local_count, code_offset=start,
            code_length=end - start))
        fn_idx = len(self.sanb.functions) - 1

        for _, kind, index in inner.captures:
            if kind == 'local':
                self.emit(Op.LOAD_LOCAL)
                self.emit_u16(index)
            elif kind == 'capture':
                self.emit(Op.LOAD_CAPTURE)
                self.emit_byte(index)
            else:
                self.emit(Op.LOAD_SELF)
        self.emit(Op.MAKE_FUNC)
        self.emit_u16(fn_idx)
        self.emit_byte(len(inner.captures))
        if top_level:
            self.emit(Op.STORE_GLOBAL)
            self.emit_u16(self.sanb.add_global(stmt.name))
        else:
            self.add_local(stmt.name)

    # ── Expressions ──

    def compile_expr(self, expr):
        if isinstance(expr, IntLit):
            if -128 <= expr.value <= 127:
                self.emit(Op.PUSH_SMALL)
                self.emit_byte(expr.value)
            else:
                self.emit(Op.PUSH_INT)
                self.emit_i64(expr.value)

        elif isinstance(expr, DecLit):
            self.emit(Op.PUSH_DEC)
            self.emit_u16(self.sanb.add_string(expr.text))

        elif isinstance(expr, StrLit):
            self.emit(Op.PUSH_STR)
            self.emit_u16(self.sanb.add_string(expr.value))

        elif isinstance(expr, BoolLit):
            self.emit(Op.PUSH_TRUE if expr.value else Op.PUSH_FALSE)

        elif isinstance(expr, Ident):
            self.load_name(expr.name)

        elif isinstance(expr, ListExpr):
            for e in expr.elements:
                self.compile_expr(e)
            self.emit(Op.LIST_NEW)
            self.emit_u16(len(expr.elements))

        elif isinstance(expr, MapExpr):
            for k, v in zip(expr.keys, expr.values):
                self.compile_expr(k)
                self.compile_expr(v)
            self.emit(Op.MAP_NEW)
            self.emit_u16(len(expr.keys))

        elif isinstance(expr, BinOp):
            self.compile_binop(expr)

        elif isinstance(expr, UnaryOp):
            self.compile_expr(expr.operand)
            self.emit(Op.NEG if expr.op == '-' else Op.NOT)

        elif isinstance(expr, CallExpr):
            for a in expr.args:
                self.compile_expr(a)
            if isinstance(expr.func, Ident) and expr.func.name in BUILTIN_OPS:
                self.emit(BUILTIN_OPS[expr.func.name])
            else:
                self.compile_expr(expr.func)
                self.emit(Op.CALL)
                self.emit_byte(len(expr.args))

        elif isinstance(expr, IndexExpr):
            self.compile_expr(expr.obj)
            self.compile_expr(expr.index)
            self.emit(Op.INDEX_GET)

        elif isinstance(expr, PropExpr):
            self.compile_expr(expr.obj)
            for a in expr.args or []:
                self.compile_expr(a)
            self.emit(Op.PROP_GET)
            self.emit_u16(self.sanb.add_string(expr.prop))
            self.emit_byte(len(expr.args or []))

        elif isinstance(expr, FileReadExpr):
            self.compile_expr(expr.path)
            self.emit(Op.FILE_READ)

        else:
            raise CompileError(f"Unknown expression: {type(expr).__name__}")

    def compile_binop(self, expr: BinOp):
        if expr.op in ('च', 'वा'):
            # Both always yield सत्य/असत्य; the right side runs only when needed.
            self.compile_expr(expr.left)
            short = self.emit_jump(Op.JMP_IF_FALSE if expr.op == 'च' else Op.JMP_IF_TRUE)
            self.compile_expr(expr.right)
            self.emit(Op.NOT)
            self.emit(Op.NOT)
            done = self.emit_jump(Op.JMP)
            self.patch_jump(short)
            self.emit(Op.PUSH_FALSE if expr.op == 'च' else Op.PUSH_TRUE)
            self.patch_jump(done)
            return
        self.compile_expr(expr.left)
        self.compile_expr(expr.right)
        if expr.op not in BINARY_OPS:
            raise CompileError(f"Unknown binop: {expr.op}")
        self.emit(BINARY_OPS[expr.op])
