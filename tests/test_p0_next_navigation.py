"""Offline tests for the EPFL timing, survey, projection and identity audit."""

from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np
from tifffile import imwrite

from scripts.p0_next import navigation as nav
from scripts.p0_next import navigation_fetch as fetch


class GeometryTests(unittest.TestCase):
    def test_angle_order_and_axis_signs(self):
        np.testing.assert_allclose(nav.rotations([0, 0, 0]), np.diag([1, -1, -1]))
        np.testing.assert_allclose(
            nav.rotations([0, 0, 90]) @ [1, 0, 0], [0, 1, 0], atol=1e-14
        )
        np.testing.assert_allclose(
            nav.rotations([90, 90, 0]) @ [0, 0, 1], [-1, 0, 0], atol=1e-14
        )
        np.testing.assert_allclose(
            nav.rotations([90, 90, 0]) @ [1, 0, 0], [0, 1, 0], atol=1e-14
        )

    def test_frame_coordinates_and_inverse(self):
        np.testing.assert_allclose(nav.ray(nav.PRINCIPAL), [0, 0, 1], atol=1e-14)
        self.assertGreater(np.linalg.norm(nav.ray(nav.CENTRE)[:2]), 0.010)
        sample = np.array([[0, 0], [5120, 3840], [5120, 0], [0, 3840], nav.CENTRE])
        for lens in [nav.RELEASE, nav.CAL2]:
            np.testing.assert_allclose(
                nav.distort(nav.ray(sample, lens)[:, :2], lens), sample, atol=1e-8
            )
        for x in [[-1, 100], [20, 4000], [np.nan, 100]]:
            with self.assertRaises(ValueError):
                nav.ray(x)

    def test_height_is_not_local_up(self):
        x = np.array([[0.0, 0.0, 0.0], [0.0, 3000.0, 500.0]])
        y = nav.xyz_transform(nav.WGS, x)
        np.testing.assert_allclose(y[0], [6.55, 46.55, 0], atol=1e-6)
        self.assertGreater(y[1, 2] - x[1, 2], 0.7)
        np.testing.assert_allclose(
            nav.xyz_transform(nav.WGS, y, inverse=True), x, atol=1e-6
        )

    def test_forward_first_intersection(self):
        class Terrain:
            def height(self, e, n, *, surface=False):
                return np.where(surface & (e > 9) & (e < 11), 50.0, 0.0)

        c = np.array([[0.0, 0.0, 100.0]])
        d = np.array([[0.2, 0.0, -1.0]])
        np.testing.assert_allclose(nav.intersect_plane(c, d, 0.0), [[20.0, 0.0, 0.0]])
        with patch.object(nav, "lv95", lambda v: v):
            ground, _ = nav.intersect_terrain(c, d, Terrain())
            surface, _ = nav.intersect_terrain(c, d, Terrain(), surface=True)
            np.testing.assert_allclose(ground, [[20.0, 0.0, 0.0]], atol=1e-6)
            np.testing.assert_allclose(surface, [[10.0, 0.0, 50.0]], atol=1e-6)
            with self.assertRaises(ValueError):
                nav.intersect_terrain(c, -d, Terrain())
            with self.assertRaises(ValueError):
                nav.intersect_terrain(c * 4, d, Terrain())

    def test_all_markers_must_pass(self):
        errs = nav.max_by_photo(3, [0, 0, 2], np.array([0.01, 3, 2]))

        def eligible(value):
            return nav.qc(True, 0.15, 0.30, 20, value, False, 2)

        self.assertEqual(eligible(errs[0]), "control")
        self.assertEqual(eligible(errs[1]), "missing_control")
        self.assertEqual(eligible(errs[2]), "")
        self.assertEqual(eligible(float("nan")), "missing_control")
        self.assertEqual(
            nav.qc(False, 0.16, 0.31, 20.01, 3, True, 2.1),
            "ppk_quality|ppk_interpolation|lever|tilt|control|angle_check|surface",
        )

    def test_keyed_join(self):
        ids = np.array([1, 2, 5])
        data = np.array([[5, 2], [1, 4], [2, 6]])
        np.testing.assert_array_equal(nav.keyed(ids, data, 0)[:, 1], [4, 6, 2])
        for bad in [data[:2], np.vstack([data, data[0]]), data[[0, 0, 2]]]:
            with self.assertRaises(ValueError):
                nav.keyed(ids, bad, 0)


