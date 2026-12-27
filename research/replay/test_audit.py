"""Offline checks of the redacted replay record."""
import json
from pathlib import Path
import unittest

from research.replay import audit


class PublicReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parents[2]
        cls.record = audit.read(audit.HERE / "summary.json")
        cls.ref, cls.prior = audit.baseline(cls.root)
        cls.changes = cls.record["changed_fresh_sha256_by_record"]

    def test_public_aggregates(self):
        out = audit.results(self.root, self.ref, self.prior, self.changes)
        self.assertEqual(self.record, out)
        self.assertEqual(len(out["group_intervals"]), 7)
        self.assertEqual(out["swiss"]["equal_site"]["accepted_correct"], 7)
        self.assertNotIn("ci95", json.dumps(out["swiss"]))
        self.assertAlmostEqual(out["group_intervals"]["G7"]["observed_ci95"][0], 0.8624417883)
        self.assertAlmostEqual(out["half_budget_texture_minus_geometry"]["wrong_upper95"], 0.003143558)

    def test_digest_change(self):
        tampered = self.changes.copy()
        tampered[next(iter(tampered))] = "0" * 64
        with self.assertRaises(ValueError):
            audit.reconstruct(self.ref, self.prior, tampered)

    def test_missing_record(self):
        with self.assertRaises(ValueError):
            audit.reconstruct(self.ref, self.prior[:-1], self.changes)

    def test_duplicate_record(self):
        with self.assertRaises(ValueError):
            audit.reconstruct(self.ref, self.prior[1:] + self.prior[-1:], self.changes)

    def test_unexpected_replacement(self):
        with self.assertRaises(ValueError):
            audit.reconstruct(self.ref, self.prior, {**self.changes, "1": "0" * 64})


if __name__ == "__main__":
    unittest.main()
