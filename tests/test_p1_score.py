"""Synthetic Swiss evaluation. No study ledgers, image samples or models are used."""

import csv
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.p1 import score


def forecast(key):
    return dict(attempt=key, baseline=0.5, texture=1, n_window_tiles=23)


def fix(key, metres=0):
    return dict(
        attempt=key,
        geo_verify_status="patch_similarity",
        used_homography=1,
        fine_inliers=20,
        n_window_tiles=23,
        n_candidates=20,
        pred_lat=0.0,
        pred_lon=metres / 111319.49079327357,
    )


def inventory():
    photos, attempts = [], []
    for site, n in (("yverdon", 25), ("vufflens", 110)):
        for i in range(n):
            name = f"synthetic-{site}-{i}"
            photos.append(
                dict(photo=name, site=site, longitude=0, latitude=0, uncertainty_m=5)
            )
            for r in (100, 300, 1000):
                for k in range(3):
                    attempts.append(
                        dict(attempt=str(len(attempts)), photo=name, radius=r, draw=k)
                    )
    return photos, attempts


class AdjudicationTests(unittest.TestCase):
    def test_reference_geodesic_and_patch_threshold(self):
        row = fix("a")
        row["pred_lon"] = 1
        _, (accepted, error), reason = score.adjudicate((0, 0), forecast("a"), row)
        self.assertTrue(accepted)
        self.assertIsNone(reason)
        self.assertAlmostEqual(error, 111319.49079327357)
        row["fine_inliers"] = 19
        self.assertEqual(
            score.adjudicate((0, 0), forecast("a"), row)[1:],
            ((False, error), "below_20"),
        )

    def test_software_errors_are_never_rejections(self):
        for change in [
            dict(pred_lat=""),
            dict(pred_lon=None),
            dict(pred_lat=float("inf")),
            dict(geo_verify_status="error"),
            dict(geo_verify_status="empty_window"),
            dict(n_candidates=19),
            dict(n_window_tiles=22),
            dict(fine_inliers=True),
            dict(used_homography=0),
            dict(fine_inliers=-1),
            dict(pred_lat=91),
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                score.adjudicate((0, 0), forecast("a"), dict(fix("a"), **change))
        for field, value in [
            ("baseline", 0),
            ("texture", True),
            ("texture", float("nan")),
            ("texture", 1.01),
        ]:
            with self.assertRaises(ValueError):
                score.adjudicate(
                    (0, 0), dict(forecast("a"), **{field: value}), fix("a")
                )

    def test_known_rejections_and_incorrect_fixes(self):
        plan, centres = score.roster(*inventory())
        f = {k: forecast(k) for k in plan}
        g = {k: fix(k, 120) for k in plan}
        g["0"].update(
            geo_verify_status="tile_center_fallback", used_homography=0, fine_inliers=0
        )
        g["1"].update(
            geo_verify_status="empty_window",
            used_homography=0,
            fine_inliers=0,
            n_window_tiles=0,
            n_candidates=0,
            pred_lat="",
            pred_lon="",
        )
        f["1"]["n_window_tiles"] = 0
        g["2"].update(fix("2", 0), fine_inliers=19)
        out, ledger = score.evaluate(plan, centres, f, g)
        for analysis in out.values():
            pair = analysis["equal_site"]
            self.assertEqual(pair["rejections"], 3)
            self.assertEqual(set(pair["rejection_reasons"].values()), {1})
            self.assertEqual(pair["accepted_incorrect"], 1212)
            self.assertEqual(pair["point_contrast"], -0.75)
            self.assertEqual(pair["direction"], "comparator")
        self.assertIsNone(ledger["1"]["distance_m"])
        self.assertEqual(ledger["2"]["primary_labels"], (0,))

    def test_photo_sensitivity_bounds_leave_one_site_out(self):
        photos, attempts = inventory()
        photos[0]["uncertainty_m"] = 8
        plan, centres = score.roster(photos, attempts)
        f = {k: forecast(k) for k in plan}
        g = {k: fix(k, 93 if plan[k][0] == "yverdon" else 100) for k in plan}
        for k in ("224", "226"):
            f[k]["texture"] = 0
        out, _ = score.evaluate(plan, centres, f, g)
        first, second = out["primary"], out["sensitivity"]
        self.assertEqual(first["radius_range_m"], [5, 8])
        self.assertEqual(second["radius_range_m"], [10, 16])
        self.assertEqual(first["equal_site"]["ambiguous"], 999)
        self.assertEqual(first["sites"]["yverdon"]["accepted_correct"], 216)
        self.assertEqual(
            first["leave_one_site_out"]["yverdon"]["contrast_range"], [-0.75, 0.25]
        )
        self.assertEqual(
            first["leave_one_site_out"]["vufflens"]["direction"], "texture"
        )
        self.assertEqual(first["equal_site"]["direction"], "indeterminate")
        self.assertIsNone(first["equal_site"]["point_contrast"])
        lower, upper = first["equal_site"]["contrast_range"]
        self.assertAlmostEqual(lower, ((0.25 - 10 / 225) - 0.75) / 2)
        self.assertAlmostEqual(upper, ((0.25 - 1 / 225) + 0.25) / 2)
        self.assertEqual(second["equal_site"]["ambiguous"], 1215)
        self.assertEqual(second["equal_site"]["texture_brier_range"], [0, 1])

    def test_zero_boundary_and_degenerate_ambiguous_range(self):
        plan, centres = score.roster(*inventory())
        f = {k: dict(forecast(k), texture=0.5) for k in plan}
        g = {k: fix(k, 100) for k in plan}
        out, _ = score.evaluate(plan, centres, f, g)
        pair = out["primary"]["equal_site"]
        self.assertEqual(pair["contrast_range"], [0, 0])
        self.assertEqual(pair["direction"], "indeterminate")
        self.assertIsNone(pair["point_contrast"])

    def test_roster_rejects_duplicate_alias_or_draw_and_missing_frame(self):
        photos, attempts = inventory()
        for bad in (
            attempts[9:],
            [attempts[1]] + attempts[1:],
            [dict(attempts[0], draw=1)] + attempts[1:],
        ):
            with self.assertRaises(ValueError):
                score.roster(photos, bad)
        with self.assertRaises(ValueError):
            score.roster(photos[1:], attempts[9:])


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.folder = self.root / "build/p1/run"
        self.folder.mkdir(parents=True)
        self.plan = dict.fromkeys(map(str, range(1215)))
        self.p1 = "a" * 64
        self.pinned = "2026-12-20T00:00:00Z"

    def write(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if type(data) is dict:
            data = json.dumps(data).encode()
        path.write_bytes(data)
        return score.digest(data)

    def seal(self, name, rows, **changes):
        path = self.folder / name
        data = "".join(json.dumps(row) + "\n" for row in rows).encode()
        sha = self.write(path.with_suffix(".jsonl"), data)
        receipt = dict(
            count=1215,
            p0_lock_sha256=score.P0,
            input_sha256=self.p1,
            sha256=sha,
            completed_utc="2026-12-20T01:00:00Z",
        )
        if name == "forecasts":
            self.forecast_pin = sha
        else:
            receipt.update(
                forecasts_sha256=self.forecast_pin, completed_utc="2026-12-20T02:00:00Z"
            )
        self.write(
            path.with_suffix(".start.json"),
            dict(
                started_utc="2026-12-20T00:30:00Z"
                if name == "forecasts"
                else "2026-12-20T01:30:00Z",
                forecasts_sha256=None if name == "forecasts" else self.forecast_pin,
                input_sha256=self.p1,
            ),
        )
        self.write(path.with_suffix(".json"), dict(receipt, **changes))

    def read(self):
        return score.results(
            self.folder, self.plan, self.p1, self.forecast_pin, self.pinned
        )

    def test_early_fix_start_or_recorded_failure_blocks_full_pair(self):
        self.seal("forecasts", map(forecast, self.plan))
        self.seal("fixes", map(fix, self.plan))
        start = self.folder / "fixes.start.json"
        self.write(
            start,
            dict(json.loads(start.read_bytes()), started_utc="2026-12-20T00:59:00Z"),
        )
        with self.assertRaisesRegex(ValueError, "phase order"):
            self.read()
        self.seal("fixes", map(fix, self.plan))
        self.write(self.folder / "FAILED.json", dict(phase="fixes"))
        with self.assertRaisesRegex(ValueError, "failure"):
            self.read()

    def test_duplicate_unknown_missing_extra_fields(self):
        rows = [forecast(k) for k in self.plan]
        for bad in (
            rows[:-1],
            rows + [rows[0]],
            rows[1:] + [forecast("other")],
            rows[1:] + [dict(rows[0], label=1)],
        ):
            self.seal("forecasts", bad)
            with self.assertRaises(ValueError):
                self.read()
        self.seal("forecasts", rows)
        self.seal("fixes", [fix("0")] * 1215)
        with self.assertRaises(ValueError):
            self.read()
        for data in ('{"texture": 1, "texture": 0}', '{"texture": NaN}'):
            with self.assertRaises(ValueError):
                score.decode(data)

    def test_rejects_replaced_files_unbound_receipts_and_wrong_order(self):
        self.seal("forecasts", map(forecast, self.plan))
        for change in [
            dict(completed_utc="2026-12-20T00:00:00Z"),
            dict(forecasts_sha256="wrong"),
            dict(input_sha256="wrong"),
            dict(count=1214),
            dict(sha256="bad"),
            dict(p0_lock_sha256="wrong"),
            dict(extra=1),
        ]:
            self.seal("fixes", map(fix, self.plan), **change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.read()
        self.seal("fixes", map(fix, self.plan))
        with self.assertRaises(ValueError):
            score.results(self.folder, self.plan, self.p1, "replaced", self.pinned)
        self.write(self.folder / "forecasts.jsonl", b"changed")
        with self.assertRaises(ValueError):
            self.read()

    def test_full_delivery_is_reproducible_private_and_bound_to_inputs(self):
        hashes = {}
        for name, rows in zip(("photos", "attempts"), inventory(), strict=True):
            path = self.root / f"build/p0_next/custody/{name}.csv"
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("w", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=rows[0].keys())
                writer.writeheader()
                writer.writerows(rows)
            hashes[name] = score.digest(path.read_bytes())
        code = {
            p: self.write(p, b"fixture")
            for p in ("scripts/p0_next/adjudication.py", "scripts/label_windowed.py")
        }
        p0 = self.write(
            "configs/p0_next_lock.json",
            dict(
                software_sha256=code,
                attempts=1215,
                photos=score.SITES,
                forecast_support_labels=0,
                outcome_access=False,
            ),
        )
        scorer = "scripts/p1/score.py"
        self.p1 = self.write(
            "configs/p1_execution.json",
            dict(
                code_sha256={scorer: self.write(scorer, b"fixture")},
                p0_lock_sha256=p0,
                photos_sha256=hashes["photos"],
                attempts_sha256=hashes["attempts"],
                attempts=1215,
                sites=list(score.SITES),
                label_budget=0,
                endpoint_m=100,
                accept_rule="patch_20",
                pinned_utc=self.pinned,
                map_receipt_sha256=self.write(
                    "build/p1/static/receipt.json", b"fixture"
                ),
                procedure_sha256=self.write("reports/p1/procedure.md", b"fixture"),
            ),
        )
        with patch.multiple(
            score, P0=p0, PHOTOS=hashes["photos"], ATTEMPTS=hashes["attempts"]
        ):
            self.seal("forecasts", map(forecast, self.plan))
            self.seal("fixes", map(fix, reversed(self.plan)))
            sha = score.run(self.root, self.forecast_pin)
            self.assertEqual(sha, score.run(self.root, self.forecast_pin))
            raw = score.verified(self.root / "reports/p1/evaluation.json", sha)
            self.assertNotIn(b"synthetic-", raw)
            self.assertNotIn(b'"attempt"', raw)
            report = json.loads(raw)
            self.assertEqual(report["primary"]["equal_site"]["point_contrast"], 0.25)
            ledger = score.verified(
                self.root / "build/p1/evaluation/adjudication.jsonl",
                report["private_ledger_sha256"],
            )
            self.assertEqual(len(ledger.splitlines()), 1215)
            self.write("build/p0_next/custody/photos.csv", b"changed")
            with self.assertRaisesRegex(ValueError, "Digest mismatch"):
                score.run(self.root, self.forecast_pin)
