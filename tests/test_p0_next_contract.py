"""Synthetic-only tests of the Swiss private staging and blind input boundary."""

from io import BytesIO
from pathlib import Path
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

from scripts.p0_next import yverdon as y, mosaic, custody, blind
from scripts.p0_next.adjudication import possible_labels, contrast
from scripts.p0.transfer import COLUMNS
from scripts.label_windowed import offset_for, shift


class Flat:
    def ln02(self, e, n, surface=False):
        return 1.0 if surface else 0.0


class ReferenceTests(unittest.TestCase):
    def test_event_gps_leap_and_time_zone(self):
        self.assertEqual(
            y.utc(223789.814773).isoformat(), "2020-01-07T14:09:31.814773+00:00"
        )

    def test_bad_brackets_and_offset_sign(self):
        pos = np.array([[2087, 1, 46, 7, 520, 1], [2087, 1.2, 46, 7, 520, 1.0]])
        delta = np.array([0.01, -0.02, -0.193])
        centre = y.lv(7.0, 46.0, 520.0) + delta
        self.assertEqual(y.ppk_check(1.1, centre, delta, pos, {1, 1.2}), (True, 0))
        self.assertFalse(y.ppk_check(1.1, centre, delta, pos, {1})[0])
        pos[1, 5] = 2
        self.assertFalse(y.ppk_check(1.1, centre, delta, pos, {1, 1.2})[0])
        with self.assertRaises(ValueError):
            y.ppk_check(1.3, centre, delta, pos, {1, 1.2})

    def test_withheld_rays_find_displaced_control(self):
        K = np.array([[3500.0, 0.0, 2736.0], [0.0, 3500.0, 1824.0], [0.0, 0.0, 1.0]])
        camera = np.array([94.0, 80.0, 50.0])
        xy = [(-8, 5), (11, -8), (-12, -14), (13, 12)]
        pins = {
            i: (y.MID + [70 * a, -70 * b], np.array([94.0 + a, 80.0 + b, 0.0]))
            for i, (a, b) in enumerate(xy)
        }
        point, heading, tilt, dsm, checks = y.project(
            camera, pins, K, np.zeros(5), Flat()
        )
        np.testing.assert_allclose(point, [94.0, 80.0, 0.0], atol=1e-8)
        self.assertLess(max(c["error_m"] for c in checks), 1e-7)
        self.assertLess(dsm, 1e-8)
        pins[0][1][0] += 6
        checks = y.project(camera, pins, K, np.zeros(5), Flat())[-1]
        self.assertAlmostEqual(checks[0]["error_m"], 6)

    def test_pp_vs_geometric_centre(self):
        K = np.array([[3500.0, 0.0, 2746.0], [0.0, 3500.0, 1824.0], [0.0, 0.0, 1.0]])
        ray = y.rays([y.MID], K, np.zeros(5))[0]
        self.assertAlmostEqual(ray[0] / ray[2], -10 / 3500)
        point = y.ground(
            np.array([0.0, 0.0, 50.0]), np.array([0.02, 0.01, -1.0]), Flat()
        )
        np.testing.assert_allclose(point, [1.0, 0.5, 0.0])

    def test_mosaic_grid(self):
        for site in mosaic.BOUNDS:
            g = mosaic.grid(site)
            c = np.array([0, g["width"] - 1])
            r = np.array([0, g["height"] - 1])
            x, yy = mosaic.source_xy(site, g, r, c)
            h, w = mosaic.shape(site)
            self.assertTrue(0 < x[0] < x[1] < w and 0 < yy[0] < yy[1] < h)
            self.assertAlmostEqual(float(np.mean(x)), w / 2, delta=35)
            self.assertGreater(g["width"], w * 1.9)

    def test_resampling_across_seams_and_no_padding(self):
        tile = np.random.default_rng(4).integers(256, size=(160, 160, 3), dtype="u1")
        out = np.empty((128, 128, 3), "u1")
        with patch.object(mosaic, "BLOCK", 64):
            mosaic.resample(tile, out, lambda r, c: (c + 9, r + 8))
            np.testing.assert_array_equal(out, tile[8:136, 9:137])
            with self.assertRaises(ValueError):
                mosaic.resample(tile, out, lambda r, c: (c - 1, r))

    def test_source_hash_and_path_binding(self):
        from scripts.p0_next.heig_fetch import validate

        with self.assertRaises(ValueError):
            validate(b"bad", dict(size=3, lfs={"oid": "abc"}, path="p"))
        with self.assertRaises(ValueError):
            validate(b"", dict(size=1, path="p"))


