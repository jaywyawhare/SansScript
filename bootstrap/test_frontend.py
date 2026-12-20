"""Unit tests for the SansScript bootstrap frontend.

Covers the lexer, parser, bytecode compiler, and tree-walking interpreter —
the ~2,200-line Python toolchain that previously had no unit-level coverage
(only the end-to-end tools/regression.sh shell harness).

Run:  python3 -m unittest bootstrap.test_frontend
"""

import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lexer import tokenize, preprocess_sandhi, LexerError, TT  # noqa: E402
from parser import parse, ParseError  # noqa: E402
from ast_nodes import (  # noqa: E402
    Program, DeclStmt, WhileStmt, ForEachStmt, FuncDef,
    BinOp, IntLit,
)
from compiler import Compiler  # noqa: E402
from bytecode import SanbFile, MAGIC, Op  # noqa: E402
from interpreter import Interpreter  # noqa: E402


def token_types(src):
    return [t.type for t in tokenize(src) if t.type != TT.EOF]


def parse_src(src):
    return parse(tokenize(src))


def run_source(src):
    """Run a program through the interpreter, returning captured stdout."""
    ast = parse_src(src)
    buf = io.StringIO()
    with redirect_stdout(buf):
        Interpreter().run(ast)
    return buf.getvalue()


class LexerTests(unittest.TestCase):
    def test_declaration_token_stream(self):
        self.assertEqual(
            token_types('मान य १ भवतु ।'),
            [TT.MAAN, TT.IDENT, TT.INT, TT.BHAVATU, TT.DANDA],
        )

    def test_devanagari_digits(self):
        toks = [t for t in tokenize('मान न् ०९ भवतु ।') if t.type == TT.INT]
        self.assertEqual(len(toks), 1)
        # Devanagari digits must lex to their ASCII numeric value.
        self.assertEqual(int(toks[0].value), 9)

    def test_sanskrit_and_ascii_operators_parse_equivalently(self):
        # योजितम् (Sanskrit +) and ASCII + are distinct tokens but must parse
        # to the same binary operation.
        ascii_expr = parse_src('मान य २ + ३ भवतु ।').stmts[0].value
        sans_expr = parse_src('मान य २ योजितम् ३ भवतु ।').stmts[0].value
        self.assertIsInstance(ascii_expr, BinOp)
        self.assertIsInstance(sans_expr, BinOp)
        self.assertEqual(ascii_expr.op, sans_expr.op)

    def test_string_literal(self):
        toks = [t for t in tokenize('"नमस्ते" इति मुद्र्यताम् ।') if t.type == TT.STRING]
        self.assertEqual(len(toks), 1)
        self.assertEqual(toks[0].value, 'नमस्ते')

    def test_block_delimiters(self):
        types = token_types('यदि य तर्हि ॥ इति ।')
        self.assertIn(TT.DOUBLE_DANDA, types)
        self.assertIn(TT.ITI, types)
        self.assertIn(TT.DANDA, types)

    def test_line_comment_skipped(self):
        self.assertEqual(token_types('# a comment\nमान य १ भवतु ।'),
                         [TT.MAAN, TT.IDENT, TT.INT, TT.BHAVATU, TT.DANDA])

    def test_latin_letters_and_ascii_digits_are_rejected(self):
        for src in ('मान count १ भवतु ।', 'मान य 1 भवतु ।', '#!strict\n'):
            with self.assertRaises(LexerError):
                tokenize(src)

    def test_latin_and_digits_allowed_in_text_and_comments(self):
        self.assertEqual(token_types('"abc 123" मुद्र्यताम् । # x = 1\n{- y 2 -}'),
                         [TT.STRING, TT.MUDRYATAAM, TT.DANDA])

    def test_preprocess_sandhi_is_idempotent_on_plain_source(self):
        src = 'मान य १ भवतु ।'
        # Plain source without fused tokens should survive preprocessing.
        self.assertIn('मान', preprocess_sandhi(src))


