import unittest

from panini.internal_sandhi import apply_internal_sandhi_text
from panini.lexicon import phase8_demo_lexicon
from panini.ranking import rank_reverse_sandhi_analyses
from panini.reverse_sandhi import reverse_internal_sandhi_text


class Phase14InternalSandhiTests(unittest.TestCase):
    def test_forward_internal(self):
        out, trace = apply_internal_sandhi_text("अ अ")
        self.assertEqual(out, "आ")
        self.assertTrue(trace)

    def test_reverse_internal(self):
        cands = reverse_internal_sandhi_text("ए")
        outputs = {tuple(c.tokens) for c in cands}
        self.assertIn(("अ", "इ"), outputs)

    def test_combined_reverse_ranking(self):
        lex = phase8_demo_lexicon()
        ranked = rank_reverse_sandhi_analyses("ए", lexicon=lex, include_external=True, include_internal=True, top_k=10)
        self.assertTrue(ranked)
        # Must include at least one internal and one external style candidate.
        toks = {r.tokens for r in ranked}
        self.assertIn(("अ", "इ"), toks)
        self.assertIn(("आ", "|", "इ"), toks)


if __name__ == "__main__":
    unittest.main()

