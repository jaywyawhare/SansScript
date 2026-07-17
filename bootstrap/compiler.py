"""SansScript v2 Bytecode Compiler — AST to .sanb bytecode."""

import sys
import struct
from ast_nodes import *
from bytecode import Op, FuncInfo, SanbFile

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


class CompileError(Exception):
    pass


class Local:
    def __init__(self, name: str, slot: int, depth: int):
        self.name = name
        self.slot = slot
        self.depth = depth


class Compiler:
    def __init__(self):
        self.sanb = SanbFile()
        self.code = bytearray()
        self.locals_stack: list[Local] = []
        self.local_count = 0
        self.max_local_count = 0
        self.scope_depth = 0
        self.func_stack = []  # stack of (code, locals_stack, local_count, max_local_count, scope_depth)
        self.loop_stack = []  # stack of (break_patches, continue_target)
        self.pragmas: list[str] = []  # active pragmas from program

    def compile(self, program: Program) -> SanbFile:
        self.pragmas = getattr(program, 'pragmas', [])
        # Compile top-level as implicit function (entry point)
        entry_start = len(self.code)
        for stmt in program.stmts:
            self.compile_stmt(stmt)
        self.emit(Op.HALT)

        # Create entry function (append, don't insert, to preserve indices)
        entry_fn = FuncInfo(
            name_idx=self.sanb.add_string('__main__'),
            arity=0,
            locals_count=self.max_local_count,
            code_offset=entry_start,
            code_length=len(self.code) - entry_start,
        )
        entry_idx = len(self.sanb.functions)
        self.sanb.functions.append(entry_fn)
        self.sanb.entry_point = entry_idx
        self.sanb.code = self.code
        return self.sanb

    # ── Emit helpers ──

    def emit(self, op: Op):
        self.code.append(op)

    def emit_byte(self, b: int):
        self.code.append(b & 0xFF)

    def emit_u16(self, v: int):
        self.code.extend(struct.pack('<H', v))

    def emit_i32(self, v: int):
        self.code.extend(struct.pack('<i', v))

    def emit_i64(self, v: int):
        self.code.extend(struct.pack('<q', v))

    def emit_u32(self, v: int):
        self.code.extend(struct.pack('<I', v))

    def current_offset(self) -> int:
        return len(self.code)

    def emit_jump(self, op: Op) -> int:
        """Emit a jump instruction with a placeholder offset. Returns patch position."""
        self.emit(op)
        pos = self.current_offset()
        self.emit_i32(0)  # placeholder
        return pos

    def patch_jump(self, pos: int, target: int = None):
        """Patch a jump at `pos` to point to `target` (or current offset)."""
        if target is None:
            target = self.current_offset()
        offset = target - (pos + 4)  # relative to after the operand
        struct.pack_into('<i', self.code, pos, offset)

    # ── Scope / locals ──

    def begin_scope(self):
        self.scope_depth += 1

    def end_scope(self):
        while self.locals_stack and self.locals_stack[-1].depth == self.scope_depth:
            self.locals_stack.pop()
            self.local_count -= 1
            self.emit(Op.POP)
        self.scope_depth -= 1

    def add_local(self, name: str) -> int:
        slot = self.local_count
        self.locals_stack.append(Local(name, slot, self.scope_depth))
        self.local_count += 1
        if self.local_count > self.max_local_count:
            self.max_local_count = self.local_count
        return slot

    def resolve_local(self, name: str) -> int:
        for i in range(len(self.locals_stack) - 1, -1, -1):
            if self.locals_stack[i].name == name:
                return self.locals_stack[i].slot
        return -1

    def _emit_scope_pops(self, target_depth: int):
        """Emit POP instructions for all locals deeper than target_depth."""
        for i in range(len(self.locals_stack) - 1, -1, -1):
            if self.locals_stack[i].depth > target_depth:
                self.emit(Op.POP)
            else:
                break

    # ── Statement compilation ──

    def compile_stmt(self, stmt):
        if isinstance(stmt, DeclStmt):
            self.compile_expr(stmt.value)
            if self.scope_depth == 0:
                slot = self.sanb.add_global(stmt.name)
                self.emit(Op.STORE_GLOBAL)
                self.emit_u16(slot)
            else:
                self.add_local(stmt.name)
                # value is already on stack, becomes the local

        elif isinstance(stmt, AssignStmt):
            self.compile_expr(stmt.value)
            if isinstance(stmt.target, Ident):
                slot = self.resolve_local(stmt.target.name)
                if slot >= 0:
                    self.emit(Op.STORE_LOCAL)
                    self.emit_u16(slot)
                else:
                    gslot = self.sanb.add_global(stmt.target.name)
                    self.emit(Op.STORE_GLOBAL)
                    self.emit_u16(gslot)
            elif isinstance(stmt.target, IndexExpr):
                # stack: value
                # need: obj, index, value -> INDEX_SET
                # reorder: compile obj, index, then the value is already below
                # Actually let's re-emit: obj, index, value, INDEX_SET
                # We already have value on stack. Save it via local? No, just recompile.
                # Let's pop value, push obj, index, value
                # Simpler: compile target obj, index first, then value, then INDEX_SET
                # But value is already compiled... We need to restructure.
                # Easiest: use DUP or just recompile.
                # Actually let's just change order: compile obj, index, value, INDEX_SET
                # We need to remove the already-emitted value compile.
                # This is a bit awkward. Let's use a different approach:
                # Compile as: obj, index, value, INDEX_SET
                # We already pushed value. Let's pop it and redo.
                # Better: just handle this specially from the start.
                # For now, let's emit value first, then obj and index, then swap.
                # Stack: [value]
                self.compile_expr(stmt.target.obj)    # [value, obj]
                self.compile_expr(stmt.target.index)  # [value, obj, index]
                self.emit(Op.INDEX_SET)               # consumes all three
            else:
                raise CompileError("Invalid assignment target")

        elif isinstance(stmt, PrintStmt):
            self.compile_expr(stmt.value)
            self.emit(Op.PRINT)

        elif isinstance(stmt, ExitStmt):
            self.compile_expr(stmt.value)
            self.emit(Op.EXIT)

        elif isinstance(stmt, ReturnStmt):
            self.compile_expr(stmt.value)
            self.emit(Op.RETURN)

        elif isinstance(stmt, BreakStmt):
            if not self.loop_stack:
                raise CompileError("विरम्यताम् outside of loop")
            # Pop locals from inner scopes before jumping
            self._emit_scope_pops(self.loop_stack[-1][2])
            patch = self.emit_jump(Op.JMP)
            self.loop_stack[-1][0].append(patch)

        elif isinstance(stmt, ContinueStmt):
            if not self.loop_stack:
                raise CompileError("अनुवर्त्यताम् outside of loop")
            # Pop locals from inner scopes before jumping back
            self._emit_scope_pops(self.loop_stack[-1][2])
            # Jump back to loop start
            self.emit(Op.LOOP)
            offset = self.current_offset() + 4 - self.loop_stack[-1][1]
            self.emit_i32(-offset)

        elif isinstance(stmt, AppendStmt):
            self.compile_expr(stmt.lst)
            self.compile_expr(stmt.value)
            self.emit(Op.APPEND)

        elif isinstance(stmt, IfStmt):
            self.compile_if(stmt)

        elif isinstance(stmt, WhileStmt):
            self.compile_while(stmt)

        elif isinstance(stmt, ForEachStmt):
            self.compile_foreach(stmt)

        elif isinstance(stmt, FuncDef):
            self.compile_funcdef(stmt)

        elif isinstance(stmt, ExprStmt):
            self.compile_expr(stmt.expr)
            self.emit(Op.POP)

        else:
            raise CompileError(f"Unknown statement: {type(stmt).__name__}")

    def compile_if(self, stmt: IfStmt):
        self.compile_expr(stmt.condition)
        false_jump = self.emit_jump(Op.JMP_IF_FALSE)

        self.begin_scope()
        for s in stmt.body.stmts:
            self.compile_stmt(s)
        self.end_scope()

        # After true branch, jump to end
        end_jumps = []
        end_jumps.append(self.emit_jump(Op.JMP))

        self.patch_jump(false_jump)

        for econd, ebody in stmt.elif_clauses:
            self.compile_expr(econd)
            next_false = self.emit_jump(Op.JMP_IF_FALSE)
            self.begin_scope()
            for s in ebody.stmts:
                self.compile_stmt(s)
            self.end_scope()
            end_jumps.append(self.emit_jump(Op.JMP))
            self.patch_jump(next_false)

        if stmt.else_body:
            self.begin_scope()
            for s in stmt.else_body.stmts:
                self.compile_stmt(s)
            self.end_scope()

        for ej in end_jumps:
            self.patch_jump(ej)

    def compile_while(self, stmt: WhileStmt):
        loop_start = self.current_offset()
        break_patches = []
        self.loop_stack.append((break_patches, loop_start, self.scope_depth))

        self.compile_expr(stmt.condition)
        exit_jump = self.emit_jump(Op.JMP_IF_FALSE)

        self.begin_scope()
        for s in stmt.body.stmts:
            self.compile_stmt(s)
        self.end_scope()

        # Loop back
        self.emit(Op.LOOP)
        offset = self.current_offset() + 4 - loop_start
        self.emit_i32(-offset)

        self.patch_jump(exit_jump)

        # Patch breaks
        for bp in break_patches:
            self.patch_jump(bp)

        self.loop_stack.pop()

    def compile_foreach(self, stmt: ForEachStmt):
        # Compile iterable, then iterate with index
        # Push iterable, push index=0
        self.compile_expr(stmt.iterable)  # [iterable]
        # Store iterable in a local
        self.begin_scope()
        iter_slot = self.add_local('__iter__')
        # Push 0 as index
        self.emit(Op.PUSH_SMALL)
        self.emit_byte(0)
        idx_slot = self.add_local('__idx__')

        loop_start = self.current_offset()
        break_patches = []
        self.loop_stack.append((break_patches, loop_start, self.scope_depth))

        # Check: idx < len(iterable)
        self.emit(Op.LOAD_LOCAL)
        self.emit_u16(idx_slot)
        self.emit(Op.LOAD_LOCAL)
        self.emit_u16(iter_slot)
        self.emit(Op.LEN)
        self.emit(Op.LT)
        exit_jump = self.emit_jump(Op.JMP_IF_FALSE)

        # Get current element: iterable[idx]
        self.begin_scope()  # inner scope for loop var + body locals
        self.emit(Op.LOAD_LOCAL)
        self.emit_u16(iter_slot)
        self.emit(Op.LOAD_LOCAL)
        self.emit_u16(idx_slot)
        self.emit(Op.INDEX_GET)
        var_slot = self.add_local(stmt.var_name)

        # Body
        for s in stmt.body.stmts:
            self.compile_stmt(s)

        # end_scope pops loop var AND any body-declared locals
        self.end_scope()

        # Increment index: idx = idx + 1
        self.emit(Op.LOAD_LOCAL)
        self.emit_u16(idx_slot)
        self.emit(Op.PUSH_SMALL)
        self.emit_byte(1)
        self.emit(Op.ADD)
        self.emit(Op.STORE_LOCAL)
        self.emit_u16(idx_slot)

        # Loop back
        self.emit(Op.LOOP)
        offset = self.current_offset() + 4 - loop_start
        self.emit_i32(-offset)

        self.patch_jump(exit_jump)
        for bp in break_patches:
            self.patch_jump(bp)
        self.loop_stack.pop()

        self.end_scope()

    def compile_funcdef(self, stmt: FuncDef):
        # Save current state (keep same code buffer for correct offsets with nesting)
        saved = (self.locals_stack, self.local_count, self.max_local_count, self.scope_depth)
        self.func_stack.append(saved)

        self.locals_stack = []
        self.local_count = 0
        self.max_local_count = 0
        self.scope_depth = 1  # so body declarations become locals, not globals

        # Emit jump over function body
        skip_jump = self.emit_jump(Op.JMP)
        func_offset = self.current_offset()

        # Validate kāraka-vibhakti consistency
        if validate_params_karaka and PANINI_AVAILABLE:
            param_nodes = [p for p in stmt.params if isinstance(p, Param)]
            if param_nodes:
                warnings = validate_params_karaka(param_nodes)
                is_strict = 'strict' in self.pragmas
                for w in warnings:
                    if is_strict:
                        raise CompileError(w)
                    else:
                        print(f"चेतावनी: {w}", file=sys.stderr)

        # Valency frame validation (Phase 5)
        if validate_call_frame and PANINI_AVAILABLE and 'strict' in self.pragmas:
            param_nodes = [p for p in stmt.params if isinstance(p, Param)]
            if param_nodes:
                valency_warnings = validate_call_frame(stmt.name, param_nodes)
                for w in valency_warnings:
                    print(f"वैधता चेतावनी: {w}", file=sys.stderr)

        # Parameters become locals
        for p in stmt.params:
            # Support both str params (backward compat) and Param nodes
            param_name = p.stem if isinstance(p, Param) else p
            self.add_local(param_name)

        # Body
        for s in stmt.body.stmts:
            self.compile_stmt(s)

        # Implicit return 0
        self.emit(Op.PUSH_SMALL)
        self.emit_byte(0)
        self.emit(Op.RETURN)

        func_end = self.current_offset()
        func_locals = self.max_local_count

        self.patch_jump(skip_jump)

        # Restore
        self.locals_stack, self.local_count, self.max_local_count, self.scope_depth = self.func_stack.pop()

        # Register function
        name_idx = self.sanb.add_string(stmt.name)
        fn_info = FuncInfo(
            name_idx=name_idx,
            arity=len(stmt.params),
            locals_count=func_locals,
            code_offset=func_offset,
            code_length=func_end - func_offset,
        )
        fn_idx = len(self.sanb.functions)
        self.sanb.functions.append(fn_info)

        # Store function reference as global
        # Push function index, store as global
        self.emit(Op.PUSH_SMALL)
        self.emit_byte(fn_idx & 0xFF)
        gslot = self.sanb.add_global(stmt.name)
        self.emit(Op.STORE_GLOBAL)
        self.emit_u16(gslot)

    # ── Expression compilation ──

    def compile_expr(self, expr):
        if isinstance(expr, IntLit):
            if -128 <= expr.value <= 127:
                self.emit(Op.PUSH_SMALL)
                self.emit_byte(expr.value & 0xFF)
            else:
                self.emit(Op.PUSH_INT)
                self.emit_i64(expr.value)

        elif isinstance(expr, StrLit):
            idx = self.sanb.add_string(expr.value)
            self.emit(Op.PUSH_STR)
            self.emit_u16(idx)

        elif isinstance(expr, BoolLit):
            self.emit(Op.PUSH_TRUE if expr.value else Op.PUSH_FALSE)

        elif isinstance(expr, Ident):
            slot = self.resolve_local(expr.name)
            if slot >= 0:
                self.emit(Op.LOAD_LOCAL)
                self.emit_u16(slot)
            else:
                # In strict mode, emit samasa diagnostic if name looks like a compound
                if 'strict' in self.pragmas and format_compound_suggestion:
                    suggestion = format_compound_suggestion(expr.name)
                    if suggestion:
                        print(f"चेतावनी: L{getattr(expr, 'line', '?')}: "
                              f"'{expr.name}' resolved as global. {suggestion}",
                              file=sys.stderr)
                gslot = self.sanb.add_global(expr.name)
                self.emit(Op.LOAD_GLOBAL)
                self.emit_u16(gslot)

        elif isinstance(expr, ListExpr):
            for e in expr.elements:
                self.compile_expr(e)
            self.emit(Op.LIST_NEW)
            self.emit_u16(len(expr.elements))

        elif isinstance(expr, BinOp):
            self.compile_binop(expr)

        elif isinstance(expr, UnaryOp):
            self.compile_expr(expr.operand)
            if expr.op == '-':
                self.emit(Op.NEG)
            elif expr.op == 'न':
                self.emit(Op.NOT)

        elif isinstance(expr, CallExpr):
            if isinstance(expr.func, Ident) and expr.func.name == '__split__':
                for a in expr.args:
                    self.compile_expr(a)
                self.emit(Op.SPLIT)
                return
            # Built-in function dispatch
            if isinstance(expr.func, Ident):
                builtin_op = {
                    'सञ्चिका_पढ़': (Op.FILE_READ, 1),
                    'सञ्चिका_लिख': (Op.FILE_WRITE, 2),
                    'प्रकार': (Op.TYPE_OF, 1),
                    'बाइट_मान': (Op.STR_BYTE, 2),
                    'बाइट_दीर्घता': (Op.STR_BYTE_LEN, 1),
                    'बाइट_पाठ': (Op.BYTES_TO_STR, 1),
                    'तर्काः': (Op.ARGV, 0),
                    'त्रुटि': (Op.ERROR, 1),
                    'वर्ण': (Op.STR_CHAR, 2),
                    'अंकवर्ण': (Op.FROMCHARCODE, 1),
                    'वर्णाङ्क': (Op.CHARCODE, 1),
                    'पाठ_अभि': (Op.TO_STR, 1),
                    'अभि_पाठ': (Op.TO_INT, 1),
                    'विभक्ति': (Op.VIBHAKTI, 1),
                    'सन्धि': (Op.SANDHI, 2),
                    'क्रियारूप': (Op.VERB_FORM, 1),
                    'समास': (Op.SAMASA, 1),
                }.get(expr.func.name)
                if builtin_op:
                    op, expected_argc = builtin_op
                    for a in expr.args:
                        self.compile_expr(a)
                    self.emit(op)
                    return
            for a in expr.args:
                self.compile_expr(a)
            self.compile_expr(expr.func)
            self.emit(Op.CALL)
            self.emit_byte(len(expr.args))

        elif isinstance(expr, IndexExpr):
            self.compile_expr(expr.obj)
            self.compile_expr(expr.index)
            self.emit(Op.INDEX_GET)

        elif isinstance(expr, PropExpr):
            self.compile_expr(expr.obj)
            if expr.args is not None:
                for a in expr.args:
                    self.compile_expr(a)
            name_idx = self.sanb.add_string(expr.prop)
            self.emit(Op.PROP_GET)
            self.emit_u16(name_idx)
            argc = len(expr.args) if expr.args else 0
            self.emit_byte(argc)

        elif isinstance(expr, FileReadExpr):
            self.compile_expr(expr.path)
            self.emit(Op.FILE_READ)

        else:
            raise CompileError(f"Unknown expression: {type(expr).__name__}")

    def compile_binop(self, expr: BinOp):
        # Short-circuit for logical ops
        if expr.op == 'च':
            self.compile_expr(expr.left)
            self.emit(Op.DUP)
            false_jump = self.emit_jump(Op.JMP_IF_FALSE)
            self.emit(Op.POP)  # discard truthy left, evaluate right
            self.compile_expr(expr.right)
            self.patch_jump(false_jump)
            # if left was falsy: DUP'd copy remains as result
            # if left was truthy: right result is on stack
            return
        if expr.op == 'वा':
            self.compile_expr(expr.left)
            self.emit(Op.DUP)
            true_jump = self.emit_jump(Op.JMP_IF_TRUE)
            self.emit(Op.POP)  # discard falsy left, evaluate right
            self.compile_expr(expr.right)
            self.patch_jump(true_jump)
            # if left was truthy: DUP'd copy remains as result
            # if left was falsy: right result is on stack
            return

        self.compile_expr(expr.left)
        self.compile_expr(expr.right)

        ops = {
            '+': Op.ADD, '-': Op.SUB, '*': Op.MUL, '/': Op.DIV, '%': Op.MOD,
            '==': Op.EQ, '!=': Op.NEQ, '<': Op.LT, '>': Op.GT,
            '<=': Op.LTE, '>=': Op.GTE,
        }
        if expr.op in ops:
            self.emit(ops[expr.op])
        else:
            raise CompileError(f"Unknown binop: {expr.op}")
