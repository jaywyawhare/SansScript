import unittest

from panini.corpus import ordered_rules, phase5_demo_corpus, validate_corpus
from panini.derivation import DerivationEngine
from panini.policies import make_paninian_selector


class Phase5PaninianTests(unittest.TestCase):
    def test_dataset_inheritance(self):
        corpus = phase5_demo_corpus()
        s1 = corpus[0]
        s2 = corpus[1]
        self.assertEqual(s2.domain, s1.domain)
        self.assertEqual(s2.precedence, s1.precedence)
        self.assertEqual(s2.chapter, s1.chapter)
        self.assertEqual(s2.adhikara, s1.adhikara)

    def test_dataset_validation(self):
        corpus = phase5_demo_corpus()
        self.assertEqual(validate_corpus(corpus), [])

    def test_nitya_wins(self):
        corpus = phase5_demo_corpus()
        eng = DerivationEngine(ordered_rules(corpus))
        selector = make_paninian_selector(corpus)
        res = eng.derive(["अ", "|", "इ"], max_depth=1, candidate_selector=selector)
        self.assertIn(("अइ",), res.finals)

    def test_asiddha_zone_gate(self):
        corpus = phase5_demo_corpus()
        eng = DerivationEngine(ordered_rules(corpus))
        res_default = eng.derive(
            ["क", "|", "क"],
            max_depth=1,
            candidate_selector=make_paninian_selector(corpus),
        )
        self.assertIn(("क्क",), res_default.finals)

        res_tripadi = eng.derive(
            ["क", "|", "क"],
            max_depth=1,
            candidate_selector=make_paninian_selector(corpus, asiddha_zones_enabled=("tripadi",)),
        )
        self.assertIn(("ख",), res_tripadi.finals)


if __name__ == "__main__":
    unittest.main()

