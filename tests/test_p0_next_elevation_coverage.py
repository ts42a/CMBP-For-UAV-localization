"""Ensure the map diagnostic cannot silently include development controls or drop peaks."""

import unittest
import numpy as np

from scripts.p0_next.elevation_coverage import anomalous, centres, coverage


class CoverageTests(unittest.TestCase):
    def test_final_selection_and_duplicate_guard(self):
        header = b"image_id,easting_m,northing_m,eligible,strict_holdout\n"
        a = b"x,1,2,1,0\n"
        b = b"y,3,4,1,1\n"
        np.testing.assert_array_equal(
            centres(header + a + b, "strict_holdout"), [[3, 4]]
        )
        np.testing.assert_array_equal(
            centres(header + a + b, "eligible"), [[1, 2], [3, 4]]
        )
        with self.assertRaises(ValueError):
            centres(header + a + a, "eligible")
        with self.assertRaises(ValueError):
            centres(header + a, "strict_holdout")

    def test_block_edges_and_100m_distance(self):
        xy = np.array([[0, 0], [10, 10], [100, 180], [225, 125], [400, 400]])
        row = dict(e=62.5, n=62.5, status="supported", east_m=4, north_m=4)
        (out,) = anomalous([row], xy)
        self.assertEqual(out["within_template"], 1)
        self.assertEqual(out["within_window"], 2)
        self.assertEqual(out["within_100m_of_window"], 4)
        self.assertEqual(out["nearest_edge_m"], 0)
        self.assertEqual(list(anomalous([dict(row, status="ambiguous")], xy)), [])
        self.assertEqual(list(anomalous([dict(row, north_m=3)], xy)), [])

    def test_unsupported_centres_are_recorded(self):
        rows = [
            dict(e=62.5 + x * 125, n=62.5 + y * 125, status="insufficient_edges")
            for x in range(8)
            for y in range(8)
        ]
        rows[0].update(status="supported", east_m=0, north_m=0)
        xy = np.array([[0, 0], [125, 0], [60, 60]])
        out = coverage(rows, xy, [(0, 0)])
        self.assertEqual(out["targets_in_supported_window"], 2)
        self.assertEqual(out["targets_in_supported_template"], 1)
        self.assertEqual(
            out["cells"]["0-0"]["unsupported_target_windows"], [[187.5, 62.5]]
        )
        with self.assertRaises(ValueError):
            coverage(rows[:-1], xy, [(0, 0)])
