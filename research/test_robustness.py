import json
import unittest
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from research.robustness import (
    PAD,
    Band,
    analyze,
    ceilings,
    excess_parts,
    rank_counts,
    study,
)


class RobustnessTests(unittest.TestCase):
    def test_all_relabelings_including_ties(self):
        p = [F(i, 100) for i in (11, 20, 20, 65, 71, 95)]
        labels = list(product((0, 1), repeat=len(p)))

        def reduction(y):
            return F(1, 4) - sum((q - v) ** 2 for q, v in zip(p, y)) / len(p)

        best = [max(reduction(y) for y in labels if sum(y) == k) for k in range(7)]
        for y in labels:
            bands = [
                Band(3, sum(y[i : i + 3]), p[i], sum(p[i : i + 3]) / 3, p[i + 2])
                for i in (0, 3)
            ]
            limits = list(ceilings(bands, reduction(y)))
            level, within = excess_parts(bands, reduction(y))
            mean = sum(p) / len(p)
            flat_loss = sum((mean - v) ** 2 for v in y) / len(p)
            self.assertEqual(level, flat_loss - F(1, 4))
            self.assertEqual(within, F(1, 4) - reduction(y) - flat_loss)
            self.assertEqual(len(limits), len(best))
            for bound, exact in zip(limits, best):
                self.assertGreaterEqual(bound, exact)

            ranks = rank_counts(bands)
            pairs = [(a, b) for a, u in zip(p, y) if u for b, v in zip(p, y) if not v]
            wins = sum((a > b) + F(a == b, 2) for a, b in pairs)
            self.assertEqual(ranks["pairs"], len(pairs))
            self.assertLessEqual(ranks["min_wins"], wins)
            self.assertLessEqual(wins, ranks["max_wins"])

    def test_rounding_can_obscure_band_order(self):
        score = dict(
            attempts=9,
            photos=1,
            accepted=2,
            accepted_correct=1,
            rejections=7,
            comparator_brier=F(1, 4),
            ambiguous=0,
            software_failures=0,
        )
        bands = [
            Band(4, 1, 0, F(1, 4), F(1, 2)),
            Band(5, 0, F(1, 2) + 2 * PAD, F(3, 4), 1),
        ]
        with self.assertRaisesRegex(ValueError, "strictly separated"):
            analyze(bands, score)

    def test_released_summaries(self):
        result = study()
        self.assertEqual(
            result, json.loads(Path(__file__).with_name("results.json").read_text())
        )
        for site, needed in (("yverdon", 63), ("vufflens", 298)):
            row = result["sites"][site]
            self.assertEqual(row["necessary_successes_for_site_tie"], needed)
            self.assertLess(row["acceptance_count_reduction_upper"], 0)
            self.assertLess(row["band_reweighting_reduction_upper"], 0)
            ranks, extra = row["auroc"], row["one_extra_top_success"]
            self.assertLess(2 * ranks["max_wins"], ranks["pairs"])
            self.assertLess(2 * extra["min_wins"], extra["pairs"])
            self.assertGreater(2 * extra["max_wins"], extra["pairs"])
