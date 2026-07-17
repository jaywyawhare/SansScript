import unittest

from panini.audit import load_claim_targets, phase22_scholarly_targets_path, run_claim_audit


class Phase22ScholarlyAuditTests(unittest.TestCase):
    def test_scholarly_profile_not_ready_yet(self):
        targets = load_claim_targets(phase22_scholarly_targets_path())
        report = run_claim_audit(targets=targets)
        self.assertFalse(report.claim_ready)
        keys = {d.key for d in report.dimensions}
        self.assertIn("provenance_quality", keys)
        self.assertIn("sutra_map_coverage", keys)
        by_key = {d.key: d for d in report.dimensions}
        self.assertFalse(by_key["provenance_quality"].passed)
        self.assertFalse(by_key["sutra_map_coverage"].passed)


if __name__ == "__main__":
    unittest.main()
