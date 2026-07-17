import unittest

from panini.corpus import phase4_demo_corpus, ordered_rules, sutra_index
from panini.derivation import DerivationEngine
from panini.policies import make_utsarga_apavada_selector, make_vipratisedha_selector


class Phase4PolicyTests(unittest.TestCase):
    def test_dataset_loads(self):
        corpus = phase4_demo_corpus()
        self.assertGreaterEqual(len(corpus), 4)
        names = {s.rule.name for s in corpus}
        self.assertIn("p4 a+i -> e (utsarga)", names)

    def test_vipratisedha_prefers_later_code(self):
        corpus = phase4_demo_corpus()
        eng = DerivationEngine(ordered_rules(corpus))
        selector = make_vipratisedha_selector(corpus)
        res = eng.derive(["अ", "|", "इ"], max_depth=1, candidate_selector=selector)
        # P4.002 is later than P4.001 and should win under this selector.
        self.assertIn(("ऐ",), res.finals)

    def test_utsarga_apavada_prefers_apavada(self):
        corpus = phase4_demo_corpus()
        eng = DerivationEngine(ordered_rules(corpus))
        selector = make_utsarga_apavada_selector(corpus)
        res = eng.derive(["अ", "|", "इ"], max_depth=1, candidate_selector=selector)
        self.assertIn(("ऐ",), res.finals)
        # All first-step rule uses should be the apavada for this conflict.
        idx = sutra_index(corpus)
        used = [st.application.rule_name for st in res.steps if st.parent_state == ("अ", "|", "इ")]
        self.assertTrue(used)
        self.assertTrue(all("apavada" in idx[u].tags for u in used))


if __name__ == "__main__":
    unittest.main()

