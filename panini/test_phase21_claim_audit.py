import json
import unittest

from panini.audit import claim_audit_to_json, claim_audit_to_text, run_claim_audit


class Phase21ClaimAuditTests(unittest.TestCase):
    def test_audit_shape_and_dimensions(self):
        report = run_claim_audit()
        self.assertEqual(len(report.dimensions), 10)
        self.assertTrue(report.claim_ready)
        self.assertEqual(report.score, report.max_score)

        keys = {d.key for d in report.dimensions}
        self.assertEqual(
            keys,
            {
                "coverage_scope",
                "anubandha_it",
                "paribhasa_engine",
                "asiddhatva_layering",
                "complete_prakriya",
                "semantic_conditions",
                "data_completeness",
                "gold_corpus",
                "ambiguity_resolution",
                "claim_evidence",
            },
        )

    def test_serializers(self):
        report = run_claim_audit()
        text = claim_audit_to_text(report)
        self.assertIn("claim_ready=true", text)
        self.assertIn("coverage_scope", text)

        payload = json.loads(claim_audit_to_json(report))
        self.assertIn("dimensions", payload)
        self.assertEqual(len(payload["dimensions"]), 10)
        self.assertIn("readiness", payload)


if __name__ == "__main__":
    unittest.main()
