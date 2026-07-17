import json
import unittest

from panini.conformance import (
    conformance_report_to_json,
    run_conformance_cases,
    run_phase15_conformance,
)


class Phase15ConformanceTests(unittest.TestCase):
    def test_phase15_fixture_passes(self):
        report = run_phase15_conformance()
        self.assertEqual(report.failed, 0)
        self.assertEqual(report.passed, report.total)
        self.assertGreater(report.total, 0)

    def test_unknown_case_kind_fails(self):
        report = run_conformance_cases(
            [
                {"id": "bad", "kind": "unknown_kind"},
            ]
        )
        self.assertEqual(report.failed, 1)
        self.assertEqual(report.results[0].passed, False)

    def test_report_json_shape(self):
        report = run_phase15_conformance()
        s = conformance_report_to_json(report)
        obj = json.loads(s)
        self.assertIn("passed", obj)
        self.assertIn("results", obj)
        self.assertIsInstance(obj["results"], list)


if __name__ == "__main__":
    unittest.main()

