import unittest

from panini.karaka import KarakaArg
from panini.valency import (
    phase16_resources,
    summarize_frame,
    validate_valency_resources,
    validate_verb_frame,
)


class Phase16ValencyTests(unittest.TestCase):
    def test_resources_valid(self):
        res = phase16_resources()
        self.assertIn("दा", res.frames)
        self.assertEqual(validate_valency_resources(res), [])

    def test_valid_da_frame(self):
        res = phase16_resources()
        args = [
            KarakaArg(name="रामः", karaka="कर्तृ", vibhakti="प्रथमा"),
            KarakaArg(name="फलम्", karaka="कर्म", vibhakti="द्वितीया"),
            KarakaArg(name="सीतायै", karaka="सम्प्रदान", vibhakti="चतुर्थी"),
        ]
        errs = validate_verb_frame("दा", args, res)
        self.assertEqual(errs, [])

    def test_missing_required_role(self):
        res = phase16_resources()
        args = [
            KarakaArg(name="रामः", karaka="कर्तृ", vibhakti="प्रथमा"),
            KarakaArg(name="फलम्", karaka="कर्म", vibhakti="द्वितीया"),
        ]
        errs = validate_verb_frame("दा", args, res)
        self.assertEqual(len(errs), 1)
        self.assertIn("Missing required karaka", errs[0].message)

    def test_unexpected_role(self):
        res = phase16_resources()
        args = [
            KarakaArg(name="रामः", karaka="कर्तृ", vibhakti="प्रथमा"),
            KarakaArg(name="फलम्", karaka="कर्म", vibhakti="द्वितीया"),
            KarakaArg(name="x", karaka="सम्बन्ध", vibhakti="षष्ठी"),
        ]
        errs = validate_verb_frame("दा", args, res)
        self.assertEqual(len(errs), 2)  # missing सम्प्रदान + extra सम्बन्ध

    def test_summary(self):
        res = phase16_resources()
        s = summarize_frame("गम्", res)
        self.assertIn("required=[कर्तृ]", s)


if __name__ == "__main__":
    unittest.main()

