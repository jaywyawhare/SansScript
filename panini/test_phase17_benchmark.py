import json
import unittest

from panini.benchmark import (
    benchmark_report_to_csv,
    benchmark_report_to_json,
    run_benchmark_suites,
    run_phase17_benchmark,
)


class Phase17BenchmarkTests(unittest.TestCase):
    def test_phase17_fixture_passes(self):
        report = run_phase17_benchmark()
        self.assertEqual(report.failed, 0)
        self.assertEqual(report.passed, report.total)
        self.assertGreater(report.total, 0)
        self.assertGreater(len(report.suites), 0)

    def test_custom_suite_has_failures(self):
        suites = [
            {
                "name": "bad_suite",
                "cases": [
                    {"id": "x1", "kind": "forward_external", "input": "अ | इ", "expected_output": "ओ"}
                ],
            }
        ]
        report = run_benchmark_suites(suites)
        self.assertEqual(report.failed, 1)
        self.assertEqual(report.passed, 0)

    def test_report_formats(self):
        report = run_phase17_benchmark()
        js = benchmark_report_to_json(report)
        obj = json.loads(js)
        self.assertIn("accuracy", obj)

        csv_text = benchmark_report_to_csv(report)
        self.assertIn("suite,dimension,value,passed,failed,total,accuracy", csv_text.splitlines()[0])
        self.assertIn("__overall__", csv_text)


if __name__ == "__main__":
    unittest.main()
