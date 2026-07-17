import unittest

from panini.lexicon import phase8_demo_lexicon, validate_lexicon
from panini.morphology import derive_tinanta_with_lexicon
from panini.reverse_sandhi import reverse_external_sandhi_text


class Phase8LexiconTests(unittest.TestCase):
    def test_lexicon_load_valid(self):
        lex = phase8_demo_lexicon()
        self.assertIn("भू", lex.dhatus)
        self.assertIn("आ", lex.stem_frequency)
        self.assertEqual(validate_lexicon(lex), [])

    def test_reverse_ranking_uses_lexicon_frequency(self):
        # Baseline heuristic prefers अ|इ.
        base = reverse_external_sandhi_text("ए")
        self.assertTrue(base)
        self.assertEqual(base[0].tokens, ("अ", "|", "इ"))

        # Lexicon frequency in demo strongly favors आ + इ.
        lex = phase8_demo_lexicon()
        ranked = reverse_external_sandhi_text("ए", lexicon=lex)
        self.assertTrue(ranked)
        self.assertEqual(ranked[0].tokens, ("आ", "|", "इ"))

    def test_morphology_accepts_lexicon_dhatu(self):
        lex = phase8_demo_lexicon()
        # स्था exists only in phase8 demo lexicon, not in hardcoded DHATUS.
        res = derive_tinanta_with_lexicon("स्था", "लट्-प्रथम-एक", lexicon=lex)
        self.assertTrue(res.finals)


if __name__ == "__main__":
    unittest.main()

