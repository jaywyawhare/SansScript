import unittest

from panini.krt_taddhita import (
    derive_krt,
    derive_many,
    derive_taddhita,
    list_affixes,
    validate_affix_catalog,
)


class Phase12KrtTaddhitaTests(unittest.TestCase):
    def test_catalog_valid(self):
        self.assertEqual(validate_affix_catalog(), [])

    def test_list_affixes(self):
        krt = list_affixes("krt")
        tad = list_affixes("taddhita")
        self.assertTrue(any(a.name == "क्त" for a in krt))
        self.assertTrue(any(a.name == "मतुप्" for a in tad))

    def test_derive_krt(self):
        d = derive_krt("गम्", "क्त")
        self.assertEqual(d.category, "krt")
        self.assertTrue(d.form.endswith("त"))

    def test_derive_taddhita(self):
        d = derive_taddhita("राम", "मतुप्")
        self.assertEqual(d.category, "taddhita")
        self.assertTrue(d.form.endswith("मत्"))

    def test_chain_derivation(self):
        chain = derive_many("गम्", [("krt", "क्त"), ("taddhita", "तल्")])
        self.assertEqual(len(chain), 2)
        self.assertTrue(chain[-1].form)

    def test_requires_enforced(self):
        with self.assertRaises(ValueError):
            derive_krt("भू", "ल्युट्")
        with self.assertRaises(ValueError):
            derive_taddhita("राम", "अण्")

    def test_requires_context_satisfies(self):
        d1 = derive_krt("भू", "ल्युट्", context={"it_markers": ["ण्"], "semantics": ["action"]})
        self.assertEqual(d1.form, "भूअन")
        d2 = derive_taddhita("राम", "अण्", context={"it_markers": ["ञ्"], "semantics": ["lineage"]})
        self.assertEqual(d2.form, "रामअ")


if __name__ == "__main__":
    unittest.main()
