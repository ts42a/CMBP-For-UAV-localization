import hashlib
import unittest
from pathlib import Path

from research.check_distribution import check_blob, check_content, load_withheld, withheld


class DistributionTests(unittest.TestCase):
    def test_detailed_files_are_private_even_after_column_removal(self):
        for name in ["m4/ladder/candidates.csv", "m4/analysis_v1/derived/A0.csv",
                     "m3/derived_A0.csv", "repro/run_manifest.json", "m4/diagnostics_S2.csv"]:
            self.assertTrue(withheld(Path("results/crop_policy_v1") / name))
        self.assertTrue(withheld(Path("results/recal_v1/splits.csv")))
        self.assertFalse(withheld(Path("reports/p3/tables.json")))

    def test_old_papers_and_tracks_cannot_return(self):
        for name in ("draft.docx", "paper/submission/manuscript_text.txt", "tmp/pages/page-1.png",
                     "output/pdf/old.pdf", "reports/fig2_groups_tracks.svg",
                     "results/stage8/pilot_v3/predictions.csv", "research/private/measurements.csv"):
            with self.subTest(name=name):
                self.assertTrue(withheld(Path(name)))
        self.assertFalse(withheld(Path("results/stage5/pilot/run_manifest.json")))

    def test_blocks_csv_coordinates_and_indirect_tiles(self):
        for field in ("filename", "frame_id", "photo_id", "lat", "prior_lon", "center_lat", "pred_lon", "tile_row0", "winner_tile_id"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                check_content(Path("test.csv"), f"region,{field},score\n".encode())

    def test_blocks_nested_records_and_raw_manifests(self):
        with self.assertRaises(ValueError):
            check_content(Path("test.json"), b'{"a":[{"b":{"longitude":0}}]}')
        with self.assertRaises(ValueError):
            check_content(Path("test.json"), b'{"includes_predicted_raster_id":22}')
        with self.assertRaises(ValueError):
            check_content(Path("test.json"), b'{"coordinate_serialization":{"lat":0}}')
        with self.assertRaises(ValueError):
            check_content(Path("crop_policy_v1/m4/ladder/run_manifest.json"),
                          b'{"experiment":{"frames":[]}}')

    def test_detects_renamed_and_binary_files_and_changed_exclusions(self):
        raw = b"protected sample"
        protected = {hashlib.sha256(raw).hexdigest()}
        for name in (None, Path("reports/renamed.md")):
            with self.assertRaisesRegex(ValueError, "Withheld"):
                check_blob(name, raw, protected)
        with self.assertRaisesRegex(ValueError, "Binary"):
            check_blob(Path("reports/example.txt"), b"\0", protected)
        with self.assertRaisesRegex(ValueError, "exclusion"):
            load_withheld(b"")

    def test_allows_relative_errors_and_metrics(self):
        check_content(Path("test.csv"), b"region,geodesic_error_m,log_loss,elapsed_s\n")
        check_content(Path("test.json"), b'{"coordinate_serialization":"format","wins":4}')

    def test_case_and_separator_variants(self):
        for name in ("RESULTS/archive/outcomes_extra.csv","Reports/Private/labels.csv","literature/LI2023_RSPNET.txt"):
            self.assertTrue(withheld(Path(name)))
        for header in (b"prior-lat", b"frame id", b"ground truth.longitude", b"query filename"):
            with self.subTest(header=header), self.assertRaises(ValueError):
                check_content(Path("scores.csv"),header+b",metric\n")
        with self.assertRaises(ValueError):
            check_content(Path("event.json"),b'{"meta":{"lat":1},"meta":{}}')


    def test_bare_header_and_word_boundaries(self):
        for content in (b"\nlat,lon", b"    \nlat,lon", b"header\nlat,lon", b"priorLat,predLon", b"droneFilename,frameId"):
            with self.subTest(content=content), self.assertRaises(ValueError):
                check_content(Path("scores.csv"), content)
        with self.assertRaises(ValueError):
            check_content(Path("event.json"), b'{"predictionLongitude":1}')
