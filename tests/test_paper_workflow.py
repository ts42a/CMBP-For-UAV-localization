import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'scripts/predictor'),str(ROOT/'paper')]
from relabel_features import join_rows
import pandas as pd
from analyze import sign_flip, per_region_calibration
spec=importlib.util.spec_from_file_location('rq12_launcher',ROOT/'run_study.py')
launcher=importlib.util.module_from_spec(spec);spec.loader.exec_module(launcher)


class PaperWorkflowTests(unittest.TestCase):
    def test_regional_calibration_keeps_headline_and_group_holdout(self):
        rows = []
        for region, label, probability in [('01', 0, .2), ('02', 1, .6)]:
            rows.append(dict(region=region, filename=region+'.JPG', radius_m=100, offset_k=0,
                             model='M2_dino', group_7='G1', fold='G1', label=label,
                             in_headline=True, p_raw=probability, p_cal_v1=.5, p_cal_fe=.5))
        rows.append(dict(rows[0], filename='pilot.JPG', in_headline=False, p_raw=1.))
        result = per_region_calibration(pd.DataFrame(rows))
        raw = [r for r in result if r['variant']=='raw']
        self.assertEqual([r['n'] for r in raw], [1, 1])
        self.assertEqual([r['fold'] for r in raw], ['G1', 'G1'])
        self.assertAlmostEqual(raw[0]['brier'], .04)
        self.assertAlmostEqual(raw[1]['brier'], .16)
        self.assertEqual([r['prevalence'] for r in raw], [0., 1.])
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            per_region_calibration(pd.DataFrame(rows+[rows[0]]))
        with self.assertRaisesRegex(ValueError, 'held-out group'):
            per_region_calibration(pd.DataFrame([dict(rows[0], fold='G2')]))

    def test_scope_order(self):
        base=launcher.stage_order()
        self.assertNotIn('labels_synthetic',base);self.assertNotIn('replay',base)
        h1=launcher.stage_order(True)
        self.assertLess(h1.index('predictors'),h1.index('labels_synthetic'))
        self.assertLess(h1.index('noise_bound'),h1.index('labels_synthetic'))
        self.assertNotIn('labels_synthetic',launcher.stage_order(False,True))
        self.assertIn('replay',launcher.stage_order(False,True))

    def test_sign_flip_exact_distribution(self):
        self.assertEqual(sign_flip([1,1,1])['two_sided_p'],.25)
        self.assertEqual(sign_flip([0,0,0])['two_sided_p'],1)
        self.assertEqual(sign_flip([1,-1])['two_sided_p'],1)
        self.assertEqual(sign_flip([1,2,-3]),sign_flip([-1,-2,3]))
        with self.assertRaises(ValueError):sign_flip([])

    def test_feature_reuse_changes_only_label_and_variant(self):
        f=dict(region='01',filename='a.JPG',radius_m='100',offset_k='0',variant='prior',
               center_lat='1.0000000001',center_lon='2.0000000001',n_window_tiles='4',label='0',texture='3.14')
        r=dict(f,variant='syn_prior',outcome_primary='accepted_correct')
        centres=Mock();centres.get.return_value=(float(f['center_lat']),float(f['center_lon']))
        got=join_rows([f],[r],centres)[0]
        self.assertEqual(got,dict(f,variant='syn_prior',label=1))
        for wrong in (dict(r,radius_m='300'),dict(r,n_window_tiles='5'),dict(r,variant='prior')):
            with self.assertRaises(ValueError):join_rows([f],[wrong],centres)
        with self.assertRaises(ValueError):join_rows([f],[r,r],centres)
        centres.get.return_value=(1.,2.)
        with self.assertRaisesRegex(ValueError,'prior differs'):join_rows([f],[r],centres)


if __name__=='__main__':unittest.main()
