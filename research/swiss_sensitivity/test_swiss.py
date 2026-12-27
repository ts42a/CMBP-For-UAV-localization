"""Public consistency checks. No survey photographs or private records are read."""
from copy import deepcopy
import unittest
from pathlib import Path

from importlib.util import module_from_spec, spec_from_file_location

spec = spec_from_file_location("swiss_audit", Path(__file__).with_name("audit.py"))
audit = module_from_spec(spec)
spec.loader.exec_module(audit)


class Swiss(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = audit.HERE.parents[1]
        cls.ref = audit.reference(root)[0]["primary"]
        cls.record = audit.summary(root)

    def test_counts_and_conditional_range(self):
        results = self.record["results"]
        self.assertEqual(sum(results[s]["worse_than_half"] for s in audit.SITES), 135)
        self.assertEqual(sum(results[s]["any_success"] for s in audit.SITES), 2)
        self.assertEqual([round(x, 6) for x in results["equal_sites"]["reduction_percentiles"]],
                         [-0.214974, -0.204211])

    def test_rejects_swapped_endpoints(self):
        row = deepcopy(self.record)
        row["results"]["vufflens"]["reduction_percentiles"].reverse()
        with self.assertRaises(ValueError):
            audit.verify(row, self.ref)

    def test_rejects_pooling(self):
        record = deepcopy(self.record)
        rows = record["results"]
        rows["equal_sites"]["brier"] = sum(
            rows[s]["brier"] * rows[s]["photos"] for s in audit.SITES
        ) / 135
        with self.assertRaises(ValueError):
            audit.verify(record, self.ref)

    def test_rejects_incomplete_blocks(self):
        record = deepcopy(self.record)
        record["results"]["yverdon"]["photos"] -= 1
        with self.assertRaises(ValueError):
            audit.verify(record, self.ref)

    def test_rejects_wrong_influence(self):
        record = deepcopy(self.record)
        record["results"]["equal_sites"]["omit_one_photo_brier_range"][0] += 0.0001
        with self.assertRaises(ValueError):
            audit.verify(record, self.ref)

    def test_rejects_duplicate_key(self):
        with self.assertRaises(ValueError):
            audit.unique([{"attempt": "one"}, {"attempt": "one"}], "attempt")

    def test_manifest(self):
        entries = (audit.HERE / "SHA256SUMS").read_text().splitlines()
        expected = {"summary.json", "plot.py", "audit.py", "README.md", "test_swiss.py"}
        for line in entries:
            digest, name = line.split("  ")
            self.assertIn(name, expected)
            expected.remove(name)
            audit.verified(audit.HERE / name, digest)
        self.assertFalse(expected)


if __name__ == "__main__":
    unittest.main()
