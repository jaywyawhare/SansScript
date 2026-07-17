import json
import tempfile
import unittest
from pathlib import Path

from panini.benchmark import benchmark_report_to_csv, benchmark_report_to_json, run_phase17_benchmark
from panini.conformance import conformance_report_to_json, run_phase15_conformance
from panini.report_io import (
    diff_benchmark_payload,
    diff_conformance_payload,
    read_json,
    save_report_artifacts,
)


class Phase18ReportIoTests(unittest.TestCase):
    def test_save_and_read_conformance_json(self):
        report = run_phase15_conformance()
        payload = json.loads(conformance_report_to_json(report))
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            jp, cp = save_report_artifacts(out, "conf", payload, timestamp="20260101T000000Z")
            self.assertTrue(jp.exists())
            self.assertIsNone(cp)
            back = read_json(jp)
            self.assertEqual(back["total"], payload["total"])

    def test_save_benchmark_json_csv(self):
        report = run_phase17_benchmark()
        payload = json.loads(benchmark_report_to_json(report))
        csv_text = benchmark_report_to_csv(report)
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            jp, cp = save_report_artifacts(out, "bench", payload, csv_text=csv_text, timestamp="20260101T000001Z")
            self.assertTrue(jp.exists())
            self.assertTrue(cp is not None and cp.exists())

    def test_diff_helpers(self):
        base = {"passed": 1, "failed": 1, "total": 2, "results": [{"case_id": "a", "passed": True}]}
        cur = {"passed": 2, "failed": 0, "total": 2, "results": [{"case_id": "a", "passed": False}]}
        d1 = diff_conformance_payload(cur, base)
        self.assertEqual(d1.delta_passed, 1)
        self.assertEqual(d1.delta_failed, -1)
        self.assertEqual(len(d1.changed_cases), 1)

        d2 = diff_benchmark_payload(cur, base)
        self.assertEqual(d2.delta_passed, 1)


if __name__ == "__main__":
    unittest.main()

