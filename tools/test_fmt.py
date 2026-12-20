import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))
import fmt  # noqa: E402

MESSY = '''क्रिया  वर्ग(अ)॥
      यदि अ > १ तर्हि ॥
 "बड़ा  "   इति मुद्र्यताम्।
  इति । अन्यथा ॥
"छोटा" इति मुद्र्यताम् ।   # टिप्पणी  ॥
        इति ।
{- बहु
      पंक्ति ॥ -}



अ  *  अ प्रतिददातु ।
      इति ।
'''

TIDY = '''क्रिया वर्ग(अ) ॥
    यदि अ > १ तर्हि ॥
        "बड़ा  " इति मुद्र्यताम् ।
    इति । अन्यथा ॥
        "छोटा" इति मुद्र्यताम् । # टिप्पणी  ॥
    इति ।
    {- बहु
      पंक्ति ॥ -}

    अ * अ प्रतिददातु ।
इति ।
'''


class FormatTest(unittest.TestCase):
    def test_messy(self):
        self.assertEqual(fmt.format_source(MESSY), TIDY)

    def test_idempotent(self):
        self.assertEqual(fmt.format_source(TIDY), TIDY)

    def test_continuation(self):
        src = 'मान स [१,\n२,\n   "(" ] भवतु ।\nस मुद्र्यताम् ।\n'
        want = 'मान स [१,\n    २,\n    "(" ] भवतु ।\nस मुद्र्यताम् ।\n'
        self.assertEqual(fmt.format_source(src), want)


if __name__ == '__main__':
    unittest.main()
