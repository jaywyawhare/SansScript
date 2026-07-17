import json
import unittest

from panini.benchmark import (
    benchmark_report_to_csv,
    benchmark_report_to_json,
    run_phase19_benchmark,
)


class Phase19BenchmarkCategoryTests(unittest.TestCase):
    def test_phase19_fixture_passes(self):
        report = run_phase19_benchmark()
        self.assertEqual(report.failed, 0)
        self.assertEqual(report.passed, report.total)
        self.assertEqual(report.total, 12)
        self.assertGreater(len(report.suites), 0)

    def test_category_metrics_present(self):
        report = run_phase19_benchmark()
        self.assertEqual(len(report.by_category), 4)
        by_name = {c.category: c for c in report.by_category}
        self.assertEqual(by_name["external_sandhi"].total, 3)
        self.assertEqual(by_name["internal_sandhi"].total, 3)
        self.assertEqual(by_name["reverse_sandhi"].total, 3)
        self.assertEqual(by_name["ranking"].total, 3)

    def test_report_contains_category_rows(self):
        report = run_phase19_benchmark()
        js = json.loads(benchmark_report_to_json(report))
        self.assertIn("by_category", js)
        self.assertEqual(len(js["by_category"]), 4)

        csv_text = benchmark_report_to_csv(report)
        lines = csv_text.splitlines()
        self.assertEqual(lines[0], "suite,dimension,value,passed,failed,total,accuracy")
        self.assertTrue(any(",category,external_sandhi," in line for line in lines))
        self.assertTrue(any("__overall__,category,ranking," in line for line in lines))


if __name__ == "__main__":
    unittest.main()