class BoundaryTests(unittest.TestCase):
    def test_query_has_no_metadata(self):
        for mode, fmt in [("L", "TIFF"), ("RGB", "JPEG")]:
            data = BytesIO()
            photo = Image.new(mode, (32, 42), 100 if mode == "L" else (20, 80, 40))
            ex = Image.Exif()
            ex[270] = "private flight identifier"
            photo.save(data, format=fmt, exif=ex)
            array = custody.strip(data.getvalue(), (32, 42))
            self.assertEqual(type(array), np.ndarray)
            self.assertFalse(hasattr(array, "filename"))
            self.assertNotIn(b"private", array.tobytes())
            expected = np.asarray(Image.open(BytesIO(data.getvalue())).convert("RGB"))
            np.testing.assert_array_equal(blind.query_bgr(array), expected[:, :, ::-1])
            with self.assertRaises(ValueError):
                custody.strip(data.getvalue(), (42, 32))

    def test_priors_are_v1_draws_without_rounding(self):
        r = dict(site="vufflens", flight="ign6", member="hidden/path/unit.tif")
        g = mosaic.grid(r["site"])
        lat, lon = g["north"] - 0.04, g["west"] + 0.05
        items = list(custody.priors(r, lon, lat))
        self.assertEqual(len(items), 9)
        for p, k, slack in items:
            a = offset_for(20260927, r["flight"], Path(r["member"]).name, p.radius, k)
            self.assertEqual((p.latitude, p.longitude), shift(lat, lon, *a))
            self.assertGreater(slack, 0)
        with self.assertRaises(ValueError):
            list(custody.priors(r, g["west"], g["north"]))

    def test_no_support_or_identity_fields(self):
        data = {k: 1.0 for k in COLUMNS["texture"]}
        data["log_radius"] = float(np.log(100))
        for field in [
            "future_label",
            "availability",
            "latitude",
            "file",
            "source",
            "truth",
            "history",
            "image",
        ]:
            with self.assertRaises(ValueError):
                blind.predict({**data, field: 1})
        with self.assertRaises(TypeError):
            blind.predict(data, labels=[1])
        with self.assertRaises(ValueError):
            blind.Prior(float("nan"), 10.0, 300)
        with self.assertRaises(ValueError):
            blind.Prior(40.0, 10.0, 10)

    def test_real_texture_contract_with_synthetic_map(self):
        g = dict(
            height=1536, width=1536, north=46.8, west=6.6, sx=0.000003, sy=0.000002
        )
        rgb = np.random.default_rng(43).integers(
            256, size=(1536, 1536, 3), dtype=np.uint8
        )
        idx = blind.map_index(g, rgb)
        with self.assertRaises(ValueError):
            blind.map_index(g, rgb, embedder=np.zeros((4, 384)))
        idx.embs = np.zeros(
            (4, 384)
        )  # Only the old feature service needs a placeholder.
        for prior in (blind.Prior(46.799, 6.602, 300), blind.Prior(46.81, 6.62, 100)):
            a = blind.features(idx, prior)
            b = blind.MapFeatureService(idx).extract(
                prior.latitude, prior.longitude, prior.radius
            )[0]
            self.assertEqual(a, {k: b[k] for k in COLUMNS["texture"]})
        self.assertEqual(a["n_window_tiles"], 0)

    def test_hard_endpoint(self):
        self.assertEqual(possible_labels(True, 95.0, 5.0), (1,))
        self.assertEqual(possible_labels(True, 105.0, 5.0), (0, 1))
        self.assertEqual(possible_labels(True, 105.01, 5.0), (0,))
        self.assertEqual(possible_labels(False, None, 5.0), (0,))
        for d in [None, -1, float("nan"), True]:
            with self.assertRaises(ValueError):
                possible_labels(True, d, 5.0)

    def test_equal_site_weight_and_missing_attempt(self):
        a = {
            str((s, i, r, k)): (s, (s, i), r, k, 5.0)
            for s, n in [("yverdon", 25), ("vufflens", 110)]
            for i in range(n)
            for r in (100, 300, 1000)
            for k in range(3)
        }
        f = {k: (0.5, 1.0) for k in a}
        fix = {k: (True, 100.0 if v[0] == "vufflens" else 50.0) for k, v in a.items()}
        result = contrast(a, f, fix)
        self.assertEqual(result["equal_site_range"], [-0.25, 0.25])
        self.assertEqual(result["vufflens"]["ambiguous"], 990)
        incomplete = {k: v for k, v in a.items() if v[1] != ("yverdon", 0)}
        with self.assertRaises(ValueError):
            contrast(
                incomplete,
                {k: f[k] for k in incomplete},
                {k: fix[k] for k in incomplete},
            )
        f.pop(next(iter(f)))
        with self.assertRaises(ValueError):
            contrast(a, f, fix)


