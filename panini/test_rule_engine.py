import unittest

from panini.rule_engine import Ref, Rule, RuleEngine, Var
from panini.sutras import apply_core_sutras


class RuleEngineTests(unittest.TestCase):
    def test_priority_then_leftmost(self):
        rules = (
            Rule("high", lhs=("a", "a"), rhs=("X",), priority=10),
            Rule("low", lhs=("a", "a"), rhs=("Y",), priority=1),
        )
        out, trace = RuleEngine(rules).rewrite(["a", "a", "a", "a"])
        self.assertEqual(out, ["X", "X"])
        self.assertEqual([t.rule_name for t in trace], ["high", "high"])

    def test_variable_capture_and_ref(self):
        rules = (Rule("dup", lhs=(Var("x"), Var("x")), rhs=(Ref("x"),)),)
        out, _ = RuleEngine(rules).rewrite(["क", "क", "ग"])
        self.assertEqual(out, ["क", "ग"])

    def test_condition_blocks_match(self):
        rules = (
            Rule(
                "cond",
                lhs=(Var("x"),),
                rhs=("Z",),
                condition=lambda b: b["x"] == "ok",
            ),
        )
        out, trace = RuleEngine(rules).rewrite(["no"])
        self.assertEqual(out, ["no"])
        self.assertEqual(trace, [])


class CoreSutraTests(unittest.TestCase):
    def test_savarna_dirgha(self):
        out, trace = apply_core_sutras("अ अ")
        self.assertEqual(out, ["आ"])
        self.assertEqual(trace[0].rule_name, "अ + अ -> आ")

    def test_guna(self):
        out, _ = apply_core_sutras("इ अ")
        self.assertEqual(out, ["ए"])

    def test_visarga(self):
        out, _ = apply_core_sutras(["ः", "क"])
        self.assertEqual(out, ["स्", "क"])


if __name__ == "__main__":
    unittest.main()

