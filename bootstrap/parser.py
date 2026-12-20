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

TOKEN_NAMES = {TT.INT: 'a number', TT.STRING: 'text', TT.IDENT: 'a name', TT.EOF: 'end of file',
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


class Parser:
    def __init__(self, tokens: List[Token], file=''):
        self.tokens = tokens
        self.pos = 0
        self.strict = False
        self.file = file      # import path of this file, '' for the main program
        self.depth = 0        # blocks open around the statement being parsed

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
            stmts.append(self.parse_stmt())
        return Program(stmts=stmts, pragmas=pragmas, line=1)

    # ── Statements ──

    def parse_stmt(self):
        stmt = self.parse_stmt_inner()
        stmt.file = self.file
        return stmt

    def parse_stmt_inner(self):
        tok = self.peek()

        if tok.type == TT.MAAN:
            return self.parse_decl()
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
        tok = self.expect(TT.MAAN)
        name_tok = self.expect(TT.IDENT)
        expr = self.parse_expr()
        self.expect(TT.BHAVATU)
        self.expect(TT.DANDA)
        return DeclStmt(name=name_tok.value, value=expr, line=tok.line)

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
        var_tok = self.expect(TT.IDENT)
        self.expect(TT.DOUBLE_DANDA)
        body = self.parse_block()
        self.expect(TT.ITI)
        self.expect(TT.DANDA)
        return ForEachStmt(iterable=iterable, var_name=var_tok.value,
                           body=body, line=tok.line)

    def parse_try(self):
        tok = self.expect(TT.PRAYATNAH)
        self.expect(TT.DOUBLE_DANDA)
        body = self.parse_block()
        self.expect(TT.ITI)
        self.expect(TT.DANDA)
        self.expect(TT.VIPHALE)
        var_tok = self.expect(TT.IDENT)
        self.expect(TT.DOUBLE_DANDA)
        handler = self.parse_block()
        self.expect(TT.ITI)
        self.expect(TT.DANDA)
        return TryStmt(body=body, var_name=var_tok.value, handler=handler, line=tok.line)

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
        stmts = []
        self.depth += 1
        while not self.at(TT.ITI, TT.EOF):
            stmts.append(self.parse_stmt())
        self.depth -= 1
        return Block(stmts=stmts, line=self.peek().line)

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

        # <expr> ← <expr> ।  (assignment)
        if self.at(TT.LARROW):
            self.advance()
            val = self.parse_expr()
            self.expect(TT.DANDA)
            return AssignStmt(target=expr, value=val, line=line)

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
        return t in (TT.INT, TT.STRING, TT.TRUE, TT.FALSE, TT.IDENT,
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


def parse(tokens: List[Token], file='') -> Program:
    return Parser(tokens, file).parse()
