"""Small public checks for the development replay and its saved aggregates."""

from pathlib import Path
import unittest

from research.mac.replay import metrics, read, sha

HERE = Path(__file__).resolve().parent


class ReplayTests(unittest.TestCase):
    def test_ties_and_wrong_denominator(self):
        data = [dict(fold="g", model="m", p_raw=0.5, label=y) for y in (0, 1)]
        ref = dict(fold="g", model="m", variant="raw", auroc=0.5, brier=0.25, n=2)
        metrics(data, [ref])
        for change in (dict(auroc=1), dict(brier=0.3), dict(n=9), dict(fold="other")):
            with self.assertRaises(ValueError):
                metrics(data, [ref | change])

    def test_aggregate_receipt(self):
        receipt = read(HERE / "receipt.json")
        for name in ("geometry.json", "checks.json"):
            self.assertEqual(sha(HERE / name), receipt["aggregate_sha256"][name])
        counts = read(HERE / "geometry.json")["counts"]
        self.assertEqual(
            sum(
                counts[k]
                for k in ("rejected", "accepted_correct", "accepted_incorrect")
            ),
            60696,
        )
        self.assertFalse(receipt["original_checks_complete"])
        self.assertEqual(list(receipt["original_verifier"].values()).count("SKIP"), 6)
        checks = read(HERE / "checks.json")
        self.assertFalse(checks["historical_v3_comparison"]["same_input_bytes"])
        self.assertEqual(checks["source"]["pilot_primary_disagreements"], 0)
        for version in ("v3", "v4", "v5"):
            self.assertEqual(checks[version]["registered_prediction_rows"], 3600)
            self.assertTrue(
                checks[version]["same_registered_predictions_across_mac_protocols"]
            )
            self.assertTrue(checks[version]["leakage_pass"])