class ClosedTests(unittest.TestCase):
    def test_cache_cleared_even_after_match_failure(self):
        from unittest.mock import Mock

        index = Mock()
        rgb = np.zeros((16, 16, 3), np.uint8)
        with patch(
            "windowed_matcher.QueryContext", side_effect=RuntimeError("stopped")
        ):
            with self.assertRaisesRegex(RuntimeError, "stopped"):
                blind.localize(index, blind.Prior(46.0, 7.0, 100), rgb, None, {}, None)
        self.assertEqual(index.clear_cache.call_count, 2)

    def test_seal_rejects_replacement_support_or_outcomes(self):
        from scripts.p0_next.seal import verify

        lock = dict(
            outcome_access=False, forecast_support_labels=0, private_sha256="test"
        )
        verify(lock, lock.copy())
        with self.assertRaises(ValueError):
            verify(lock, dict(lock, private_sha256="other"))
        for update in [dict(outcome_access=True), dict(forecast_support_labels=1)]:
            other = dict(lock, **update)
            with self.assertRaises(ValueError):
                verify(other, other)

    def test_incomplete_or_repeated_draw_blocked(self):
        from scripts.p0_next.seal import completeness

        selected = [dict(sha256="a")]
        images = [dict(source_sha256="a", photo="b")]
        attempts = [
            dict(photo="b", radius=r, draw=k, attempt=f"{r}_{k}")
            for r in [100, 300, 1000]
            for k in range(3)
        ]
        self.assertEqual(completeness(selected, images, attempts), (1, 9))
        for x in [
            attempts[:-1],
            attempts[:-1] + [attempts[0]],
            attempts[:-1] + [dict(attempts[0], attempt="extra")],
        ]:
            with self.assertRaises(ValueError):
                completeness(selected, images, x)

    def test_reconstructed_roster_uses_exact_coordinates(self):
        import tempfile

        rows = [dict(attempt="a", latitude=46.0, longitude=7.0)]
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(custody, "PRIVATE", Path(folder)),
        ):
            custody.write_rows("attempts", rows, False)
            custody.write_rows("attempts", rows, True)
            rows[0]["latitude"] += 1e-10
            with self.assertRaises(ValueError):
                custody.write_rows("attempts", rows, True)

    def test_copy_is_verified_and_wont_replace_existing_data(self):
        from scripts.p0_next import seal
        import tempfile

        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            source = root / "file"
            source.write_bytes(b"original")
            target = root / "bundle"
            with (
                patch.object(seal, "BUNDLE", target),
                patch.object(seal, "sources", return_value=[source]),
                patch.object(seal, "manifest", return_value={"file": seal.sha(source)}),
                patch.object(seal, "ROOT", root),
            ):
                lock = dict(sources_sha256=seal.fingerprint({"file": seal.sha(source)}))
                seal.copy_evidence(lock)
                self.assertEqual((target / "file").read_bytes(), source.read_bytes())
                (target / "file").write_bytes(b"unrelated")
                with self.assertRaises(ValueError):
                    seal.copy_evidence(lock)
                self.assertEqual((target / "file").read_bytes(), b"unrelated")

    def test_reject_malformed_grid_even_with_correct_json(self):
        import tempfile

        with (
            tempfile.TemporaryDirectory() as d,
            patch.object(mosaic, "WORK", Path(d)),
            patch.object(mosaic, "grid", return_value=dict(height=4, width=4)),
        ):
            folder = Path(d)
            array = folder / "x.npy"
            np.save(array, np.zeros((4, 4, 3), np.uint8))
            self.assertEqual(mosaic.open_map("x").shape, (4, 4, 3))
            with array.open("ab") as f:
                f.write(b"private data")
            with self.assertRaises(ValueError):
                mosaic.open_map("x")
            np.save(array, np.zeros((4, 3, 4), np.uint8))
            with self.assertRaises(ValueError):
                mosaic.open_map("x")