class ConditionalBoundTests(unittest.TestCase):
    def test_orientation_free_cone(self):
        from scripts.p0_next.navigation_check import upper_radius

        # Unknown roll about the vector to a surveyed point does not change
        # either observation. Sweep that family and both height extremes.
        u = nav.ray([3820.0, 2200.0])
        u = u / np.linalg.norm(u)
        c = np.array([[0.0, 0.0, 120.0]])
        marker = np.array([[16.0, 23.0, 0.0]])
        v = (marker - c)[0]
        v /= np.linalg.norm(v)
        start = nav.Rotation.align_vectors(v, u)[0]
        candidate = nav.ray(nav.CENTRE)
        centre = np.array([[8.0, -10.0, 0.0]])
        bound = upper_radius(c, marker, np.array([[3820.0, 2200.0]]), centre)[0]
        self.assertLess(bound, 110)
        for az in np.linspace(0, 2 * np.pi, 73):
            w = nav.Rotation.from_rotvec(az * v).apply(start.apply(candidate))
            for z in [-5, 0, 5]:
                target = nav.intersect_plane(c, w, z)
                self.assertLess(np.linalg.norm((target - centre)[0, :2]), bound)

    def test_unbounded_geometry_rejected(self):
        from scripts.p0_next.navigation_check import upper_radius

        with self.assertRaisesRegex(ValueError, "horizon"):
            upper_radius(
                np.array([[0.0, 0.0, 1.0]]),
                np.array([[90.0, 5.0, 0.0]]),
                np.array([[4600.0, 800.0]]),
                np.array([[0.0, 0.0, 0.0]]),
            )


class TimingAndIntegrityTests(unittest.TestCase):
    def test_time_of_week(self):
        self.assertEqual(
            nav.gps_utc("2018-06-21", 345618.25), "2018-06-21T00:00:00.250000Z"
        )
        with self.assertRaises(ValueError):
            nav.gps_utc("2018-06-21", 0)

    @staticmethod
    def pulses(values, ids, seconds=(1, 0, 2, 3, 4)):
        data = BytesIO()
        with ZipFile(data, "w") as z:
            z.writestr("X/Master/test.18N", "  18     LEAP SECONDS\n")
            z.writestr(
                "X/Rover/test.18o",
                "".join(
                    f" 18  6 21  0  0 {s:10.7f}  5  1\n   EXTERNAL EVENT XA in GPS time\n"
                    for s in seconds
                ),
            )
        with ZipFile(data) as z:
            return nav.pulse_check(
                z, "2018-06-21", np.array(values) + 345600, np.array(ids)
            )

    def test_pulses_preserve_gap_reject_reassignment(self):
        indices, us = self.pulses([2, 4], [100, 102])
        np.testing.assert_array_equal(indices, [2, 4])
        self.assertEqual(max(us), 0)
        for values, ids in [
            ([2, 4], [100, 101]),
            ([2, 4.000001], [100, 102]),
            ([3, 4], [100, 102]),
        ]:
            with self.assertRaises(ValueError):
                self.pulses(values, ids)
        with self.assertRaises(ValueError):
            self.pulses([2, 4], [100, 102], (0, 2, 2, 3, 4))

    def test_resume_archive_from_exact_byte_and_verify(self):
        from types import SimpleNamespace
        import hashlib

        value = bytes(range(40))
        fake = {"ign6XL.zip": (4705381, len(value), hashlib.md5(value).hexdigest())}
        requests = []

        def serve(cmd, stdout):
            start, end = map(int, cmd[cmd.index("--range") + 1].split("-"))
            requests.append((start, end))
            stdout.write(value[start : end + 1])
            return SimpleNamespace(returncode=0)

        with (
            TemporaryDirectory() as tmp,
            patch.object(fetch, "DATA", Path(tmp)),
            patch.object(fetch, "FILES", fake),
            patch.object(fetch, "BLOCK", 12),
            patch.object(fetch.subprocess, "run", serve),
        ):
            name = "ign6XL.zip"
            (Path(tmp) / (name + ".part")).write_bytes(value[:7])
            (Path(tmp) / (name + ".7.part")).write_bytes(value[7:10])
            for block in fetch.blocks(name):
                fetch.get_range(block)
            self.assertEqual(requests, [(10, 18), (19, 30), (31, 39)])
            with patch("builtins.print"):
                fetch.complete(name)
            self.assertEqual((Path(tmp) / name).read_bytes(), value)
            (Path(tmp) / name).write_bytes(bytes(40))
            with self.assertRaisesRegex(ValueError, "publisher"):
                fetch.verify(Path(tmp) / name, name)

    def test_corrupt_or_missing_archive(self):
        with TemporaryDirectory() as tmp, patch.object(fetch, "DATA", Path(tmp)):
            path = Path(tmp) / "ign8.eo"
            with self.assertRaises(FileNotFoundError):
                fetch.metadata(path.name)
            path.write_bytes(b"bad")
            with self.assertRaises(ValueError):
                fetch.metadata(path.name)
            with self.assertRaises(ValueError):
                fetch.verify(path, "ign6XL.zip")

    def test_bad_image_header(self):
        image = BytesIO()
        imwrite(image, np.zeros((4, 4), dtype=np.uint8))
        with self.assertRaisesRegex(ValueError, "geometry"):
            nav.check_image(image.getvalue())


if __name__ == "__main__":
    unittest.main()
