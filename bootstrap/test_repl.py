"""REPL sessions: definitions persist, expressions print, errors do not end the session."""

import io
import os
import sys
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from repl import Session, unfinished  # noqa: E402
from parser import ParseError  # noqa: E402
from resolver import StaticError  # noqa: E402
from sans_builtins import SansError  # noqa: E402


class SessionTest(unittest.TestCase):
    def feed(self, session, text):
        out = io.StringIO()
        with redirect_stdout(out):
            session.run(session.parse(text))
        return out.getvalue()

    def test_definitions_persist_and_expressions_print(self):
        s = Session()
        self.feed(s, 'मान क २० भवतु ।')
        self.feed(s, 'क्रिया द्वि (य) ॥ य * २ प्रतिददातु । इति ।')
        self.assertEqual(self.feed(s, 'द्वि(क) + २'), '42\n')

    def test_errors_leave_the_session_usable(self):
        s = Session()
        with self.assertRaises(StaticError):
            self.feed(s, 'अज्ञात')
        with self.assertRaises(SansError):
            self.feed(s, '१ / ०')
        self.assertEqual(self.feed(s, '"ठीक"'), 'ठीक\n')

    def test_unfinished_input_is_detected(self):
        s = Session()
        with self.assertRaises(ParseError) as cm:
            s.parse('यदि सत्य तर्हि ॥\n')
        self.assertTrue(unfinished(cm.exception))

    def test_imports_from_the_standard_library(self):
        s = Session()
        self.feed(s, '"गणित.sans" आनीयताम् ।')
        self.assertEqual(self.feed(s, 'गणित स्य घातः(२, १०)'), '1024\n')

    def test_constants_stay_constant(self):
        s = Session()
        self.feed(s, 'नित्य सीमा १० भवतु ।')
        with self.assertRaises(StaticError) as cm:
            self.feed(s, 'सीमा ← ११ ।')
        self.assertIn("cannot assign to constant 'सीमा'", str(cm.exception))
        self.assertEqual(self.feed(s, '"सीमा {सीमा}, आधा {दशमलव(सीमा) / २.०}"'), 'सीमा 10, आधा 5.0\n')

    def test_a_module_stays_reachable_by_name(self):
        s = Session()
        self.feed(s, '"सूची" आनीयताम् ।')
        self.feed(s, 'मान य सूची स्य योगः([१, २]) भवतु ।')
        self.assertEqual(self.feed(s, 'य + सूची स्य योगः([३])'), '6\n')


if __name__ == '__main__':
    unittest.main()
