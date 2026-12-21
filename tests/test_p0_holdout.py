"""Offline checks. No release files or external connections needed."""

from io import BytesIO
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

from scripts.p0 import holdout, holdout_fetch


class ReservationTests(unittest.TestCase):
    def test_closed_before_any_data_read(self):
        with patch.dict(holdout.LOCK, approved_for_evaluation=True):
            with self.assertRaisesRegex(ValueError, "unblinding"):
                holdout.audit()

    def test_independence_uses_transitive_groups_and_rejects_nearby_development(self):
        def spec(x):
            return dict(lon1=x, lon2=x + 0.02, lat1=31.1, lat2=31.0)

        specs = {str(i): spec(101) for i in range(12, 22)}
        specs["15"] = spec(101.06)
        specs["16"] = specs["17"] = spec(107)
        for i in range(18, 22):
            specs[str(i)] = spec(112 + 0.06 * (i - 18))
        areas = [(106.99, 31.05, 107.03, 31.3)]
        groups = holdout.geography(specs, areas)
        self.assertEqual([len(g["reserved"]) for g in groups], [1, 0, 4])
        self.assertEqual(groups[1]["development_gap_m_lower"], 0)
        with self.assertRaisesRegex(ValueError, "overlaps development"):
            holdout.geography(specs, areas + [(101.10, 31.05, 101.12, 31.06)])

    def test_bounds_fail_closed(self):
        valid = (102, 31, 103, 32)
        for invalid in [
            (102, 32, 103, 31),
            (102, float("nan"), 103, 32),
            (170, 20, -160, 40),
        ]:
            with self.assertRaises(ValueError):
                holdout.gap_m(valid, invalid)
        self.assertEqual(holdout.gap_m(valid, (103, 32, 104, 33)), 0)
        self.assertGreater(holdout.gap_m(valid, (103.1, 31, 105, 32)), 5000)

    def test_matching_requires_unique_names(self):
        a = {"filename": "14_0001.JPG"}
        holdout.joined([a], ["14/UAV-image/14_0001.jpg"])
        with self.assertRaises(ValueError):
            holdout.joined([a, a], ["14_0001.JPG", "14_0001.jpg"])
        with self.assertRaises(ValueError):
            holdout.joined([a], ["14_0002.JPG"])

    def test_missing_central_tile_is_detected(self):
        spec = dict(
            patch_width=400,
            patch_height=400,
            map_height=1200,
            map_width=1200,
            lon1=110,
            lon2=110.04,
            lat2=31,
            lat1=31.04,
        )
        rows = [dict(lat=31.02, lon=110.02)]
        cells = {(x, y) for x in (0, 400, 800) for y in (0, 400, 800)}
        self.assertEqual(
            holdout.central_coverage(spec, cells, rows)["frames_with_700m_margin"], 1
        )
        cells.remove((400, 400))
        with self.assertRaisesRegex(ValueError, "central map gap"):
            holdout.central_coverage(spec, cells, rows)

    def test_complete_chip_archive_can_leave_native_raster_gaps(self):
        spec = dict(
            patch_width=4,
            patch_height=4,
            patch_step=4,
            map_height=10,
            map_width=10,
            lon1=100,
            lon2=110,
            lat1=40,
            lat2=30,
        )
        cells = {(0, 0), (0, 4), (4, 0), (4, 4)}
        rows = [dict(lat=34, lon=109), dict(lat=31, lon=101)]
        before = holdout.chip_coverage(spec, cells, rows)
        self.assertEqual(before["uncovered_pixels"], 36)
        self.assertEqual(before["uncovered_centres"], 2)
        cells.add((4, 6))
        after = holdout.chip_coverage(spec, cells, rows)
        self.assertEqual(after["uncovered_pixels"], 28)
        self.assertEqual(after["uncovered_centres"], 1)
        self.assertEqual(after["edge_chip_only_centres"], 1)
        cells.remove((4, 4))
        with self.assertRaisesRegex(ValueError, "incomplete reference grid"):
            holdout.chip_coverage(spec, cells, rows)

    def test_centred_square_must_fit_native_raster_to_count_as_lost(self):
        spec = dict(
            patch_width=1000,
            patch_height=1000,
            patch_step=1000,
            map_height=2000,
            map_width=2500,
            lon1=100,
            lon2=102.5,
            lat1=40,
            lat2=38,
        )
        cells = {(0, 0), (0, 1000), (1000, 0), (1000, 1000)}
        rows = [dict(lat=39, lon=x) for x in (101.0, 101.9, 102.4)]
        outcome = holdout.chip_coverage(spec, cells, rows)
        self.assertEqual(
            outcome["centred_squares_lost_to_chipping"], {"1024": 1, "3072": 0}
        )

    def test_staging_selects_all_queries_and_does_not_consult_labels(self):
        for filename in ("14/UAV-image/14_0001.jpg", "14/UAV-image/14_0514.jpg"):
            self.assertTrue(holdout_fetch.selected("14", ZipInfo(filename)))
        outside = "14/satellite-tile/satellite14_0_0.jpg"
        centre = "14/satellite-tile/satellite14_17400_18900.jpg"
        with ZipFile(BytesIO(), "w") as archive:
            archive.writestr(outside, b"unneeded")
            archive.writestr(centre, b"expected")
            archive.writestr("14/UAV-image/14_0001.jpg", b"query")
            end = archive.start_dir
            spans = holdout_fetch.ranges("14", archive)
            self.assertEqual(
                [(a, b) for a, b, _ in spans],
                [(archive.getinfo(centre).header_offset, end)],
            )

    def test_range_digest_binds_position_content_and_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "segment"
            path.write_bytes(b"123")
            spans = [(0, 3, path)]
            key = {"ranges_sha256": holdout_fetch.ranges_digest(spans)}
            with patch.dict(holdout_fetch.FILES, {"14.zip": key}):
                holdout_fetch.verify_ranges("14", spans)
                with self.assertRaises(ValueError):
                    holdout_fetch.verify_ranges("14", [(1, 4, path)])
                for altered in (b"321", b"12"):
                    path.write_bytes(altered)
                    with self.assertRaises(ValueError):
                        holdout_fetch.verify_ranges("14", spans)

    def test_partial_download_and_whole_archive_reassemble_byte_exactly(self):
        raw = BytesIO()
        with ZipFile(raw, "w") as archive:
            archive.writestr("14/", b"")
            archive.writestr("14/UAV-image/14_0001.jpg", b"q" * 1300)
            archive.writestr("14/satellite-tile/satellite14_0_0.jpg", b"m" * 2100)
            archive.writestr(
                "14/satellite-tile/satellite14_17400_18900.jpg", b"z" * 1400
            )
            archive.writestr("14/14-UAV-coordinates.csv", b"metadata")
        content = raw.getvalue()
        lock = {
            "size": len(content),
            "md5": hashlib.md5(content).hexdigest(),
            "tail_sha256": hashlib.sha256(content[-1024:]).hexdigest(),
        }

        def fetch(key, start, stop, path):
            self.assertEqual(key, "14.zip")
            path.write_bytes(content[start:stop])

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(holdout_fetch, "DATA", Path(tmp)),
            patch.object(holdout_fetch, "TAIL", 1024),
            patch.object(holdout_fetch, "CHUNK", 600),
            patch.object(holdout_fetch, "GEOMETRY", {"14": (38724, 35045, 300)}),
            patch.dict(holdout_fetch.FILES, {"14.zip": lock}),
            patch.object(holdout_fetch, "fetch", fetch),
            patch("builtins.print"),
        ):
            with ZipFile(BytesIO(content)) as archive:
                pieces = holdout_fetch.ranges("14", archive)
                for a, b, path in pieces:
                    fetch("14.zip", a, b, path)
                lock["ranges_sha256"] = holdout_fetch.ranges_digest(pieces)
            holdout_fetch.download_staged()
            with holdout_fetch.staged("14", pieces) as archive:
                self.assertEqual(archive.read("14/UAV-image/14_0001.jpg"), b"q" * 1300)
            holdout_fetch.complete("14")
            self.assertEqual((Path(tmp) / "14.zip").read_bytes(), content)
