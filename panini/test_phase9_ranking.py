import unittest

from panini.corpus import ordered_rules, phase5_demo_corpus
from panini.lexicon import phase8_demo_lexicon
from panini.policies import make_paninian_selector
from panini.ranking import rank_derivations


class Phase9RankingTests(unittest.TestCase):
    def test_rank_prefers_nitya_in_phase5_conflict(self):
        corpus = phase5_demo_corpus()
        ranked = rank_derivations(
            start=["अ", "|", "इ"],
            rules=ordered_rules(corpus),
            sutras=corpus,
            max_depth=1,
            beam_width=16,
            top_k=5,
        )
        self.assertTrue(ranked)
        self.assertEqual(ranked[0].tokens, ("अइ",))
        self.assertIn("nitya", ranked[0].trace[0])

    def test_selector_and_rank_work_together(self):
        corpus = phase5_demo_corpus()
        selector = make_paninian_selector(corpus)
        ranked = rank_derivations(
            start=["अ", "|", "इ"],
            rules=ordered_rules(corpus),
            sutras=corpus,
            max_depth=1,
            beam_width=16,
            top_k=3,
            candidate_selector=selector,
        )
        self.assertTrue(ranked)
        self.assertEqual(ranked[0].tokens, ("अइ",))

    def test_lexicon_influences_score(self):
        corpus = phase5_demo_corpus()
        lex = phase8_demo_lexicon()
        ranked = rank_derivations(
            start=["अ", "|", "इ"],
            rules=ordered_rules(corpus),
            sutras=corpus,
            lexicon=lex,
            max_depth=1,
            beam_width=16,
            top_k=5,
        )
        self.assertTrue(ranked)
        # still nitya top; ensure lexical signal is present by positive score bump.
        self.assertGreater(ranked[0].score, 0.0)


if __name__ == "__main__":
    unittest.main()

