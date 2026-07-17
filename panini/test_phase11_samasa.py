import unittest

from panini.lexicon import phase8_demo_lexicon
from panini.samasa import generate_samasa_candidates, top_samasa_candidates


class Phase11SamasaTests(unittest.TestCase):
    def test_generates_bipartitions(self):
        cands = generate_samasa_candidates("रामगमन")
        self.assertTrue(cands)
        self.assertTrue(any(c.left and c.right for c in cands))

    def test_type_label_present(self):
        cands = generate_samasa_candidates("गजगज")
        self.assertTrue(cands)
        self.assertEqual(cands[0].samasa_type in ("द्वन्द्व", "तत्पुरुष", "कर्मधारय"), True)

    def test_lexicon_affects_ranking(self):
        # For "आइ", lexicon has high frequency for आ and इ in demo data.
        lex = phase8_demo_lexicon()
        cands = top_samasa_candidates("आइ", lexicon=lex, top_k=3)
        self.assertTrue(cands)
        self.assertEqual(cands[0].left, "आ")
        self.assertEqual(cands[0].right, "इ")


if __name__ == "__main__":
    unittest.main()

