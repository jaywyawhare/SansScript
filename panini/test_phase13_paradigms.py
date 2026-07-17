import unittest

from panini.paradigms import (
    derive_stri_form,
    get_sup_form,
    get_ting_form,
    phase13_resources,
    validate_paradigm_resources,
    validate_subject_verb_agreement,
)


class Phase13ParadigmTests(unittest.TestCase):
    def test_resources_load_and_validate(self):
        res = phase13_resources()
        self.assertIn("ङीप्", res.stri_pratyaya)
        self.assertIn(("राम", "पुं"), res.sup_paradigms)
        self.assertIn(("भू", "लट्"), res.ting_paradigms)
        self.assertEqual(validate_paradigm_resources(res), [])

    def test_stri_derivation(self):
        res = phase13_resources()
        form = derive_stri_form("राम", "ङीप्", res)
        self.assertEqual(form, "रामी")

    def test_sup_lookup(self):
        res = phase13_resources()
        self.assertEqual(get_sup_form("राम", "पुं", "प्रथमा-एक", res), "रामः")
        self.assertIsNone(get_sup_form("राम", "स्त्री", "प्रथमा-एक", res))

    def test_ting_lookup(self):
        res = phase13_resources()
        self.assertEqual(get_ting_form("भू", "लट्", "प्रथम-एक", res), "भवति")
        self.assertIsNone(get_ting_form("भू", "लङ्", "प्रथम-एक", res))

    def test_subject_verb_agreement(self):
        self.assertIsNone(validate_subject_verb_agreement("एक", "प्रथम-एक"))
        err = validate_subject_verb_agreement("बहु", "प्रथम-एक")
        self.assertIsNotNone(err)
        self.assertIn("Number mismatch", err)


if __name__ == "__main__":
    unittest.main()

