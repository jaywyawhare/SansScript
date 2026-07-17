import unittest

from panini.sandhi import apply_external_sandhi_text, apply_external_sandhi_words


class SandhiPhase2Tests(unittest.TestCase):
    def test_a_i_to_e(self):
        out, trace = apply_external_sandhi_text("अ | इ")
        self.assertEqual(out, "ए")
        self.assertTrue(trace)

    def test_a_aa_to_aa(self):
        out, _ = apply_external_sandhi_text("अ | आ")
        self.assertEqual(out, "आ")

    def test_iko_yan_aci_i(self):
        out, _ = apply_external_sandhi_text("इ | अ")
        self.assertEqual(out, "य् अ")

    def test_iko_yan_aci_u(self):
        out, _ = apply_external_sandhi_text("उ | अ")
        self.assertEqual(out, "व् अ")

    def test_visarga_before_voiceless(self):
        out, _ = apply_external_sandhi_text("ः | क")
        self.assertEqual(out, "स् क")

    def test_visarga_before_vowel(self):
        out, _ = apply_external_sandhi_text("ः | अ")
        self.assertEqual(out, "र् अ")

    def test_multiword_boundaries(self):
        out, _ = apply_external_sandhi_words(["अ", "इ", "उ"])
        self.assertEqual(out, ["ए", "|", "उ"])


if __name__ == "__main__":
    unittest.main()

