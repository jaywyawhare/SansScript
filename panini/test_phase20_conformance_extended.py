import unittest

from panini.conformance import run_phase20_conformance


class Phase20ConformanceExtendedTests(unittest.TestCase):
    def test_phase20_fixture_passes(self):
        report = run_phase20_conformance()
        self.assertEqual(report.failed, 0)
        self.assertEqual(report.passed, report.total)
        self.assertEqual(report.total, 14)

    def test_extended_kinds_present(self):
        report = run_phase20_conformance()
        kinds = {r.kind for r in report.results}
        self.assertIn("karaka_validate", kinds)
        self.assertIn("samasa_top", kinds)
        self.assertIn("krt_derive", kinds)
        self.assertIn("taddhita_derive", kinds)
        self.assertIn("sup_lookup", kinds)
        self.assertIn("ting_lookup", kinds)
        self.assertIn("agreement", kinds)
        self.assertIn("valency_validate", kinds)


if __name__ == "__main__":
    unittest.main()
