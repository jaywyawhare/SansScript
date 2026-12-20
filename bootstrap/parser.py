"""SansScript Parser — recursive descent, SOV word order."""

from typing import List, Optional
from lexer import KEYWORDS, SYMBOLS, Token, TT
from ast_nodes import *

from sans_builtins import located, split_vibhakti

KARAKA_VIBHAKTI = {
    'कर्तृ': 'प्रथमा', 'कर्म': 'द्वितीया', 'करण': 'तृतीया', 'सम्प्रदान': 'चतुर्थी',
    'अपादान': 'पञ्चमी', 'सम्बन्ध': 'षष्ठी', 'अधिकरण': 'सप्तमी',
}

# Verb frames checked under #!कठोरम्: a function named after a root must declare these kārakas.
VALENCY = {
    'पठ्': ['कर्म'], 'दा': ['कर्म', 'सम्प्रदान'], 'कृ': ['कर्म'], 'वद्': ['कर्म'], 'दृश्': ['कर्म'],
    'श्रु': ['कर्म'], 'मुद्र्': ['कर्म'], 'युज्': ['कर्म'], 'भज्': ['कर्म'], 'लिख्': ['कर्म'],
    'नी': ['कर्म'], 'ज्ञा': ['कर्म'],
}


# English names of the grammatical cases, for error messages.
VIBHAKTI_ENGLISH = {
    'प्रथमा': 'nominative', 'द्वितीया': 'accusative', 'तृतीया': 'instrumental', 'चतुर्थी': 'dative',
    'पञ्चमी': 'ablative', 'षष्ठी': 'genitive', 'सप्तमी': 'locative',
}

TOKEN_NAMES = {TT.INT: 'a number', TT.DECIMAL: 'a decimal', TT.STRING: 'text', TT.IDENT: 'a name', TT.EOF: 'end of file',
               TT.PRAGMA: 'a pragma'}


def describe_expected(tt):
    if tt in TOKEN_NAMES:
        return TOKEN_NAMES[tt]
    return f"'{SYMBOLS.get(tt) or next(w for w, t in KEYWORDS.items() if t == tt)}'"


def describe_found(tok):
    return 'end of file' if tok.type == TT.EOF else f"'{tok.value}'"


class ParseError(Exception):
    def __init__(self, msg, token=None, file=''):
        super().__init__(located(file, token.line if token else 0, msg))
        self.token = token
        self.line, self.file = (token.line if token else 0), file


def module_alias(path):
    """The name an imported file is known by: its file name without .sans."""
    name = path.rsplit('/', 1)[-1]
    return name.removesuffix('.sans')


HIDDEN = '·'   # starts the names of values the desugarings keep; no program can write it


