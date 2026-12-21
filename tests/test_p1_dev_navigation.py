"""Development-only selection, fallback accounting and paired risk checks."""

from unittest import TestCase, skipUnless
from unittest.mock import patch

import numpy as np
import pandas as pd

from scripts.p1 import dev_navigation as nav


class NavigationTests(TestCase):
    def test_random_moments_match_all_two_of_four_subsets(self):
        from itertools import combinations

        data = pd.DataFrame(
            [
                dict(
                    site="group",
                    policy="always",
                    opportunities=4,
                    rescues=2,
                    spoiled=1,
                    prior_rate=0.25,
                    tolerance_m=100,
                )
            ]
        )
        moments = nav.random_reference(data).set_index("budget_pct").loc[50]
        exhaustive = [
            (1 + sum(subset)) / 4 for subset in combinations([1, 1, -1, 0], 2)
        ]
        self.assertAlmostEqual(moments.pooled_mean, np.mean(exhaustive))
        self.assertAlmostEqual(moments.pooled_sd, np.std(exhaustive))

    def test_fallback_boundaries_denominators_and_costs(self):
        # One rescue, one spoil, one skip, one rejected empty search, one correct but worse.
        frame = pd.DataFrame(
            dict(
                region=["01"] * 5,
                filename=["a", "a", "b", "c", "d"],
                radius_m=[100] * 5,
                accepted=[1, 1, 1, 0, 1],
                truth_dist_to_center_m=[110, 100, 120, 30, 5],
                geodesic_error_m=[100, 125, 10, np.nan, 40],
                runtime_s=[1, 2, 3, 4, 5],
                frame_setup_s=[10] * 5,
            )
        )
        take = np.array([True, True, False, True, True])
        a, b, c = nav.evaluate(frame, take)
        self.assertEqual([v["tolerance_m"] for v in (a, b, c)], [25, 50, 100])
        self.assertEqual((c["rescues"], c["spoiled"], c["wrong"]), (1, 1, 1))
        self.assertEqual(c["increased_error"], 2)
        self.assertEqual(c["correct_but_worse"], 1)
        self.assertEqual(c["precision"], 2 / 3)
        self.assertEqual(c["wrong_per_attempt"], 1 / 4)
        self.assertEqual(c["final_rate"], 3 / 5)
        self.assertEqual(c["median_m"], 100)
        self.assertEqual(c["historical_seconds_per_opportunity"], (12 + 30) / 5)
        self.assertEqual(c["separate_setup_seconds_per_opportunity"], (12 + 40) / 5)
        for v in nav.evaluate(frame, ~np.ones(5, dtype=bool)):
            self.assertTrue(
                np.isnan(v["wrong_per_attempt"]) and np.isnan(v["precision"])
            )
            self.assertEqual(v["final_rate"], v["prior_rate"])

    def test_quota_and_rank_do_not_require_outcomes(self):
        x = pd.DataFrame(
            dict(
                group_7=["G1"] * 8 + ["G2"] * 8,
                radius_m=[300, 100] * 8,
                offset_k=[0] * 16,
                geometry=np.arange(16) / 16,
                texture=1 - np.arange(16) / 16,
            )
        )
        for mode, budget, policy, take in nav.selections(x):
            for i in (0, 8):
                n = budget * 8 // 100
                actual = take[i : i + 8]
                self.assertEqual(actual.sum(), n)
                if mode == "scenario":
                    self.assertEqual(actual[::2].sum(), n // 2)
                if policy == "texture":
                    np.testing.assert_array_equal(actual, np.arange(8) < n)
                if policy == "geometry":
                    np.testing.assert_array_equal(actual, np.arange(8) >= 8 - n)

    def test_reject_modified_or_misaligned_forecast(self):
        rows = pd.DataFrame(
            [
                dict(
                    region="01",
                    filename="a",
                    radius_m=100,
                    offset_k=0,
                    label=1,
                    p_cal_fe=0.2,
                )
            ]
        )
        scores = rows.drop(columns=["p_cal_fe"]).assign(texture=0.2, geometry=0.5)
        nav.check_scores(rows, scores)
        for change in [
            dict(label=0),
            dict(geometry=np.nan),
            dict(texture=0.21),
            dict(region="02"),
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                nav.check_scores(rows, scores.assign(**change))
        with (
            patch.object(nav, "digest", return_value="changed"),
            patch.object(nav, "MANIFEST") as manifest,
        ):
            manifest.read_text.return_value = '{"outputs":{"locked.csv":"original"}}'
            with self.assertRaisesRegex(ValueError, "manifest"):
                nav.load()

    def test_paired_uses_equal_group_weight_and_matching_counts(self):
        data = pd.DataFrame(
            dict(
                site=list("ABCDEFG"),
                attempts=np.arange(1, 8),
                policy="geometry",
                final_rate=0.4,
                wrong_per_attempt=0.1,
            )
        )
        texture = data.assign(
            policy="texture",
            final_rate=[0.75] + [0.4] * 6,
            wrong_per_attempt=[0.17] + [0.1] * 6,
        )
        contrast = nav.paired(pd.concat([data, texture]))
        self.assertAlmostEqual(contrast["final_delta"], 0.05)
        self.assertAlmostEqual(contrast["without_A"], 0)
        self.assertAlmostEqual(contrast["wrong_delta"], 0.01)
        self.assertAlmostEqual(
            contrast["wrong_upper95"], 0.01 * (1 + 1.94318), places=6
        )
        with self.assertRaisesRegex(ValueError, "unequal"):
            nav.paired(pd.concat([data, texture.assign(attempts=5)]))

    @skipUnless(
        all(
            p.is_file()
            for p in (nav.OUTCOMES, nav.PREDICTIONS, nav.SCORES, nav.MANIFEST)
        ),
        "Private development caches unavailable",
    )
    def test_private_quarantine_replay(self):
        rows = nav.load()
        self.assertEqual(len(rows), 58995)
        data = nav.curves(rows)
        always = data[(data.site == "pooled") & (data.policy == "always")].set_index(
            "tolerance_m"
        )
        self.assertEqual(always.wrong.tolist(), [13770, 3303, 811])
        self.assertEqual(always.rescues[100], 17263)
        self.assertEqual(always.spoiled[100], 84)
        self.assertEqual(always.worse_correct_at_r100[100], 1608)
        contrasts = nav.comparisons(data)
        self.assertEqual(len(contrasts), 18)
        self.assertTrue((contrasts.wrong_upper95 > nav.MAX_WRONG_INCREASE).all())
