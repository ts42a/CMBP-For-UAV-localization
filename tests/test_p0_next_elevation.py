"""Offline checks for LV95 sampling, input integrity and survey coverage."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from scripts.p0_next import elevation as dem
from scripts.p0_next import elevation_fetch as source


class ElevationTests(unittest.TestCase):
    def test_complete_tiles_include_required_exposure_margins(self):
        bounds = {
            "vufflens": (2530896, 1157480, 2531644, 1159451),
            "yverdon": (2540599, 1181222, 2540718, 1181380),
        }
        names = set()
        for site, (west, south, east, north) in bounds.items():
            w, s, e, n = source.BOUNDS[site]
            # The coarser pixel centres end 1 m inside the outer tile limits.
            self.assertGreaterEqual(west - 1000 * w - 1, 200)
            self.assertGreaterEqual(south - 1000 * s - 1, 200)
            self.assertGreaterEqual(1000 * e - east - 1, 200)
            self.assertGreaterEqual(1000 * n - north - 1, 200)
            for x in range(w, e):
                for y in range(s, n):
                    for surface in (False, True):
                        names.add(source.filename(x, y, surface))
        self.assertEqual(names, set(source.TILE_SHA))
        self.assertEqual(len(names), 14)

    def test_corrupt_grid_and_tile_are_rejected(self):
        with TemporaryDirectory() as folder:
            p = Path(folder)
            with patch.object(dem, "OUT", p):
                with self.assertRaises(FileNotFoundError):
                    dem.Terrain("yverdon")
                (p / source.GRID).write_bytes(b"corrupt")
                with self.assertRaisesRegex(ValueError, "Changed"):
                    dem.Terrain("yverdon")
            with self.assertRaisesRegex(ValueError, "Changed"):
                source.verify(p / source.GRID, next(iter(source.TILE_SHA)))

    def test_bilinear_centres_borders_and_seam(self):
        with patch.object(dem, "_transformer"):
            t = dem.Terrain("vufflens")
        # A 4 x 4 excerpt at a four-tile junction, in north to south order.
        t.bounds = (2530996, 1157996, 2531004, 1158004)
        t._fields[False] = np.arange(16).reshape(4, 4)
        t._fields[True] = np.arange(256).reshape(16, 16)
        self.assertEqual(t.ln02(2530997, 1158003), 0)
        self.assertEqual(t.ln02(2531003, 1157997), 15)
        self.assertEqual(t.ln02(2531000, 1158000), 7.5)
        self.assertEqual(t.ln02(2531000, 1158000, surface=True), 127.5)
        self.assertEqual(t.ln02(2531000.5, 1157999), 9.75)
        np.testing.assert_allclose(
            t.ln02([2530997, 2530999], [[1158003], [1158001]]), [[0, 1], [4, 5]]
        )
        with self.assertRaisesRegex(ValueError, "outside"):
            t.ln02(2530996.999, 1158002)

    def test_invalid_queries_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "Unknown"):
            dem.Terrain("other")
        with patch.object(dem, "_transformer"):
            t = dem.Terrain("yverdon")
        with self.assertRaisesRegex(ValueError, "Non-finite"):
            t.ln02(2540600, np.nan)
        with self.assertRaisesRegex(ValueError, "Non-finite"):
            t.to_wgs84([2540600, 2540601], 1181300, [400, np.inf])


if __name__ == "__main__":
    unittest.main()