class ParserTests(unittest.TestCase):
    def test_program_of_declaration(self):
        prog = parse_src('मान य १ भवतु ।')
        self.assertIsInstance(prog, Program)
        self.assertEqual(len(prog.stmts), 1)
        self.assertIsInstance(prog.stmts[0], DeclStmt)
        self.assertEqual(prog.stmts[0].name, 'य')

    def test_operator_precedence(self):
        # 1 + 2 * 3  →  BinOp(+, 1, BinOp(*, 2, 3))
        prog = parse_src('मान य १ + २ * ३ भवतु ।')
        expr = prog.stmts[0].value
        self.assertIsInstance(expr, BinOp)
        self.assertEqual(expr.op, '+')
        self.assertIsInstance(expr.left, IntLit)
        self.assertIsInstance(expr.right, BinOp)
        self.assertEqual(expr.right.op, '*')

    def test_while_and_if_and_func(self):
        prog = parse_src(
            'क्रिया फ (न्) ॥\n'
            '    यदि न् तर्हि ॥ न् प्रतिददातु । इति ।\n'
            '    न् प्रतिददातु ।\n'
            'इति ।\n'
            'मान इ ० भवतु ।\n'
            'यावत् इ < ३ ॥\n'
            '    इ मुद्र्यताम् ।\n'
            '    इ ← इ + १ ।\n'
            'इति ।\n'
        )
        kinds = [type(s) for s in prog.stmts]
        self.assertIn(FuncDef, kinds)
        self.assertIn(WhileStmt, kinds)

    def test_foreach(self):
        prog = parse_src(
            'मान सू [१, २] भवतु ।\n'
            'प्रत्येकम् सू ए त ॥\n'
            '    त मुद्र्यताम् ।\n'
            'इति ।\n'
        )
        self.assertTrue(any(isinstance(s, ForEachStmt) for s in prog.stmts))

    def test_syntax_error_raises(self):
        with self.assertRaises(ParseError):
            parse_src('मान य भवतु ।')  # missing value expression


class CompilerTests(unittest.TestCase):
    def compile_src(self, src):
        return Compiler().compile(parse_src(src))

    def test_produces_sanbfile(self):
        sanb = self.compile_src('मान य १ भवतु ।')
        self.assertIsInstance(sanb, SanbFile)
        self.assertIsInstance(sanb.entry_point, int)
        self.assertGreaterEqual(len(sanb.functions), 1)

    def test_write_read_roundtrip(self):
        sanb = self.compile_src('"नमस्ते" इति मुद्र्यताम् ।')
        with tempfile.NamedTemporaryFile(suffix='.sanb', delete=False) as f:
            path = f.name
        try:
            sanb.write(path)
            with open(path, 'rb') as fh:
                self.assertEqual(fh.read(len(MAGIC)), MAGIC)
            back = SanbFile.read(path)
            self.assertEqual(back.entry_point, sanb.entry_point)
            self.assertEqual(back.strings, sanb.strings)
        finally:
            os.unlink(path)

    def test_string_literal_interned(self):
        sanb = self.compile_src('"नमस्ते" इति मुद्र्यताम् ।')
        self.assertIn('नमस्ते', sanb.strings)

    def test_print_emits_print_opcode(self):
        sanb = self.compile_src('"x" इति मुद्र्यताम् ।')
        self.assertIn(Op.PRINT.value, list(sanb.code))


