"""Regression checks for interrupted and unsafe dataset setup."""
import importlib.util
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
import zipfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts/audit'))
from extract_full_release import extract_release


class InventoryTests(unittest.TestCase):
    def test_bad_pose_does_not_erase_coordinates_or_add_a_valid_observation(self):
        from full_dataset_audit import inventory_region
        with tempfile.TemporaryDirectory() as d:
            region = Path(d)
            (region / "drone").mkdir()
            (region / "drone" / "frame.jpg").touch()
            (region / "01.csv").write_text(
                "filename,lat,lon,height,Phi1\nframe.jpg,1,2,100,bad\nmissing.jpg,2,3,40,0\n"
            )
            issues = []
            record = inventory_region("01", region, {}, issues)
            self.assertEqual([r["metadata_valid_coords"] for r in record["manifest_rows"]], [True, False])
            self.assertEqual(record["region_stats"]["height_median"], 40)
            self.assertEqual(record["flight_stats"]["n_usable_metadata_coords"], 0)
            self.assertEqual([r["reason_code"] for r in issues], [
                "missing_image_for_csv_row", "unparseable_metadata_row", "missing_satellite_tif"
            ])


class ExtractionTests(unittest.TestCase):
    def test_normalizes_wrapper_and_repairs_same_size_corruption(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            archive, dest = folder / 'data.zip', folder / 'data'
            with zipfile.ZipFile(archive, 'w') as z:
                z.writestr('UAV_VisLoc_dataset/01/drone/a.jpg', b'good')
                z.writestr('UAV_VisLoc_dataset/11/11.csv', b'csv')
            self.assertEqual(extract_release(archive, dest), 2)
            frame = dest / '01/drone/a.jpg'
            self.assertEqual(frame.read_bytes(), b'good')
            self.assertEqual(extract_release(archive, dest), 0)
            frame.write_bytes(b'bad!')
            self.assertEqual(extract_release(archive, dest), 1)
            self.assertEqual(frame.read_bytes(), b'good')

    def test_rejects_unsafe_paths_before_extracting_any_file(self):
        for name in ('../escape', '/absolute', 'C:/escape', 'a\\escape',
                     'data/../../escape'):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as folder:
                folder = Path(folder)
                with zipfile.ZipFile(folder / 'bad.zip', 'w') as z:
                    z.writestr('01/good', b'good')
                    z.writestr(name, b'bad')
                with self.assertRaises(ValueError):
                    extract_release(folder / 'bad.zip', folder / 'out')
                self.assertFalse((folder / 'out').exists())

    def test_rejects_archive_links_and_existing_links(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            link = zipfile.ZipInfo('01/link')
            link.create_system = 3
            link.external_attr = (stat.S_IFLNK | 0o777) << 16
            with zipfile.ZipFile(folder / 'bad.zip', 'w') as z:
                z.writestr(link, '../escape')
            with self.assertRaises(ValueError):
                extract_release(folder / 'bad.zip', folder / 'out')
            with zipfile.ZipFile(folder / 'bad.zip', 'w') as z:
                z.writestr('01/drone/a.jpg', b'data')
            (folder / 'out/01').mkdir(parents=True)
            (folder / 'elsewhere').mkdir()
            (folder / 'out/01/drone').symlink_to(folder / 'elsewhere', target_is_directory=True)
            with self.assertRaises(ValueError):
                extract_release(folder / 'bad.zip', folder / 'out')
            self.assertEqual(list((folder / 'elsewhere').iterdir()), [])

    def test_failed_commit_preserves_existing_file(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            with zipfile.ZipFile(folder / 'data.zip', 'w') as z:
                z.writestr('01/a', b'new')
            (folder / 'out/01').mkdir(parents=True)
            target = folder / 'out/01/a'
            target.write_bytes(b'old')
            with patch('extract_full_release.os.replace', side_effect=OSError('interrupted')):
                with self.assertRaises(OSError):
                    extract_release(folder / 'data.zip', folder / 'out')
            self.assertEqual(target.read_bytes(), b'old')
            self.assertEqual(list(target.parent.glob('*.tmp')), [])


class CommandTests(unittest.TestCase):
    def test_status_and_stop_work_without_dataset(self):
        spec = importlib.util.spec_from_file_location('data_setup_launcher', ROOT / 'run_study.py')
        launcher = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(launcher)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            out = root / 'results/local/custom'
            out.mkdir(parents=True)
            (out / 'status.json').write_text('{"state":"running"}')
            with patch.object(launcher, 'ROOT', root), patch.object(sys, 'argv',
                    ['run_study.py', '--stop', '--run-dir', 'results/local/custom']):
                self.assertEqual(launcher.main(), 0)
            self.assertTrue((out / 'STOP').is_file())

    def test_verify_rejects_empty_selection(self):
        result = subprocess.run([sys.executable, str(ROOT / 'scripts/protocol/verify.py'),
                                 '--only', 'env', '--skip', 'env'], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('no checks selected', result.stderr)


class DownloadTests(unittest.TestCase):
    def run_download(self, raw, result=None, error=None):
        import download_full_release as download
        paths = dict(RAW=raw, DEST=raw / 'data.zip', RECORD=raw / 'record.txt', LOG=raw / 'download.log')
        with patch.multiple(download, **paths), patch.object(download.gdown, 'download',
                return_value=result, side_effect=error) as fetch:
            code = download.main()
        return code, fetch

    def test_existing_valid_archive_is_verified_without_redownload(self):
        with tempfile.TemporaryDirectory() as folder:
            raw = Path(folder)
            with zipfile.ZipFile(raw / 'data.zip', 'w') as z:
                z.writestr('01/a', b'data')
            code, fetch = self.run_download(raw)
            self.assertEqual(code, 0)
            fetch.assert_not_called()
            self.assertIn('status: downloaded', (raw / 'record.txt').read_text())

    def test_existing_invalid_archive_never_reports_success(self):
        with tempfile.TemporaryDirectory() as folder:
            raw = Path(folder)
            (raw / 'data.zip').write_text('HTML error page')
            code, _ = self.run_download(raw)
            self.assertEqual(code, 1)
            self.assertIn('status: invalid_archive', (raw / 'record.txt').read_text())

    def test_drive_quota_preserves_partial(self):
        from gdown.exceptions import FileURLRetrievalError
        with tempfile.TemporaryDirectory() as folder:
            raw = Path(folder)
            part = raw / 'UAV_VisLoc_dataset.ziptest.part'
            part.write_bytes(b'partial')
            code, _ = self.run_download(raw, error=FileURLRetrievalError('quota exceeded'))
            self.assertEqual(code, 2)
            self.assertEqual(part.read_bytes(), b'partial')
            self.assertIn('status: blocked_drive_access', (raw / 'record.txt').read_text())

    def test_failed_setup_records_failure_and_stops(self):
        import prepare_dataset
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            with patch.object(prepare_dataset, 'existing_extracted_dataset', return_value=False), \
                    patch.object(prepare_dataset.subprocess, 'call', side_effect=[0, 1]) as call:
                with self.assertRaises(RuntimeError):
                    prepare_dataset.run_steps(work)
            import json
            status = json.loads((work / 'status.json').read_text())
            self.assertEqual(call.call_count, 2)
            self.assertEqual(status['state'], 'failed')
            self.assertEqual(status['steps']['download']['state'], 'complete')
            self.assertEqual(status['steps']['extract']['state'], 'failed')


class ManualSetupTests(unittest.TestCase):
    def test_manual_inventory_requires_all_images_and_map_tiles(self):
        from prepare_dataset import existing_extracted_dataset
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'README_dataset.txt').write_text('release')
            (root / 'satellite_coordinates_range.csv').write_text('mapname\n')
            for n in range(1, 12):
                region = root / f'{n:02d}'
                (region / 'drone').mkdir(parents=True)
                (region / f'{n:02d}.csv').write_text('filename\na.JPG\n')
                (region / 'drone/a.JPG').write_bytes(b'jpg')
                maps = [f'satellite09_{i}.tif' for i in range(4)] if n == 9 else [f'satellite{n:02d}.tif']
                for name in maps:
                    (region / name).write_bytes(b'tif')
            self.assertTrue(existing_extracted_dataset(root))
            (root / '11/drone/a.JPG').write_bytes(b'')
            self.assertFalse(existing_extracted_dataset(root))

    def test_manual_setup_never_downloads_or_extracts_again(self):
        import json
        import prepare_dataset
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(prepare_dataset, 'existing_extracted_dataset', return_value=True), \
                    patch.object(prepare_dataset.subprocess, 'call', return_value=0) as call:
                self.assertEqual(prepare_dataset.run_steps(Path(folder)), 0)
            self.assertEqual(call.call_count, 3)
            self.assertFalse(any('download_full_release.py' in ' '.join(c.args[0]) for c in call.call_args_list))
            status = json.loads((Path(folder) / 'status.json').read_text())
            self.assertEqual(status['state'], 'complete')
            self.assertEqual(status['steps']['download']['state'], 'skipped')

    def test_frozen_config_uses_committed_identity_and_rejects_tampering(self):
        import json
        sys.path.insert(0, str(ROOT / 'scripts/protocol'))
        import verify
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            configs = root / 'configs'
            configs.mkdir()
            pilot = root / 'results/stage5/pilot'
            pilot.mkdir(parents=True)
            v3 = root / 'results/stage8/pilot_v3'
            v3.mkdir(parents=True)
            (configs / 'matcher.yaml').write_text('frozen matcher')
            (configs / 'v3.yaml').write_text('frozen predictor')
            (configs / 'features.yaml').write_text('frozen features')
            (configs / 'preregistration_v1.yaml').write_text('inputs:\n  frozen_matcher: configs/matcher.yaml\n')
            (pilot / 'run_manifest.json').write_text(json.dumps({'config_path':'configs/matcher.yaml',
                'config_sha256':verify.sha256(configs / 'matcher.yaml')}))
            (v3 / 'run_manifest.json').write_text(json.dumps({'protocol_path':'configs/v3.yaml',
                'protocol_sha256':verify.sha256(configs / 'v3.yaml')}))
            (configs / 'predictor_protocol_v4.yaml').write_text('inputs:\n  features_protocol: configs/features.yaml\n'
                f'  features_protocol_sha256: {verify.sha256(configs / "features.yaml")}\n')
            with patch.object(verify, 'ROOT', root), patch.object(verify, 'V3_DIR', v3), \
                    patch.object(verify, 'PILOT_OUT', pilot / 'outcomes.csv'):
                self.assertIn('unchanged', verify.check_frozen_config(root))
                with self.assertRaises(FileNotFoundError):
                    verify.check_frozen(root)
                (configs / 'matcher.yaml').write_text('changed matcher')
                with self.assertRaises(verify.Fail):
                    verify.check_frozen_config(root)


class TimestampTests(unittest.TestCase):
    def test_seconds_are_independent_of_pandas_datetime_resolution(self):
        import numpy as np
        import pandas as pd
        from frame_quality import timestamps_seconds
        for unit in ('us', 'ns'):
            dates = pd.Series(pd.to_datetime(['2024-01-01T00:00:00', '2024-01-01T00:00:10',
                                             'invalid'], errors='coerce').as_unit(unit))
            seconds = timestamps_seconds(dates)
            self.assertEqual(seconds[1] - seconds[0], 10)
            self.assertTrue(np.isnan(seconds[2]))


class FrameExclusionTests(unittest.TestCase):
    def test_public_reference_preserves_keys_and_private_source_takes_precedence(self):
        sys.path.insert(0, str(ROOT / 'scripts/localization'))
        from frame_exclusions import load_frame_exclusions, PILOT_OUTCOMES, PILOT_PREDICTIONS
        from integrity import sha256
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'configs').mkdir()
            protocol = root / 'configs/predictor_protocol_v3.yaml'
            protocol.write_text('frozen predictor')
            public = root / PILOT_PREDICTIONS
            public.parent.mkdir(parents=True)
            public.write_text('region,filename,protocol_sha256,label\n'
                f'01,a.JPG,{sha256(protocol)},0\n01,a.JPG,{sha256(protocol)},1\n')
            keys, source = load_frame_exclusions(PILOT_OUTCOMES, root)
            self.assertEqual(keys, {('01', 'a.JPG')})
            self.assertEqual(source['source'], PILOT_PREDICTIONS.as_posix())
            protocol.write_text('changed protocol')
            with self.assertRaises(ValueError):
                load_frame_exclusions(PILOT_OUTCOMES, root)
            private = root / PILOT_OUTCOMES
            private.parent.mkdir(parents=True)
            private.write_text('region,filename\n02,b.JPG\n')
            self.assertEqual(load_frame_exclusions(PILOT_OUTCOMES, root)[0], {('02', 'b.JPG')})
            with self.assertRaises(FileNotFoundError):
                load_frame_exclusions('custom_missing_exclusions.csv', root)

    def test_public_pilot_totals_cover_the_eligible_regions(self):
        import csv
        with (ROOT / "reports/p3/cohorts.csv").open(encoding="utf-8", newline="") as f:
            rows = [r for r in csv.DictReader(f) if r["cohort"] == "pilot"]
        regions = {"01", "02", "03", "04", "05", "06", "08", "09", "10", "11"}
        self.assertEqual(len(rows), 11)
        self.assertEqual({r["region"] for r in rows}, regions | {"all"})
        for row in rows:
            frames = 100 if row["region"] == "all" else 10
            self.assertEqual((int(row["frames"]), int(row["attempts"])), (frames, 9 * frames))


class TerrainTests(unittest.TestCase):
    def test_failed_terrain_download_does_not_poison_cache(self):
        import gzip
        import io
        import numpy as np
        import agl_height
        with tempfile.TemporaryDirectory() as folder:
            cache = Path(folder)
            path = cache / 'N01E001.hgt.gz'
            path.write_bytes(b'interrupted old download')
            with patch.object(agl_height, 'DEM_DIR', cache):
                with patch.object(agl_height.urllib.request, 'urlopen', return_value=io.BytesIO(b'bad response')):
                    with self.assertRaises(OSError):
                        agl_height.load_tile('N01E001', 'https://example.test/tile')
                self.assertEqual(path.read_bytes(), b'interrupted old download')
                raw = gzip.compress(np.array([[1, 2], [3, 4]], dtype='>i2').tobytes())
                with patch.object(agl_height.urllib.request, 'urlopen', return_value=io.BytesIO(raw)):
                    tile = agl_height.load_tile('N01E001', 'https://example.test/tile')
                np.testing.assert_array_equal(tile, [[1, 2], [3, 4]])
                with patch.object(agl_height.urllib.request, 'urlopen') as fetch:
                    agl_height.load_tile('N01E001', 'https://example.test/tile')
                fetch.assert_not_called()
            self.assertEqual(list(cache.glob('*.tmp')), [])


class MatcherTests(unittest.TestCase):
    def test_stage3a_matcher_dispatch_uses_refined_position_once(self):
        import numpy as np
        sys.path.insert(0, str(ROOT / 'scripts/localization'))
        import run_stage3a
        from tile_index import Tile
        cfg = {'matcher_params': {'coarse_ncc': {'coarse_patch_px': 16}},
               'query_preprocessing': {'max_long_edge_px': 64}}
        image = np.zeros((64, 64, 3), np.uint8)
        tiles = [Tile(0, 0, 0, 64, 64, 32, 32, 12, 3)]
        with patch.object(run_stage3a.cv2, 'imread', return_value=image):
            result = run_stage3a.run_one('coarse_ncc', Path('a.jpg'), image, tiles, (3, 12, .001, .001), cfg)
            self.assertEqual((result['pred_lat'], result['pred_lon']), (12, 3))
            refined = (12.01, 3.01, 0, 20, 5, None)
            with patch.object(run_stage3a, '_akaze_predict_lonlat', return_value=refined) as match:
                result = run_stage3a.run_one('akaze_coarse_to_fine', Path('a.jpg'), image, tiles, (3, 12, .001, .001), cfg)
            match.assert_called_once()
            self.assertEqual((result['pred_lat'], result['pred_lon']), (12.01, 3.01))


if __name__ == '__main__':
    unittest.main()
