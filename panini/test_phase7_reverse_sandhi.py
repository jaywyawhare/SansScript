import unittest

from panini.reverse_sandhi import reverse_external_sandhi_text


class Phase7ReverseSandhiTests(unittest.TestCase):
    def test_reverse_e_has_expected_candidates(self):
        cands = reverse_external_sandhi_text("ए")
        outputs = {tuple(c.tokens) for c in cands}
        self.assertIn(("अ", "|", "इ"), outputs)
        self.assertIn(("आ", "|", "इ"), outputs)

    def test_reverse_e_ranking_prefers_short_vowels(self):
        cands = reverse_external_sandhi_text("ए")
        self.assertTrue(cands)
        self.assertEqual(cands[0].tokens, ("अ", "|", "इ"))

    def test_reverse_yvowel_maps_to_i_or_ii_boundary(self):
        cands = reverse_external_sandhi_text("य् अ")
        outputs = {tuple(c.tokens) for c in cands}
        self.assertIn(("इ", "|", "अ"), outputs)
        self.assertIn(("ई", "|", "अ"), outputs)

    def test_reverse_visarga_case(self):
        cands = reverse_external_sandhi_text("स् क")
        outputs = {tuple(c.tokens) for c in cands}
        self.assertIn(("ः", "|", "क"), outputs)


if __name__ == "__main__":
    unittest.main()

