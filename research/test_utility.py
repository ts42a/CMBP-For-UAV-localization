import csv
import unittest
from fractions import Fraction as F
from math import sqrt
from pathlib import Path

from research.utility import (
    CELLS,
    GROUPS,
    P1,
    aggregate,
    comparisons,
    interval,
    load,
    table,
)


class UtilityTests(unittest.TestCase):
    def test_strict_crossings(self):
        self.assertEqual(interval([(1, 0), (1, 2)]), "[0,1/2)")
        self.assertEqual(interval([(0, -1)]), "(0,inf)")
        self.assertEqual(interval([(-2, -3), (4, 1)]), "(2/3,4)")
        self.assertEqual(interval([(-1, -1), (1, 1)]), "empty")
        self.assertEqual(interval([(0, 0)]), "empty")
        self.assertEqual(interval([(-1, 1)]), "empty")

    def test_archived_texture_geometry_contrasts(self):
        curves = load()
        with (P1 / "dev_paired.csv").open() as stream:
            for row in csv.DictReader(stream):
                key = row["match"], int(row["budget_pct"]), int(row["tolerance_m"])
                groups = {g: comparisons(curves, *key, g) for g in GROUPS}
                for omit in (None, *GROUPS):
                    delta = aggregate(groups, "equal", omit)[0][0] / (
                        7 if omit is None else 6
                    )
                    field = "final_delta" if omit is None else f"without_{omit}"
                    self.assertAlmostEqual(float(delta), float(row[field]), places=14)

    def test_random_means_and_standard_deviations(self):
        curves = load()
        with (P1 / "dev_random.csv").open() as stream:
            archived = {
                (int(r["budget_pct"]), int(r["tolerance_m"])): r
                for r in csv.DictReader(stream)
            }
        for budget, limit in CELLS:
            moments = []
            for group in GROUPS:
                full = curves["site", 100, limit, group, "always"]
                n, deltas = comparisons(curves, "site", budget, limit, group)
                texture = curves["site", budget, limit, group, "texture"]
                k = int(texture["attempts"])
                mean = F(texture["final_rate"]) - F(deltas[1][0], n)
                r, s = int(full["rescues"]), int(full["spoiled"])
                variance = F(k * (n - k), n - 1) * (F(r + s, n) - F(r - s, n) ** 2)
                moments.append((n, mean, variance / n**2))
            for mode in ("macro", "pooled"):
                weights = [1 if mode == "macro" else n for n, _, _ in moments]
                mean = sum(w * m for w, (_, m, _) in zip(weights, moments)) / sum(
                    weights
                )
                sd = sqrt(
                    sum(w**2 * v for w, (_, _, v) in zip(weights, moments))
                ) / sum(weights)
                for suffix, value in (("mean", mean), ("sd", sd)):
                    self.assertAlmostEqual(
                        float(value),
                        float(archived[budget, limit][f"{mode}_{suffix}"]),
                        places=14,
                    )

    def test_published_intervals(self):
        with Path(__file__).with_name("utility.csv").open() as stream:
            self.assertEqual(
                list(csv.reader(stream)), [list(map(str, row)) for row in table()]
            )
        rows = [r for r in table() if r[0] == "site" and r[3] == "equal" and not r[4]]
        self.assertEqual(sum(r[5] != "empty" for r in rows), 6)
        self.assertEqual(sum(v != "empty" for r in rows for v in r[6:-1]), 40)
        self.assertEqual([r[1:3] for r in rows if r[-1] != "empty"], [[75, 25]])
