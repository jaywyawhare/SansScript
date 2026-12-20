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
        self.feed(s, 'मान क 20 भवतु ।')
        self.feed(s, 'क्रिया द्वि (x) ॥ x * 2 प्रतिददातु । इति ।')
        self.assertEqual(self.feed(s, 'द्वि(क) + 2'), '42\n')

    def test_errors_leave_the_session_usable(self):
        s = Session()
        with self.assertRaises(StaticError):
            self.feed(s, 'अज्ञात')
        with self.assertRaises(SansError):
            self.feed(s, '1 / 0')
        self.assertEqual(self.feed(s, '"ठीक"'), 'ठीक\n')

    def test_unfinished_input_is_detected(self):
        s = Session()
        with self.assertRaises(ParseError) as cm:
            s.parse('यदि सत्य तर्हि ॥\n')
        self.assertTrue(unfinished(cm.exception))

    def test_imports_from_the_standard_library(self):
        s = Session()
        self.feed(s, '"गणित.sans" आनीयताम् ।')
        self.assertEqual(self.feed(s, 'घातः(2, 10)'), '1024\n')


if __name__ == '__main__':
    unittest.main()