class InterpreterTests(unittest.TestCase):
    def test_arithmetic_and_print(self):
        self.assertEqual(run_source('(२ + ३ * ४) मुद्र्यताम् ।'), '14\n')

    def test_sanskrit_operators(self):
        # गुणितम् = *, योजितम् = +
        self.assertEqual(run_source('(२ योजितम् ३ गुणितम् ४) मुद्र्यताम् ।'), '14\n')

    def test_boolean_output(self):
        self.assertEqual(run_source('(१ < २) मुद्र्यताम् ।'), 'सत्य\n')
        self.assertEqual(run_source('(१ > २) मुद्र्यताम् ।'), 'असत्य\n')

    def test_while_loop(self):
        out = run_source(
            'मान इ ० भवतु ।\n'
            'यावत् इ < ३ ॥\n'
            '    इ मुद्र्यताम् ।\n'
            '    इ ← इ + १ ।\n'
            'इति ।\n'
        )
        self.assertEqual(out, '0\n1\n2\n')

    def test_if_elif_else(self):
        src = (
            'मान य ५ भवतु ।\n'
            'यदि य < ० तर्हि ॥ "neg" इति मुद्र्यताम् । इति ।\n'
            'अथवा यदि य समम् ५ तर्हि ॥ "five" इति मुद्र्यताम् । इति ।\n'
            'अन्यथा ॥ "other" इति मुद्र्यताम् । इति ।\n'
        )
        self.assertEqual(run_source(src), 'five\n')

    def test_recursion(self):
        src = (
            'क्रिया क्रमगुणितम् (न्) ॥\n'
            '    यदि न् <= १ तर्हि ॥ १ प्रतिददातु । इति ।\n'
            '    (न् * क्रमगुणितम्(न् - १)) प्रतिददातु ।\n'
            'इति ।\n'
            'क्रमगुणितम्(५) मुद्र्यताम् ।\n'
        )
        self.assertEqual(run_source(src), '120\n')

    def test_list_and_foreach(self):
        src = (
            'मान सू [१०, २०, ३०] भवतु ।\n'
            'प्रत्येकम् सू ए त ॥\n'
            '    त मुद्र्यताम् ।\n'
            'इति ।\n'
        )
        self.assertEqual(run_source(src), '10\n20\n30\n')

    def test_string_property_dispatch(self):
        # length of "संस्कृतम्" via genitive स्य dispatch
        self.assertEqual(run_source('मान नाम "abc" भवतु ।\nनाम स्य दीर्घता मुद्र्यताम् ।'), '3\n')

    def test_break_in_loop(self):
        src = (
            'मान इ ० भवतु ।\n'
            'यावत् इ < १० ॥\n'
            '    यदि इ समम् २ तर्हि ॥ विरम्यताम् । इति ।\n'
            '    इ मुद्र्यताम् ।\n'
            '    इ ← इ + १ ।\n'
            'इति ।\n'
        )
        self.assertEqual(run_source(src), '0\n1\n')


class ForwardSandhiTests(unittest.TestCase):
    """Locks in the ac-sandhi subset shared with vm/vm.c (OP_SANDHI)."""

    def setUp(self):
        from panini_bridge import forward_sandhi
        self.f = forward_sandhi

    def test_savarna_dirgha(self):
        self.assertEqual(self.f('न', 'अस्ति'), 'नास्ति')     # a + a → ā
        self.assertEqual(self.f('मुनि', 'इन्द्रः'), 'मुनीन्द्रः')  # i + i → ī

    def test_guna(self):
        self.assertEqual(self.f('देव', 'इति'), 'देवेति')     # a + i → e
        self.assertEqual(self.f('स', 'उक्तम्'), 'सोक्तम्')    # a + u → o

    def test_vrddhi(self):
        self.assertEqual(self.f('तथा', 'एव'), 'तथैव')       # ā + e → ai

    def test_iko_yan(self):
        self.assertEqual(self.f('इति', 'अपि'), 'इत्यपि')        # i → y
        self.assertEqual(self.f('गुरु', 'आगच्छति'), 'गुर्वागच्छति')  # u → v

    def test_declined_cases_space_join(self):
        # Junctions outside the subset are honestly left space-joined.
        self.assertEqual(self.f('रामः', 'अत्र'), 'रामः अत्र')    # visarga
        self.assertEqual(self.f('राम', 'गच्छति'), 'राम गच्छति')  # consonant-initial



class HelpersTest(unittest.TestCase):
    def test_closest_name(self):
        from resolver import closest, edit_distance
        self.assertEqual(edit_distance('गणना', 'गणन'), 1)
        self.assertEqual(closest('गणन', ['गणना', 'योग', '·१']), 'गणना')
        self.assertIsNone(closest('क', ['खग']))
        self.assertIsNone(closest('गणन', ['·गणना']))   # hidden names are never suggested

    def test_module_alias(self):
        from parser import module_alias
        self.assertEqual(module_alias('modules/अ.sans'), 'अ')
        self.assertEqual(module_alias('सूची'), 'सूची')

    def test_interpolation_tokens(self):
        kinds = [t.type for t in tokenize('"क{ख}ग"')[:-1]]
        self.assertEqual(kinds, [TT.LPAREN, TT.STRING, TT.PLUS, TT.LPAREN, TT.IDENT, TT.RPAREN,
                                 TT.PLUS, TT.STRING, TT.RPAREN])

    def test_decimal_token(self):
        tok = tokenize('३.२५')[0]
        self.assertEqual((tok.type, tok.value), (TT.DECIMAL, '3.25'))


if __name__ == '__main__':
    unittest.main()
