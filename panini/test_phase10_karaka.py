import unittest

from panini.karaka import KarakaArg, parse_labeled_args, validate_karaka_args


class Phase10KarakaTests(unittest.TestCase):
    def test_valid_basic_mapping(self):
        args = [
            KarakaArg(name="रामः", karaka="कर्तृ", vibhakti="प्रथमा"),
            KarakaArg(name="फलम्", karaka="कर्म", vibhakti="द्वितीया"),
            KarakaArg(name="ग्रामे", karaka="अधिकरण", vibhakti="सप्तमी"),
        ]
        errs = validate_karaka_args(args)
        self.assertEqual(errs, [])

    def test_invalid_vibhakti_for_karaka(self):
        args = [KarakaArg(name="फलम्", karaka="कर्म", vibhakti="प्रथमा")]
        errs = validate_karaka_args(args)
        self.assertEqual(len(errs), 1)
        self.assertIn("Invalid vibhakti", errs[0].message)

    def test_multiple_kartR_flagged(self):
        args = [
            KarakaArg(name="रामः", karaka="कर्तृ", vibhakti="प्रथमा"),
            KarakaArg(name="सीता", karaka="कर्तृ", vibhakti="प्रथमा"),
        ]
        errs = validate_karaka_args(args)
        self.assertEqual(len(errs), 1)
        self.assertIn("Multiple कर्तृ", errs[0].message)

    def test_unknown_karaka(self):
        args = [KarakaArg(name="x", karaka="अनिर्दिष्ट", vibhakti="प्रथमा")]
        errs = validate_karaka_args(args)
        self.assertEqual(len(errs), 1)
        self.assertIn("Unknown karaka", errs[0].message)

    def test_parse_labeled_args(self):
        rows = ["रामः|कर्तृ|प्रथमा", "फलम्|कर्म|द्वितीया"]
        args = parse_labeled_args(rows)
        self.assertEqual(len(args), 2)
        self.assertEqual(args[0].karaka, "कर्तृ")
        self.assertEqual(args[1].vibhakti, "द्वितीया")


if __name__ == "__main__":
    unittest.main()