class Parser:
    def __init__(self, tokens: List[Token], file='', module='', aliases=None):
        self.tokens = tokens
        self.pos = 0
        self.strict = False
        self.file = file      # import path of this file, '' for the main program
        self.module = module  # name this file is imported as, '' for the main program
        self.aliases = aliases if aliases is not None else set()   # files this one imports
        self.depth = 0        # blocks open around the statement being parsed
        self.hidden_count = 0

    def hidden(self):
        self.hidden_count += 1
        return f"{HIDDEN}{self.hidden_count}"

    def node(self, cls, line, **fields):
        """A statement made by a desugaring, placed like the statement it came from."""
        return cls(line=line, file=self.file, module=self.module, **fields)

    def error(self, msg, tok):
        return ParseError(msg, tok, self.file)

    def peek(self) -> Token:
        return self.tokens[self.pos]

    def at(self, *types) -> bool:
        return self.peek().type in types

    def advance(self) -> Token:
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def expect(self, tt: TT, msg: str = '') -> Token:
        tok = self.peek()
        if tok.type != tt:
            raise self.error(f"expected {describe_expected(tt)}, found {describe_found(tok)}", tok)
        return self.advance()

    def match(self, *types) -> Optional[Token]:
        if self.peek().type in types:
            return self.advance()
        return None

    # ── Program ──

    def parse(self) -> Program:
        pragmas = []
        # Collect leading pragmas
        stmts = []
        while not self.at(TT.EOF):
            if self.at(TT.PRAGMA):
                pragmas.append(self.advance().value)
                self.strict = self.strict or pragmas[-1] == 'कठोरम्'
                continue
            if self.at(TT.ANTE):
                raise self.error("'अन्ते' only inside a block", self.peek())
            if self.at(TT.PARIKSHA):
                stmts.append(self.parse_test())
                continue
            self.add_stmts(stmts, self.parse_stmt())
        return Program(stmts=stmts, pragmas=pragmas, line=1)

    @staticmethod
    def add_stmts(stmts, parsed):
        """A desugaring can turn one statement into several."""
        stmts.extend(parsed if isinstance(parsed, list) else [parsed])

    def parse_test(self):
        tok = self.expect(TT.PARIKSHA)
        name = self.expect(TT.STRING)
        self.expect(TT.DOUBLE_DANDA)
        body = self.parse_block()
        self.expect(TT.ITI)
        self.expect(TT.DANDA)
        return self.node(TestBlock, tok.line, name=name.value, body=body)

    # ── Statements ──

    def parse_stmt(self):
        stmt = self.parse_stmt_inner()
        for st in stmt if isinstance(stmt, list) else [stmt]:
            st.file, st.module = self.file, self.module
        return stmt

    def parse_stmt_inner(self):
        tok = self.peek()

        if tok.type in (TT.MAAN, TT.NITYA):
            return self.parse_decl()
        if tok.type == TT.PARIKSHA:
            raise self.error("'परीक्षा' only at the top level of a file", tok)
        if tok.type == TT.YADI:
            return self.parse_if()
        if tok.type == TT.YAAVAT:
            return self.parse_while()
        if tok.type == TT.PRATYEKAM:
            return self.parse_foreach()
        if tok.type == TT.KRIYA:
            return self.parse_funcdef()
        if tok.type == TT.PRAYATNAH:
            return self.parse_try()
        if tok.type == TT.VIRAMYATAAM:
            self.advance()
            self.expect(TT.DANDA)
            return BreakStmt(line=tok.line)
        if tok.type == TT.ANUVARTYATAAM:
            self.advance()
            self.expect(TT.DANDA)
            return ContinueStmt(line=tok.line)

        # Everything else: parse an expression-led statement
        return self.parse_expr_stmt()

    def parse_decl(self):
        tok = self.advance()
        const = tok.type == TT.NITYA
        if self.at(TT.LBRACKET, TT.LBRACE):
            pattern = self.parse_pattern()
            expr = self.parse_expr()
            self.expect(TT.BHAVATU)
            self.expect(TT.DANDA)
            return self.unpack(pattern, expr, tok.line, const)
        name_tok = self.expect(TT.IDENT)
        expr = self.parse_expr()
        self.expect(TT.BHAVATU)
        self.expect(TT.DANDA)
        return DeclStmt(name=name_tok.value, value=expr, const=const, line=tok.line)

    def parse_if(self):
        tok = self.expect(TT.YADI)
        cond = self.parse_expr()
        self.expect(TT.TARHI)
        self.expect(TT.DOUBLE_DANDA)
        body = self.parse_block()
        self.expect(TT.ITI)
        self.expect(TT.DANDA)

        elif_clauses = []
        else_body = None

        while self.at(TT.ATHAVA):
            self.advance()
            self.expect(TT.YADI)
            econd = self.parse_expr()
            self.expect(TT.TARHI)
            self.expect(TT.DOUBLE_DANDA)
            ebody = self.parse_block()
            self.expect(TT.ITI)
            self.expect(TT.DANDA)
            elif_clauses.append((econd, ebody))

        if self.at(TT.ANYATHA):
            self.advance()
            self.expect(TT.DOUBLE_DANDA)
            else_body = self.parse_block()
            self.expect(TT.ITI)
            self.expect(TT.DANDA)

        return IfStmt(condition=cond, body=body, elif_clauses=elif_clauses,
                       else_body=else_body, line=tok.line)

    def parse_while(self):
        tok = self.expect(TT.YAAVAT)
        cond = self.parse_expr()
        self.expect(TT.DOUBLE_DANDA)
        body = self.parse_block()
        self.expect(TT.ITI)
        self.expect(TT.DANDA)
        return WhileStmt(condition=cond, body=body, line=tok.line)

    def parse_foreach(self):
        tok = self.expect(TT.PRATYEKAM)
        iterable = self.parse_expr()
        self.expect(TT.E)
        if self.at(TT.LBRACKET, TT.LBRACE):
            pattern = self.parse_pattern()
            body = self.parse_loop_body()
            var = self.hidden()
            check, binds = self.pattern_stmts(pattern, var, [], tok.line, "cannot unpack ")
            body.stmts = check + binds + body.stmts
            return ForEachStmt(iterable=iterable, var_name=var, body=body, line=tok.line)
        var_tok = self.expect(TT.IDENT)
        if not self.match(TT.COMMA):
            body = self.parse_loop_body()
            return ForEachStmt(iterable=iterable, var_name=var_tok.value, body=body, line=tok.line)
        # प्रत्येकम् X ए क्र, व: the position (a map's key) and the element (its value).
        if not self.at(TT.LBRACKET, TT.LBRACE):
            val_tok = self.expect(TT.IDENT)
            body = self.parse_loop_body()
            return self.foreach_pair(iterable, var_tok.value, val_tok.value, body, tok.line)
        pattern = self.parse_pattern()
        body = self.parse_loop_body()
        var = self.hidden()
        check, binds = self.pattern_stmts(pattern, var, [], tok.line, "cannot unpack ")
        body.stmts = check + binds + body.stmts
        return self.foreach_pair(iterable, var_tok.value, var, body, tok.line)

    def parse_loop_body(self):
        self.expect(TT.DOUBLE_DANDA)
        body = self.parse_block()
        self.expect(TT.ITI)
        self.expect(TT.DANDA)
        return body

    def foreach_pair(self, iterable, pos_name, val_name, body, line):
        seq, count, item = self.hidden(), self.hidden(), self.hidden()
        n = lambda name: Ident(name=name, line=line)
        is_map = BinOp(op='==', left=CallExpr(func=n('प्रकार'), args=[n(seq)], karakas=[''], line=line),
                       right=StrLit(value='कोशः', line=line), line=line)
        prelude = [
            self.node(AssignStmt, line, target=n(count), value=BinOp(op='+', left=n(count), right=IntLit(value=1, line=line), line=line)),
            self.node(DeclStmt, line, name=pos_name, value=n(count)),
            self.node(DeclStmt, line, name=val_name, value=n(item)),
            self.node(IfStmt, line, condition=is_map, body=Block(stmts=[
                self.node(AssignStmt, line, target=n(pos_name), value=n(item)),
                self.node(AssignStmt, line, target=n(val_name), value=IndexExpr(obj=n(seq), index=n(item), line=line)),
            ], line=line), elif_clauses=[], else_body=None),
        ]
        body.stmts = prelude + body.stmts
        loop = self.node(ForEachStmt, line, iterable=n(seq), var_name=item, body=body)
        return self.scoped([
            self.node(DeclStmt, line, name=seq, value=iterable),
            self.node(DeclStmt, line, name=count, value=UnaryOp(op='-', operand=IntLit(value=1, line=line), line=line)),
            loop,
        ], line)

    def scoped(self, stmts, line):
        """The statements in a block of their own, so their names end with it."""
        return self.node(IfStmt, line, condition=BoolLit(value=True, line=line),
                         body=Block(stmts=stmts, line=line), elif_clauses=[], else_body=None)

    def parse_try(self):
        tok = self.expect(TT.PRAYATNAH)
        self.expect(TT.DOUBLE_DANDA)
        body = self.parse_block()
        self.expect(TT.ITI)
        self.expect(TT.DANDA)
        var_name, handler, final = '', None, None
        if not self.at(TT.VIPHALE, TT.SARVATHA):
            raise self.error(f"expected 'विफले' or 'सर्वथा' after 'प्रयत्नः', found {describe_found(self.peek())}", self.peek())
        if self.match(TT.VIPHALE):
            var_name = self.expect(TT.IDENT).value
            handler = self.parse_loop_body()
        if self.match(TT.SARVATHA):
            final = self.parse_loop_body()
        return TryStmt(body=body, var_name=var_name, handler=handler, finally_body=final, line=tok.line)

    def parse_funcdef(self):
        tok = self.expect(TT.KRIYA)
        name_tok = self.expect(TT.IDENT)
        self.expect(TT.LPAREN)
        params = []
        if not self.at(TT.RPAREN):
            params.append(self.parse_param())
            while self.match(TT.COMMA):
                params.append(self.parse_param())
        self.expect(TT.RPAREN)
        if self.strict:
            declared = {p.karaka for p in params}
            if declared - {''}:
                for need in VALENCY.get(name_tok.value, []):
                    if need not in declared:
                        raise self.error(f"'{name_tok.value}' must declare a {need} parameter", name_tok)
        self.expect(TT.DOUBLE_DANDA)
        body = self.parse_block()
        self.expect(TT.ITI)
        self.expect(TT.DANDA)
        return FuncDef(name=name_tok.value, params=params, body=body, line=tok.line)

    def parse_param(self):
        """Parse a function parameter with optional vibhakti detection and @kāraka annotation.

        Syntax: <ident> or <ident>@<karaka>
        Examples: सूची, सूचीः@कर्तृ, फलम्@कर्म
        """
        name_tok = self.expect(TT.IDENT)
        name = name_tok.value
        stem, vibhakti = split_vibhakti(name)
        karaka = ''
        if self.match(TT.AT):
            karaka_tok = self.expect(TT.IDENT)
            karaka = karaka_tok.value
            if karaka not in KARAKA_VIBHAKTI:
                raise self.error(f"unknown kāraka '{karaka}'", karaka_tok)
            if vibhakti and vibhakti != KARAKA_VIBHAKTI[karaka]:
                need = KARAKA_VIBHAKTI[karaka]
                raise self.error(f"'{name}' is {VIBHAKTI_ENGLISH[vibhakti]} ({vibhakti}), but {karaka} "
                                 f"needs {VIBHAKTI_ENGLISH[need]} ({need})", karaka_tok)
        return Param(name=name, stem=stem, vibhakti=vibhakti,
                     karaka=karaka, line=name_tok.line)

    def parse_block(self) -> Block:
        self.depth += 1
        stmts = self.parse_block_stmts()
        self.depth -= 1
        return Block(stmts=stmts, line=self.peek().line)

    def parse_block_stmts(self):
        stmts = []
        while not self.at(TT.ITI, TT.EOF):
            if self.at(TT.ANTE):
                # अन्ते ॥ D इति । runs D when the block ends: the rest of the block
                # becomes प्रयत्नः ॥ rest इति । सर्वथा ॥ D इति ।
                tok = self.advance()
                deferred = self.parse_loop_body()
                rest = self.parse_block_stmts()
                stmts.append(self.node(TryStmt, tok.line, body=Block(stmts=rest, line=tok.line),
                                       finally_body=deferred))
                break
            self.add_stmts(stmts, self.parse_stmt())
        return stmts

    def parse_expr_stmt(self):
        """Parse expression-led statements: assignment, print, exit, return, append, etc.

        The tricky part is two-argument verbs like:
            <list> <val> योजयतु ।     (append)
            <str> <delim> विभज्यताम् ।  (split)

        Strategy: parse first expr, then check what follows. For two-arg verbs,
        the first expr is the first argument; parse the second expr before the verb.
        """
        line = self.peek().line
        expr = self.parse_expr()

        # <expr> ← <expr> ।  (assignment; [क, ख] ← … unpacks)
        if self.at(TT.LARROW):
            arrow = self.advance()
            val = self.parse_expr()
            self.expect(TT.DANDA)
            if isinstance(expr, ListExpr):
                return self.unpack(self.target_pattern(expr, arrow), val, line, False, assign=True)
            return AssignStmt(target=expr, value=val, line=line)

        # <expr> अनुसारम् ॥ <pattern> चेत् ॥ … इति । … इति ।
        if self.at(TT.ANUSARAM):
            self.advance()
            return self.parse_match(expr, line)

        # <expr> वारम् ॥ … इति ।
        if self.at(TT.VAARAM):
            self.advance()
            body = self.parse_loop_body()
            times = CallExpr(func=Ident(name='__वारम्__', line=line), args=[expr], karakas=[''], line=line)
            return ForEachStmt(iterable=times, var_name=self.hidden(), body=body, line=line)

        # <expr> अपेक्ष्यताम् ।  is  यदि <expr> तर्हि ॥ इति । अन्यथा ॥ त्रुटि(…) । इति ।
        if self.at(TT.APEKSHYATAAM):
            self.advance()
            self.expect(TT.DANDA)
            fail = self.fail_stmt(line, "expectation failed")
            return IfStmt(condition=expr, body=Block(stmts=[], line=line), elif_clauses=[],
                          else_body=Block(stmts=[fail], line=line), line=line)

        # <expr> इति मुद्र्यताम् ।
        if self.at(TT.ITI) and self.pos + 1 < len(self.tokens) and self.tokens[self.pos + 1].type == TT.MUDRYATAAM:
            self.advance()  # इति
            self.advance()  # मुद्र्यताम्
            self.expect(TT.DANDA)
            return PrintStmt(value=expr, line=line)

        # <expr> मुद्र्यताम् ।
        if self.at(TT.MUDRYATAAM):
            self.advance()
            self.expect(TT.DANDA)
            return PrintStmt(value=expr, line=line)

        # <expr> निर्गम्यताम् ।
        if self.at(TT.NIRGAMYATAAM):
            self.advance()
            self.expect(TT.DANDA)
            return ExitStmt(value=expr, line=line)

        # "<path>" आनीयताम् ।
        if self.at(TT.ANIYATAAM):
            tok = self.advance()
            if self.depth:
                raise self.error("'आनीयताम्' only at the top level of a file", tok)
            if not isinstance(expr, StrLit):
                raise self.error("'आनीयताम्' needs a file name in quotes", tok)
            self.expect(TT.DANDA)
            self.aliases.add(module_alias(expr.value))
            return ImportStmt(path=expr.value, line=line)

        # <expr> प्रतिददातु ।
        if self.at(TT.PRATIDADAATU):
            self.advance()
            self.expect(TT.DANDA)
            return ReturnStmt(value=expr, line=line)

        # Two-arg verbs: first expr parsed, now check if next token starts another
        # expression before a verb keyword.
        # <list> <val> योजयतु ।
        # <str> <delim> विभज्यताम् ।
        if self._is_expr_start():
            val2 = self.parse_expr()
            if self.at(TT.YOJAYATU):
                self.advance()
                self.expect(TT.DANDA)
                return AppendStmt(lst=expr, value=val2, line=line)
            if self.at(TT.APANAYATU):
                self.advance()
                self.expect(TT.DANDA)
                return RemoveStmt(target=expr, key=val2, line=line)
            if self.at(TT.VIBHAJYATAAM):
                self.advance()
                self.expect(TT.DANDA)
                return ExprStmt(expr=CallExpr(
                    func=Ident(name='__split__', line=line),
                    args=[expr, val2], line=line), line=line)
            raise self.error(f"expected a verb after two expressions, found {describe_found(self.peek())}", self.peek())

        # <path> सञ्चिका पठ्यताम् ।
        if self.at(TT.SANCHIKA):
            self.advance()
            self.expect(TT.PATHYATAAM)
            self.expect(TT.DANDA)
            return ExprStmt(expr=FileReadExpr(path=expr, line=line), line=line)

        # Plain expression statement (e.g. function call)
        self.expect(TT.DANDA)
        return ExprStmt(expr=expr, line=line)

    def _is_expr_start(self) -> bool:
        """Check if the current token could start an expression (but is NOT a verb keyword)."""
        t = self.peek().type
        return t in (TT.INT, TT.DECIMAL, TT.STRING, TT.TRUE, TT.FALSE, TT.IDENT,
                     TT.LPAREN, TT.LBRACKET, TT.LBRACE, TT.MINUS, TT.NA)

    # ── Expressions ──

    def parse_expr(self):
        return self.parse_or()

    def parse_or(self):
        left = self.parse_and()
        while self.at(TT.VA):
            self.advance()
            right = self.parse_and()
            left = BinOp(op='वा', left=left, right=right, line=left.line)
        return left

    def parse_and(self):
        left = self.parse_not()
        while self.at(TT.CHA):
            self.advance()
            right = self.parse_not()
            left = BinOp(op='च', left=left, right=right, line=left.line)
        return left

    def parse_not(self):
        if self.at(TT.NA):
            tok = self.advance()
            operand = self.parse_not()
            return UnaryOp(op='न', operand=operand, line=tok.line)
        return self.parse_comparison()

    def parse_comparison(self):
        left = self.parse_addition()
        comp_ops = {
            TT.EQ: '==', TT.NEQ: '!=', TT.LT: '<', TT.GT: '>',
            TT.LTE: '<=', TT.GTE: '>=',
            TT.SAMAM: '==', TT.VISHAMAM: '!=',
            TT.NYUNAM: '<', TT.ADHIKAM: '>',
            TT.NYUNASAMAM: '<=', TT.ADHIKASAMAM: '>=',
        }
        while self.peek().type in comp_ops:
            op = comp_ops[self.advance().type]
            right = self.parse_addition()
            left = BinOp(op=op, left=left, right=right, line=left.line)
        return left

    def parse_addition(self):
        left = self.parse_multiplication()
        add_ops = {
            TT.PLUS: '+', TT.MINUS: '-',
            TT.YOJITAM: '+', TT.UNITAM: '-',
        }
        while self.peek().type in add_ops:
            op = add_ops[self.advance().type]
            right = self.parse_multiplication()
            left = BinOp(op=op, left=left, right=right, line=left.line)
        return left

    def parse_multiplication(self):
        left = self.parse_unary()
        mul_ops = {
            TT.STAR: '*', TT.SLASH: '/', TT.PERCENT: '%',
            TT.GUNITAM: '*', TT.BHAKTAM: '/', TT.SHESHAM: '%',
        }
        while self.peek().type in mul_ops:
            op = mul_ops[self.advance().type]
            right = self.parse_unary()
            left = BinOp(op=op, left=left, right=right, line=left.line)
        return left

    def parse_unary(self):
        if self.at(TT.MINUS):
            tok = self.advance()
            operand = self.parse_unary()
            return UnaryOp(op='-', operand=operand, line=tok.line)
        return self.parse_postfix()

    def parse_postfix(self):
        expr = self.parse_primary()
        while True:
            if self.at(TT.LPAREN):
                self.advance()
                args, karakas = [], []
                if not self.at(TT.RPAREN):
                    self.parse_call_arg(args, karakas)
                    while self.match(TT.COMMA):
                        self.parse_call_arg(args, karakas)
                self.expect(TT.RPAREN)
                expr = CallExpr(func=expr, args=args, karakas=karakas, line=expr.line)
            elif self.at(TT.LBRACKET):
                # Index access
                self.advance()
                idx = self.parse_expr()
                self.expect(TT.RBRACKET)
                expr = IndexExpr(obj=expr, index=idx, line=expr.line)
            elif self.at(TT.SYA):
                # Genitive property access: expr स्य prop
                self.advance()
                prop_tok = self.expect(TT.IDENT)
                prop_args = None
                if self.at(TT.LPAREN):
                    self.advance()
                    prop_args = []
                    if not self.at(TT.RPAREN):
                        prop_args.append(self.parse_expr())
                        while self.match(TT.COMMA):
                            prop_args.append(self.parse_expr())
                    self.expect(TT.RPAREN)
                expr = PropExpr(obj=expr, prop=prop_tok.value, args=prop_args, line=expr.line)
            else:
                break
        return expr

    def parse_call_arg(self, args, karakas):
        """<expr> or <expr>@<kāraka>: the label names the parameter role it fills."""
        args.append(self.parse_expr())
        karaka = ''
        if self.match(TT.AT):
            karaka = self.expect(TT.IDENT).value
        karakas.append(karaka)

    def parse_primary(self):
        tok = self.peek()

        if tok.type == TT.INT:
            self.advance()
            return IntLit(value=int(tok.value), line=tok.line)

        if tok.type == TT.DECIMAL:
            self.advance()
            return DecLit(value=float(tok.value), text=tok.value, line=tok.line)

        if tok.type == TT.STRING:
            self.advance()
            return StrLit(value=tok.value, line=tok.line)

        if tok.type == TT.TRUE:
            self.advance()
            return BoolLit(value=True, line=tok.line)

        if tok.type == TT.FALSE:
            self.advance()
            return BoolLit(value=False, line=tok.line)

        if tok.type == TT.IDENT:
            self.advance()
            if tok.value in self.aliases and self.at(TT.SYA):
                self.advance()
                name = self.expect(TT.IDENT)
                return ModuleRef(name=name.value, alias=tok.value, line=tok.line)
            return Ident(name=tok.value, line=tok.line)

        if tok.type == TT.LPAREN:
            self.advance()
            expr = self.parse_expr()
            self.expect(TT.RPAREN)
            return expr

        if tok.type == TT.LBRACKET:
            return self.parse_list_literal()

        if tok.type == TT.LBRACE:
            return self.parse_map_literal()

        raise self.error(f"unexpected {describe_found(tok)}", tok)

    def parse_list_literal(self):
        tok = self.expect(TT.LBRACKET)
        elements = []
        if not self.at(TT.RBRACKET):
            elements.append(self.parse_expr())
            while self.match(TT.COMMA):
                elements.append(self.parse_expr())
        self.expect(TT.RBRACKET)
        return ListExpr(elements=elements, line=tok.line)


    # ── Patterns: अनुसारम् cases, मान [क, ख] …, प्रत्येकम् … ए [क, ख] ──
    #
    # A pattern is ('lit', node), ('any',), ('name', name), ('list', [patterns]),
    # ('map', [(key node, pattern)]) or ('or', [literal patterns]). It becomes a
    # condition on the value and the names it binds, built from ordinary nodes.

    def parse_pattern(self):
        tok = self.peek()
        if tok.type == TT.MINUS:
            self.advance()
            num = self.peek()
            if num.type not in (TT.INT, TT.DECIMAL):
                raise self.error(f"expected a number after '-', found {describe_found(num)}", num)
            lit = self.parse_primary()
            return ('lit', UnaryOp(op='-', operand=lit, line=tok.line))
        if tok.type in (TT.INT, TT.DECIMAL, TT.STRING, TT.TRUE, TT.FALSE):
            return ('lit', self.parse_primary())
        if tok.type == TT.IDENT:
            self.advance()
            return ('any',) if tok.value == '_' else ('name', tok.value, tok)
        if tok.type == TT.LBRACKET:
            self.advance()
            items = []
            if not self.at(TT.RBRACKET):
                items.append(self.parse_pattern())
                while self.match(TT.COMMA):
                    items.append(self.parse_pattern())
            self.expect(TT.RBRACKET)
            return ('list', items)
        if tok.type == TT.LBRACE:
            self.advance()
            entries = []
            if not self.at(TT.RBRACE):
                while True:
                    key = self.peek()
                    if key.type not in (TT.INT, TT.STRING):
                        raise self.error(f"a map pattern's key must be a number or text, found {describe_found(key)}", key)
                    key_node = self.parse_primary()
                    self.expect(TT.COLON)
                    entries.append((key_node, self.parse_pattern()))
                    if not self.match(TT.COMMA):
                        break
            self.expect(TT.RBRACE)
            return ('map', entries)
        raise self.error(f"expected a pattern, found {describe_found(tok)}", tok)

    def parse_case_pattern(self):
        first = self.parse_pattern()
        if not self.at(TT.VA):
            return first
        options = [first]
        while self.match(TT.VA):
            options.append(self.parse_pattern())
        for opt in options:
            if opt[0] != 'lit':
                raise self.error("only numbers, text and सत्य/असत्य can be joined with 'वा' in a case", self.peek())
        return ('or', options)

    def target_pattern(self, expr, tok):
        """The pattern for an unpacking assignment [क, ख] ← …: names, indexed places and _."""
        if isinstance(expr, ListExpr):
            return ('list', [self.target_pattern(e, tok) for e in expr.elements])
        if isinstance(expr, Ident) and not isinstance(expr, ModuleRef):
            return ('any',) if expr.name == '_' else ('name', expr.name, tok)
        if isinstance(expr, IndexExpr):
            return ('place', expr)
        raise self.error("cannot assign to this", tok)

    def access(self, var, path, line):
        """var[path[0]][path[1]]…, built anew for each use."""
        e = Ident(name=var, line=line)
        for key in path:
            e = IndexExpr(obj=e, index=key, line=line)
        return e

    def pattern_parts(self, pat, var, path, line, conds, binds):
        kind = pat[0]
        here = lambda: self.access(var, path, line)
        if kind == 'lit':
            conds.append(BinOp(op='==', left=here(), right=pat[1], line=line))
        elif kind == 'name':
            if any(b[0] == pat[1] for b in binds):
                raise self.error(f"'{pat[1]}' appears twice in one pattern", pat[2])
            binds.append((pat[1], here))
        elif kind == 'place':
            binds.append((pat[1], here))
        elif kind == 'list':
            conds.append(self.type_is(here(), 'सूची', line))
            conds.append(BinOp(op='==', left=PropExpr(obj=here(), prop='दीर्घता', line=line),
                               right=IntLit(value=len(pat[1]), line=line), line=line))
            for i, sub in enumerate(pat[1]):
                self.pattern_parts(sub, var, path + [IntLit(value=i, line=line)], line, conds, binds)
        elif kind == 'map':
            conds.append(self.type_is(here(), 'कोशः', line))
            for key, sub in pat[1]:
                conds.append(PropExpr(obj=here(), prop='अस्ति', args=[key], line=line))
                self.pattern_parts(sub, var, path + [key], line, conds, binds)
        elif kind == 'or':
            options = []
            for opt in pat[1]:
                c = []
                self.pattern_parts(opt, var, path, line, c, binds)
                options.append(c[0])
            cond = options[0]
            for o in options[1:]:
                cond = BinOp(op='वा', left=cond, right=o, line=line)
            conds.append(cond)

    @staticmethod
    def type_is(expr, type_name, line):
        return BinOp(op='==', left=CallExpr(func=Ident(name='प्रकार', line=line), args=[expr], karakas=[''], line=line),
                     right=StrLit(value=type_name, line=line), line=line)

    @staticmethod
    def all_of(conds, line):
        if not conds:
            return BoolLit(value=True, line=line)
        cond = conds[0]
        for c in conds[1:]:
            cond = BinOp(op='च', left=cond, right=c, line=line)
        return cond

    def fail_stmt(self, line, msg, value_var=None):
        """त्रुटि("line N: msg" + value): an error that names where it was written."""
        text = StrLit(value=located(self.file, line, msg), line=line)
        arg = text if value_var is None else BinOp(op='+', left=text, right=Ident(name=value_var, line=line), line=line)
        return self.node(ExprStmt, line, expr=CallExpr(func=Ident(name='त्रुटि', line=line), args=[arg],
                                                        karakas=[''], line=line))

    def pattern_stmts(self, pat, var, path, line, msg, const=False, assign=False):
        """Statements checking that var matches pat (failing with msg + the value) and binding its names."""
        conds, binds = [], []
        self.pattern_parts(pat, var, path, line, conds, binds)
        check = []
        if conds:
            check.append(self.node(IfStmt, line, condition=self.all_of(conds, line),
                                   body=Block(stmts=[], line=line), elif_clauses=[],
                                   else_body=Block(stmts=[self.fail_stmt(line, msg, var)], line=line)))
        stmts = []
        for name, value in binds:
            if isinstance(name, IndexExpr):
                stmts.append(self.node(AssignStmt, line, target=name, value=value()))
            elif assign:
                stmts.append(self.node(AssignStmt, line, target=Ident(name=name, line=line), value=value()))
            else:
                stmts.append(self.node(DeclStmt, line, name=name, value=value(), const=const))
        return check, stmts

    def unpack(self, pat, expr, line, const, assign=False):
        """मान [क, ख] E भवतु ।  and  [क, ख] ← E ।"""
        var = self.hidden()
        check, binds = self.pattern_stmts(pat, var, [], line, "cannot unpack ", const, assign)
        return [self.node(DeclStmt, line, name=var, value=expr)] + check + binds

    def parse_match(self, subject, line):
        self.expect(TT.DOUBLE_DANDA)
        var = self.hidden()
        branches, else_body = [], None
        while not self.at(TT.ITI, TT.EOF):
            if self.at(TT.ANYATHA):
                tok = self.advance()
                if else_body is not None:
                    raise self.error("'अनुसारम्' has two 'अन्यथा' cases", tok)
                else_body = self.parse_loop_body()
                continue
            if else_body is not None:
                raise self.error("the 'अन्यथा' case must come last", self.peek())
            case_line = self.peek().line
            pat = self.parse_case_pattern()
            self.expect(TT.CHET)
            body = self.parse_loop_body()
            conds, binds = [], []
            self.pattern_parts(pat, var, [], case_line, conds, binds)
            cond = self.all_of(conds, case_line)
            body.stmts = [self.node(DeclStmt, case_line, name=n, value=v()) for n, v in binds] + body.stmts
            branches.append((cond, body))
        self.expect(TT.ITI)
        self.expect(TT.DANDA)
        if not branches and else_body is None:
            raise self.error("'अनुसारम्' needs at least one case", self.tokens[self.pos - 1])
        if else_body is None:
            else_body = Block(stmts=[self.fail_stmt(line, "no case matches ", var)], line=line)
        decl = self.node(DeclStmt, line, name=var, value=subject)
        if not branches:
            return self.scoped([decl] + else_body.stmts, line)
        choose = self.node(IfStmt, line, condition=branches[0][0], body=branches[0][1],
                           elif_clauses=branches[1:], else_body=else_body)
        return self.scoped([decl, choose], line)

    def parse_map_literal(self):
        tok = self.expect(TT.LBRACE)
        keys, values = [], []
        if not self.at(TT.RBRACE):
            while True:
                keys.append(self.parse_expr())
                self.expect(TT.COLON)
                values.append(self.parse_expr())
                if not self.match(TT.COMMA):
                    break
        self.expect(TT.RBRACE)
        return MapExpr(keys=keys, values=values, line=tok.line)


def parse(tokens: List[Token], file='', module='', aliases=None) -> Program:
    return Parser(tokens, file, module, aliases).parse()
