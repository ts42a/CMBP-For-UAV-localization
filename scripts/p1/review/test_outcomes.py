"""Independent outcome verifier tests. Everything is generated in memory."""

import hashlib
import math
import unittest
from unittest.mock import patch
import numpy as np
from pyproj import Geod, Transformer

from . import outcomes as qa


def sample():
    """Unequal cohorts test direct per-attempt weighting with two different radii."""
    photos, draws, pred, fixes, ledger, surveys = {}, {}, {}, {}, {}, []
    transform = Transformer.from_crs(2056, 4326, always_xy=True)
    sphere = Geod(ellps="WGS84")
    for site, count in qa.gate.SITES.items():
        first = site == "yverdon"
        flight = "0045" if first else "ign6"
        for i in range(count):
            key = f"synthetic-{site}-{i}"
            source = hashlib.sha256(key.encode()).hexdigest()
            x = 2600000 + i
            y = 1200000
            lon, lat = transform.transform(x, y)
            u = 5.0 if first else 6.0
            photos[key] = dict(
                site=site,
                source_sha256=source,
                longitude=lon,
                latitude=lat,
                uncertainty_m=u,
            )
            image = f"{key}.JPG"
            survey = dict(
                sha256=source,
                site=site,
                flight=flight,
                exclusions="",
                member=image,
                eligible="1",
                easting_m=x,
                northing_m=y,
                marker_max_m=0.5,
                marker_dem_max_m=1.0,
                leave_one_out_shift_m=0.1,
                surface_shift_m=0.1,
                ppk_error_m=0.1,
                ref_error_m=0.2,
                pose_stress_m=3.0,
                independent_lens_gap_m=0.2,
                surface_gap_m=0.1,
                ppk_residual_m=0.1,
                lever_residual_m=0.1,
                uncertainty_m=1.02 if first else 4.5,
            )
            surveys.append(survey)
            for j in range(9):
                r = (100, 300, 1000)[j // 3]
                k = j % 3
                seed = f"20260927|{flight}|{image}|{r}|{k}"
                uid = hashlib.sha256(seed.encode()).hexdigest()
                state = int.from_bytes(bytes.fromhex(uid[:16]), "little")
                a, b = np.random.default_rng(state).normal(0, 0.5 * r, 2)
                draws[uid] = dict(
                    attempt=uid,
                    photo=key,
                    latitude=lat + b / 110574,
                    longitude=lon + a / (111320 * np.cos(np.radians(lat))),
                    radius=str(r),
                    draw=str(k),
                )
                status = {0: "empty_window", 1: "tile_center_fallback"}.get(
                    j, "patch_similarity"
                )
                n = 0 if j == 0 else 7 * j
                dist = [None, 50, 40, 0, 92, 100, 108, 180, 1800][j]
                reason = (
                    ["empty_window", "tile_center_fallback", "below_20"][j]
                    if j < 3
                    else None
                )
                x2, y2 = (
                    ("", "") if dist is None else sphere.fwd(lon, lat, j * 39, dist)[:2]
                )
                fixes[uid] = dict(
                    n_candidates=min(20, n),
                    attempt=uid,
                    geo_verify_status=status,
                    used_homography=int(j >= 2),
                    fine_inliers=0 if j < 2 else (19 if j == 2 else 20),
                    pred_lat=y2,
                    pred_lon=x2,
                    n_window_tiles=n,
                )
                pred[uid] = dict(
                    attempt=uid,
                    n_window_tiles=n,
                    texture=1.0 if first else 0.0,
                    baseline=0.5,
                )
                primary = [1] if j in (3, 4) else [0, 1] if j == 5 else [0]
                secondary = [1] if j == 3 else [0, 1] if j in (4, 5, 6) else [0]
                ledger[uid] = dict(
                    attempt=uid,
                    accepted=j >= 3,
                    distance_m=dist,
                    rejection=reason,
                    uncertainty_m=u,
                    primary_labels=primary,
                    sensitivity_labels=secondary,
                )
    return photos, draws, pred, fixes, ledger, surveys


class MathTests(unittest.TestCase):
    def test_geodesic(self):
        geod = Geod(ellps="WGS84")
        for lon, lat in [(0, 0), (7, 46), (179.999, -43), (-60, 75)]:
            for distance in (0, 0.05, 5, 100, 5000):
                for angle in range(0, 360, 15):
                    x, y, _ = geod.fwd(lon, lat, angle, distance)
                    value, steps = qa.inverse(lon, lat, x, y)
                    self.assertLess(abs(value - distance), qa.DISTANCE_ATOL_M)
                    self.assertLessEqual(steps, 10)
        self.assertEqual(qa.inverse(0, 0, 0, 0), (0.0, 0))
        with self.assertRaises(ArithmeticError):
            qa.inverse(0, 0, 180, 0)
        with self.assertRaises(AssertionError):
            qa.inverse(0, 0, 0, math.inf)

    def test_endpoint(self):
        for factor in (5.0, 10.0):
            for distance, expected in [
                (100 - factor, (1,)),
                (100 - factor + 0.001, (0, 1)),
                (100 + factor, (0, 1)),
                (100 + factor + 0.001, (0,)),
            ]:
                self.assertEqual(qa.labels(None, distance, factor), expected)
        for reason in qa.REASONS:
            self.assertEqual(qa.labels(reason, 0.0, 10.0), (0,))
        for p in (0.25, 0.75):
            self.assertEqual(qa.bounds(p, (0, 1)), (-0.3125, 0.1875))
        self.assertEqual(qa.bounds(0.5, (0, 1)), (0, 0))

    def test_unique_join(self):
        case = {"attempt": "0" * 64}
        with self.assertRaises(AssertionError):
            qa.gate.keyed([case, case], "attempt", 2)

    def test_chronology(self):
        plan = {"pinned_utc": "2026-01-01T10:00:00Z"}
        receipts = dict(
            forecasts_start={"started_utc": "2026-01-01T10:00:05Z"},
            forecasts={"completed_utc": "2026-01-01T10:00:09Z"},
            fixes_start={"started_utc": "2026-01-01T10:00:20Z"},
            fixes={"completed_utc": "2026-01-01T11:00:20Z"},
        )
        archive = dict(
            receipts, verified_utc="2026-01-01T10:00:10Z", fixes_started=False
        )
        qa_receipt = dict(archive, verified_utc="2026-01-01T10:00:15Z")
        with patch.object(qa.gate, "now", return_value="2026-01-01T12:00:00Z"):
            self.assertEqual(
                qa.chronology(plan, qa_receipt, archive, receipts),
                dict(
                    forecast_seconds=4.0,
                    gap_to_matching_seconds=5.0,
                    matching_seconds=3600.0,
                ),
            )
            receipts["fixes_start"]["started_utc"] = "2026-01-01T10:00:14Z"
            with self.assertRaises(AssertionError):
                qa.chronology(plan, qa_receipt, archive, receipts)

    def test_full_pair(self):
        photos, draws, pred, fixes, ledger, surveys = sample()
        refs = qa.references(photos, draws, surveys)
        groups, diag = qa.aggregate(
            photos, draws, pred, dict(reversed(fixes.items())), ledger, refs
        )
        self.assertEqual(diag["distances"], 135 * 8)
        out = qa.expected(groups, refs)
        for name, n_amb in [("primary", 1), ("sensitivity", 3)]:
            pair = out[name]["equal_site"]
            self.assertEqual(pair["ambiguous"], n_amb * 135)
            self.assertIsNone(pair["point_contrast"])
            self.assertEqual(pair["rejection_reasons"], dict.fromkeys(qa.REASONS, 135))
            # p=1 in first site and p=0 in second. Equal weighting gives half of
            # (9 ± unresolved count) / 9 as texture loss, independent of site counts.
            for observed, sign in zip(pair["contrast_range"], (-1, 1)):
                self.assertAlmostEqual(observed, -0.25 + sign * n_amb / 18)
            self.assertEqual(pair["direction"], "comparator")
        self.assertEqual(out["primary"]["radius_range_m"], [5.0, 6.0])
        self.assertEqual(out["sensitivity"]["radius_range_m"], [10.0, 12.0])
        self.assertEqual(
            out["primary"]["sites"]["vufflens"]["direction"], "indeterminate"
        )
        self.assertEqual(
            out["primary"]["leave_one_site_out"]["vufflens"]["direction"], "comparator"
        )
        fields = ["accepted_correct", "accepted_incorrect", "ambiguous"]
        self.assertEqual(
            [out["primary"]["equal_site"][k] for k in fields], [270, 405, 135]
        )

    def test_reject_invalid_records(self):
        photos, draws, pred, fixes, ledger, surveys = sample()
        refs = qa.references(photos, draws, surveys)
        key = list(fixes)[5]
        for table, changes in [
            (fixes, dict(geo_verify_status="failure")),
            (fixes, dict(fine_inliers=True)),
            (fixes, dict(n_candidates=19)),
            (pred, dict(texture=math.nan)),
            (ledger, dict(primary_labels=[1])),
            (ledger, dict(distance_m=101)),
            (draws, dict(draw="0")),
        ]:
            original = table[key]
            table[key] = dict(original, **changes)
            with self.assertRaises(AssertionError):
                qa.aggregate(photos, draws, pred, fixes, ledger, refs)
            table[key] = original
        miss = dict(fixes)
        del miss[key]
        with self.assertRaises(AssertionError):
            qa.aggregate(photos, draws, pred, miss, ledger, refs)
        surveys[0]["uncertainty_m"] = 2.0
        with self.assertRaises(AssertionError):
            qa.references(photos, draws, surveys)


if __name__ == "__main__":
    unittest.main()
