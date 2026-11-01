"""Adversarial checks for Mac acceptance and complete-study execution."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts/protocol'), str(ROOT / 'scripts/localization')]
from integrity import atomic_json, digest
from geo_utils import geodesic_m
from mac_cpu_gate import assess, check
from full_study_report import full_scope, validate_cell_grid, REGIONS
from run_replay import full_cells, completion_valid, write_completion


def benchmark_fixture():
    rows = []
    truth = {}
    for region in sorted(REGIONS):
        for number in range(2):
            filename = f'{region}_{number}.JPG'
            truth[(region, filename)] = (1., 2.)
            for radius in (100, 300, 1000):
                for offset in range(3):
                    rows.append(dict(region=region, filename=filename, variant='prior', radius_m=str(radius), offset_k=str(offset),
                        config_sha256='a'*64, prereg_sha256='b'*64, center_lat='1', center_lon='2',
                        offset_east_m='0', offset_north_m='0', runtime_s='1', frame_setup_s='1', frame_cpu_s='1',
                        fine_inliers='0', n_window_tiles='0', outcome_primary='rejected', accepted='0', accept_rule='patch_20',
                        pred_lat='', pred_lon='', geodesic_error_m='', used_homography='0', geo_verify_status='empty_window'))
    rows[0].update(accepted='1', outcome_primary='accepted_correct', pred_lat='1', pred_lon='2',
                   geodesic_error_m='0', fine_inliers='20', used_homography='1', geo_verify_status='patch_similarity')
    from integrity import key
    expected = {key(r) for r in rows}
    labels = {key(r): int(r['outcome_primary']=='accepted_correct') for r in rows}
    env = dict(system='Darwin', machine='arm64', model_device='cpu', model_dtype='torch.float32',
               cuda_available=False, device_arg='cpu', tf32_matmul=False, tf32_cudnn=False)
    identity = dict(config_sha256='a'*64, prereg_sha256='b'*64, accept_rule='patch_20', variant='prior')
    rules = dict(repeat_position_tolerance_m=5., repeat_position_fraction_min=.95)
    return rows, expected, labels, truth, env, identity, rules


class MacAcceptanceTests(unittest.TestCase):
    def assess(self, first=None, repeat=None, mutate_env=None):
        rows, expected, labels, truth, env, identity, rules = benchmark_fixture()
        a = rows if first is None else first
        b = copy.deepcopy(rows) if repeat is None else repeat
        if mutate_env:env.update(mutate_env)
        return assess(a, b, expected, labels, truth, [env, env], identity, rules)

    def test_valid_public_labels_and_repeatability_do_not_claim_historical_positions(self):
        result = self.assess()
        self.assertTrue(result['pass'])
        self.assertIn('not established', result['historical_position_agreement'])

    def test_grid_missing_duplicates_and_wrong_keys_fail(self):
        rows = benchmark_fixture()[0]
        for wrong in (rows[:-1], rows+[rows[0]], [dict(r, offset_k='9') for r in rows]):
            with self.subTest(size=len(wrong)), self.assertRaises(ValueError):
                self.assess(first=wrong)

    def test_primary_disagreement_fails(self):
        rows = benchmark_fixture()[0]
        rows[0].update(accepted='0', outcome_primary='rejected', pred_lat='', pred_lon='',
                       geodesic_error_m='', used_homography='0', geo_verify_status='empty_window', fine_inliers='0')
        with self.assertRaisesRegex(ValueError, 'Primary label'):
            self.assess(first=rows)

    def test_mps_cuda_and_wrong_dtype_fail(self):
        for changed in ({'model_device':'mps'}, {'cuda_available':True}, {'model_dtype':'torch.float16'}, {'machine':'x86_64'}):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                self.assess(mutate_env=changed)

    def test_error_is_recomputed_and_repeat_positions_are_checked(self):
        rows = benchmark_fixture()[0]
        rows[0]['pred_lat']='1.0001'
        with self.assertRaisesRegex(ValueError, 'geodesic'):
            self.assess(repeat=rows)
        rows[0]['geodesic_error_m']=str(round(geodesic_m(2, 1, 2, 1.0001), 3))
        with self.assertRaisesRegex(ValueError, 'position agreement'):
            self.assess(repeat=rows)

    def test_stale_benchmark_identity_never_passes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root/'configs').mkdir()
            (root/'configs/mac_cpu_execution_v1.json').write_text('{}')
            bench = root/'bench';bench.mkdir()
            (bench/'run_manifest.json').write_text(json.dumps({'experiment':{},'experiment_sha256':'wrong'}))
            with patch('mac_cpu_gate.execution_identity', return_value={'system':'Darwin','machine':'arm64'}):
                result=check(bench,6,root)
            self.assertFalse(result['pass'])
            self.assertIn('changed',result['blocker'])


class StudyExecutionTests(unittest.TestCase):
    @unittest.skipIf(os.name == 'nt', 'POSIX process-group stop')
    def test_stop_reaches_replay_grandchildren(self):
        spec=importlib.util.spec_from_file_location('mac_stop_launcher', ROOT/'run_study.py')
        launcher=importlib.util.module_from_spec(spec);spec.loader.exec_module(launcher)
        with tempfile.TemporaryDirectory() as folder:
            marker=Path(folder)/'stopped'
            child_code=("import signal,time,pathlib; "
                        f"signal.signal(signal.SIGTERM, lambda *_: (pathlib.Path({str(marker)!r}).touch(), exit(0))); "
                        "print('ready',flush=True); time.sleep(60)")
            parent_code=("import subprocess,sys,time; "
                         f"child=subprocess.Popen([sys.executable,'-c',{child_code!r}],stdout=subprocess.PIPE,text=True); "
                         "print(child.stdout.readline().strip(),flush=True); time.sleep(60)")
            process=subprocess.Popen([sys.executable,'-c',parent_code],start_new_session=True,
                                     stdout=subprocess.PIPE,text=True)
            try:
                self.assertEqual(process.stdout.readline().strip(),'ready')
                launcher.stop_stage(process)
                deadline=time.monotonic()+2
                while not marker.exists() and time.monotonic()<deadline:time.sleep(.02)
                self.assertTrue(marker.exists(), 'Replay grandchild survived stop')
            finally:
                # A successfully stopped group can already have been reaped by macOS.
                if process.poll() is None or not marker.exists():
                    try:os.killpg(process.pid,signal.SIGKILL)
                    except ProcessLookupError:pass
                process.wait()
                process.stdout.close()

    def test_backend_selection_does_not_relax_cloud_backend(self):
        spec=importlib.util.spec_from_file_location('mac_test_launcher', ROOT/'run_study.py')
        launcher=importlib.util.module_from_spec(spec);spec.loader.exec_module(launcher)
        self.assertEqual(launcher.resolve_backend('full',system='Darwin',machine='arm64'),'mac-cpu')
        with self.assertRaises(ValueError):launcher.resolve_backend('full',system='Linux',machine='x86_64')
        with self.assertRaises(ValueError):launcher.resolve_backend('full','rtx4080',system='Darwin',machine='arm64')
        with self.assertRaises(ValueError):launcher.resolve_backend('full','mac-cpu',system='Linux',machine='x86_64')

    def test_all_80_cells_required(self):
        cells=[dict(level=l,budget=b,seed=s) for l,b,s in full_cells()]
        validate_cell_grid(cells)
        for bad in (cells[:-1],cells[:-1]+[cells[0]]):
            with self.assertRaises(ValueError):validate_cell_grid(bad)

    def test_changed_cell_or_output_cannot_be_skipped_on_resume(self):
        with tempfile.TemporaryDirectory() as folder:
            folder=Path(folder)
            atomic_json(folder/'summary.json',{'done':True})
            identity={'code':'fixed','seed':1}
            write_completion(folder,identity)
            self.assertTrue(completion_valid(folder,identity))
            self.assertFalse(completion_valid(folder,dict(identity,seed=2)))
            atomic_json(folder/'summary.json',{'done':False})
            self.assertFalse(completion_valid(folder,identity))

    def test_full_flag_requires_exact_selection_and_validation_receipt(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);run=root/'run';run.mkdir()
            manifests=root/'datasets/manifests';manifests.mkdir(parents=True)
            regions=sorted(REGIONS)
            frames=[{'region':regions[i%10],'filename':f'{i}.JPG','num':i} for i in range(6744)]
            (manifests/'manifest.csv').write_text('region_folder,filename\n'+''.join(f"{f['region']},{f['filename']}\n" for f in frames))
            selection={'selected_frames':6744,'eligible_frames':6744,'frames':frames}
            atomic_json(run/'frames.json',selection)
            identity={'mode':'full','backend':'mac-cpu','skip_replay':False,'selection_sha256':digest(selection),
                      'source_sha256':'code','launcher_sha256':'launcher','config_sha256':{'a':'b'}}
            atomic_json(run/'run_plan.json',{'identity':identity})
            with self.assertRaises(FileNotFoundError):full_scope(run,root)
            receipt={'pass':True,'execution_identity':{'source_sha256':'code','launcher_sha256':'launcher','configs':{'a':'b'}},
                     'validation_scope':'test fixture','historical_position_agreement':'not established'}
            atomic_json(run/'backend_validation.json',receipt)
            identity['backend_validation_sha256']=digest(receipt)
            atomic_json(run/'run_plan.json',{'identity':identity})
            self.assertTrue(full_scope(run,root)['full_data'])
            receipt['pass']=False;atomic_json(run/'backend_validation.json',receipt)
            with self.assertRaises(ValueError):full_scope(run,root)


if __name__=='__main__':unittest.main()
