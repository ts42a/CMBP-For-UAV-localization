"""Verify the geographic holdout design without any transfer records."""

from types import SimpleNamespace
from unittest import TestCase, skipUnless
from unittest.mock import patch

from scripts.p1 import dev_models as m, dev_scores as s

import numpy as np
import pandas as pd
from scipy.stats import t


class FoldTests(TestCase):
    def test_reject_bad_nine_or_disputed_frame(self):
        photo = pd.DataFrame(
            [
                dict(
                    region="06",
                    num=185,
                    filename="image",
                    group_7="G4",
                    radius_m=r,
                    offset_k=i,
                )
                for r in (100, 300, 1000)
                for i in range(3)
            ]
        )
        m.check_frames(photo)
        for broken in (
            photo.iloc[:-1],
            photo.assign(num=184),
            photo.assign(offset_k=0),
            photo.assign(group_7=["G4"] * 8 + ["G1"]),
        ):
            with self.assertRaises(ValueError):
                m.check_frames(broken)

    def test_exactly_one_outer_and_six_inner_folds(self):
        groups = np.repeat(list("abcdefg"), 9)
        visit = np.zeros((7, len(groups)), dtype=int)
        outer = np.zeros(len(groups), dtype=int)
        for held, tr, te in m.splits(groups):
            self.assertEqual(set(groups[tr]), set(groups).difference(held))
            self.assertEqual(set(groups[te]), set(held))
            if len(held) == 1:
                outer[te] += 1
            else:
                for i, a in enumerate(sorted(set(groups))):
                    if a in held:
                        visit[i, te[groups[te] != a]] += 1
        np.testing.assert_array_equal(outer, np.ones_like(outer))
        for i, a in enumerate(sorted(set(groups))):
            np.testing.assert_array_equal(visit[i], groups != a)

    def test_calibration_excludes_outer_and_inner(self):
        # Encoded held-out IDs make any inadvertent use of the validation group's labels visible.
        g = np.repeat(np.arange(4), 9)
        data = SimpleNamespace(group=g, y=g % 2)
        pred = pd.DataFrame(
            {
                k: np.zeros(len(g))
                for k in m.KEY + ["group_7", "label", "half", "prevalence"]
            }
        )

        def fits(_, tr, te):
            code = sum(2**k for k in set(g[tr])) / 16
            yield "lr_one", np.full(len(te), code)
            yield "gb_one", np.full(len(te), code)

        def calibrate(prob, y, groups):
            for p, a in zip(prob, groups):
                self.assertEqual(p, sum(2**k for k in set(groups) - {a}) / 16)
            np.testing.assert_array_equal(y, groups % 2)
            return lambda x: x, 1.0, 0.0

        with (
            patch.object(m, "ARMS", ("one",)),
            patch.object(m, "raw_fits", fits),
            patch.object(m.frozen.ep, "fit_fe_platt", calibrate),
        ):
            out = m.crossfit(data, pred)
        self.assertEqual(len(out), 8)
        np.testing.assert_array_equal(pred.lr_one_fe, (15 - 2**g) / 16)

    def test_pca_and_scalers_exclude_test(self):
        x = np.random.default_rng(42).normal(size=(60, 20))
        tr = np.arange(40)
        reference = m.projection(x, tr)
        x[40:] = 1e9
        np.testing.assert_allclose(reference[tr], m.projection(x, tr)[tr], atol=1e-10)

    def test_undefined_ranking(self):
        metric = m.frozen.ep.metrics(np.zeros(9, dtype=int), np.repeat(0.5, 9))
        self.assertIsNone(metric["auroc"])
        self.assertIsNone(metric["pr_auc"])
        self.assertEqual(metric["brier"], 0.25)

    def test_site_planning_precision(self):
        n = s.required_sites(0.08247, 0.02)
        self.assertLessEqual(t.ppf(0.975, n - 1) * 0.08247 / np.sqrt(n), 0.02)
        self.assertGreater(t.ppf(0.975, n - 2) * 0.08247 / np.sqrt(n - 1), 0.02)

    @skipUnless((m.OUTPUT / "manifest.json").exists(), "Requires local quarantined run")
    def test_scored_private_output_and_equal_group_weight(self):
        d = s.load()
        self.assertEqual(d[m.KEY[:2]].drop_duplicates().shape[0], 6555)
        fold, flights, plan = s.geography(d)
        self.assertEqual(len(flights), 10)
        self.assertEqual(len(fold), 7)
        self.assertEqual(plan["texture_minus_half"]["paired_flight_groups"], 3)
        np.testing.assert_allclose(
            fold.texture_minus_half.mean(), 0.26168567334 - 0.25, atol=1e-7
        )
        np.testing.assert_allclose(
            fold.texture_minus_geometry.mean(), 0.26168567334 - 0.28033087989, atol=1e-7
        )
        for name in fold.index:
            self.assertAlmostEqual(
                fold.loc[name, "omit_texture_minus_half"],
                fold.drop(name).texture_minus_half.mean(),
            )
        self.assertTrue(
            d[s.PREDICTORS].ge(0).all().all() and d[s.PREDICTORS].le(1).all().all()
        )
        archived = pd.read_csv(m.DEV / "predictions/metrics_per_fold.csv")
        for model, alias in m.ARCHIVE.items():
            for stage, variant in (("raw", "raw"), ("fe", "cal_v2_fe")):
                if stage == "fe" and alias == "prevalence":
                    continue
                key = alias if alias == "prevalence" else f"lr_{alias}_{stage}"
                target = archived[
                    (archived.model == model) & (archived.variant == variant)
                ].set_index("fold")
                actual = ((d[key] - d.label) ** 2).groupby(d.group_7).mean()
                np.testing.assert_allclose(actual, target.sort_index().brier, atol=1e-9)
