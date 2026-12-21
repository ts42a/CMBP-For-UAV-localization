"""Synthetic map checks for east/north sign, grid spacing and ambiguity handling."""

from io import BytesIO
import struct
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import cv2
import numpy as np

from scripts.p0_next import elevation_registration as reg
from scripts.p0_next import elevation_lidar as lidar


def sample():
    m = np.zeros((250, 250), np.float32)
    for row, col, h, w in [
        (32, 28, 32, 40),
        (174, 120, 25, 39),
        (45, 112, 32, 69),
        (116, 65, 35, 25),
    ]:
        m[row : row + h, col : col + w] = 1
    cv2.line(m, (102, 197), (205, 142), 1, 7)
    return m


class RegistrationTests(unittest.TestCase):
    def test_2019_las_ground_class_and_north_axis(self):
        header = bytearray(227)
        header[:4] = b"LASF"
        header[24:26] = bytes((1, 2))
        struct.pack_into("<HIIBHI", header, 94, 227, 227, 0, 1, 28, 4)
        struct.pack_into("<6d", header, 131, 0.01, 0.01, 0.01, 2540000, 1181000, 0)
        records = [(0, 0, 3, 2), (25, 25, 7, 2), (99999, 99999, 2, 2), (25, 25, 4, 6)]
        data = b"".join(struct.pack("<ii4xHxB12x", *r) for r in records)
        archive = BytesIO()
        with ZipFile(archive, "w") as file:
            file.writestr("2540_1181.las", header + data)
        with patch.object(lidar, "archive", return_value=archive):
            total, count = lidar.ground_intensity((2540, 1181))
        self.assertEqual(count.sum(), 3)
        self.assertEqual(count[-1, 0], 2)
        self.assertEqual(count[0, -1], 1)
        self.assertAlmostEqual(float(total[-1, 0]), np.log(4) + np.log(8), places=5)

    def test_edge_shift_recovered_despite_opposite_contrast(self):
        m = sample()
        for de, dn in [(-4, 5), (5, 0), (0, -2)]:
            gray = np.roll(200 - 150 * m, (-dn, de), axis=(0, 1))
            photo = reg.orientation(reg.smooth(gray), 1.5, 14)
            result = reg.displacement(photo, reg.raised_edges(450 + m * 4, m * 4))
            self.assertEqual(result["status"], "supported")
            self.assertAlmostEqual(result["east_m"], de / 2, delta=0.1)
            self.assertAlmostEqual(result["north_m"], dn / 2, delta=0.1)
            null = reg.displacement(
                photo, reg.raised_edges(450 + m[::-1, ::-1] * 4, m[::-1, ::-1] * 4)
            )
            self.assertEqual(reg.contrast_status(result, null), "supported")
            self.assertNotEqual(reg.contrast_status(null, result), "supported")
            self.assertEqual(reg.contrast_status(result, result), "rotation_ambiguous")

    def test_intensity_and_elevated_clutter_exclusion(self):
        m = sample()
        density = np.ones_like(m) * 4
        photo = reg.orientation(reg.smooth(30 + 100 * m), 1.5, 14)
        for z, expect in [(0, "supported"), (4, "insufficient_edges")]:
            edges = reg.intensity_edges((4 + m) * density, density, np.full_like(m, z))
            result = reg.displacement(photo, edges)
            self.assertEqual(result["status"], expect)
            if z == 0:
                self.assertAlmostEqual(result["east_m"], 0, delta=0.1)
                self.assertAlmostEqual(result["north_m"], 0, delta=0.1)

    def test_boundary_and_repeated_edges_are_unusable(self):
        m = sample()
        photo = reg.orientation(
            reg.smooth(np.roll(100 * m, reg.RADIUS, axis=1)), 1.5, 14
        )
        result = reg.displacement(photo, reg.raised_edges(450 + m * 4, m * 4))
        self.assertEqual(result["status"], "boundary")
        m = np.zeros_like(m)
        m[:, ::12] = 1
        edges = reg.orientation(reg.smooth(100 * m), 1.5, 14)
        self.assertNotEqual(reg.displacement(edges, edges)["status"], "supported")

    def test_nulls_and_failures_in_denominator(self):
        missing = dict(status="insufficient_edges", rotated_status="insufficient_edges")
        bad = dict(status="ambiguous", rotated_status="supported")
        hit = dict(status="supported", rotated_status="ambiguous", east_m=-3, north_m=4)
        rows = [dict(r, rotated_raw=r["rotated_status"]) for r in (missing, bad, hit)]
        out = reg.summary(rows)
        self.assertEqual(out["windows"], 3)
        self.assertEqual(out["eligible"], 2)
        self.assertEqual(out["supported"], 1)
        self.assertEqual(out["rotated_supported"], 1)
        self.assertEqual(out["radial_max_m"], 5)
        self.assertNotIn("radial_max_m", reg.summary(rows[:2]))
