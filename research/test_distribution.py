import hashlib
import unittest
from pathlib import Path
from unittest.mock import patch

from research.check_distribution import check_blob, check_content, check_history, load_withheld, withheld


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

    def test_research_is_separate_from_drafts_and_working_files(self):
        for name in (
            "paper/p4/build_figures.py", "paper/paper1/README.md", "research/paper1/text.md",
            "research/feedback/Author-Review.md", "research/unseen/author/notes.txt",
            "research/feedback/manuscript.md", "research/feedback/build_manuscript.py",
            "research/early-draft-v2.md", "research/early draft v2.md", "research/manuscriptV2.md",
            "research/unseen/backup/score.py", "research/unseen/qa/trace.json",
            "research/unseen/raw/inputs.json", "research/feedback/private_run/scores.csv",
            "research/unseen/roster.json", "research/unseen/matches.json",
            "research/unseen/forecast.json", "research/unseen/predictions-old.json",
        ):
            with self.subTest(name=name):
                self.assertTrue(withheld(Path(name)))
        for name in (
            "paper/analyze.py", "paper/frozen_inputs.py", "paper/p3/requirements.txt",
            "research/unseen/scores.csv", "research/feedback/inputs.json",
            "research/feedback/china_decisions.csv", "research/feedback/test_swiss.py",
        ):
            with self.subTest(name=name):
                self.assertFalse(withheld(Path(name)))

    def test_portable_location_and_capture_fields(self):
        for key in (
            "lat0", "lon0", "priorLat1", "GPSLatitude", "LatLng", "geoTag", "coords",
            "bbox", "fileName", "frameID", "frame-num", "capture_time", "photoKey", "image_path",
            "GeoHash", "timestamp", "img_id", "filePath", "photoIndex", "query_file",
            "captureID", "attemptKey", "queryId", "tileX", "tileRow", "prior_x",
        ):
            with self.subTest(key=key):
                with self.assertRaisesRegex(ValueError, "Restricted fields"):
                    check_content(Path("a.csv"), f"region,{key}\n".encode())
                with self.assertRaisesRegex(ValueError, "Restricted fields"):
                    check_content(Path("a.json"), ('[{"nested":{"%s":0}}]' % key).encode())

    def test_historical_modes_and_restricted_paths(self):
        for record in (
            b"120000 blob abc\talias.py\0", b"160000 commit abc\tmodule\0",
            b"100644 blob abc\tresearch/author/notes.md\0",
        ):
            with self.subTest(record=record), patch(
                "research.check_distribution.git", side_effect=[b"false", b"old\n", record]
            ), self.assertRaises(ValueError):
                check_history(set())

    def test_historical_blob_checked_under_each_name(self):
        # A removed CSV may share its blob with a text file retained under another name.
        with patch("research.check_distribution.git", side_effect=[
            b"false", b"new\nold\n", b"100644 blob abc\tnote.txt\0",
            b"100644 blob abc\tremoved.csv\0", b"abc\n",
        ]), patch("research.check_distribution.blobs", return_value=[("abc", b"lat,lon\n")]):
            with self.assertRaisesRegex(ValueError, "removed.csv"):
                check_history(set())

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
