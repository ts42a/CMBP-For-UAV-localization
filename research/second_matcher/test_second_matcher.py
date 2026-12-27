"""Offline smoke and adversarial checks. No study inputs are required."""
import hashlib
import inspect
import json
from pathlib import Path
import unittest

import numpy as np

if __package__:
    from . import match, score
else:
    import match, score


class MatcherTests(unittest.TestCase):
    def test_plan(self):
        self.assertEqual(match.digest(match.SOURCE/'protocol.md'),match.PLAN)
        self.assertEqual(tuple(inspect.signature(match.locate).parameters), ('q','map_gray','tiles'))

    def test_selection_never_reads_labels(self):
        roster = [{'region_folder':g,'filename':str(i)}
                  for g in ['03','06','07',*match.GROUPS] for i in range(30)]
        pilot = {(g,'0') for g in match.GROUPS}
        selected = match.select(roster,pilot)
        self.assertEqual(len(selected),48)
        self.assertEqual(selected,match.select(roster[::-1],pilot))
        self.assertTrue(all(r['region_folder'] in match.GROUPS and r['filename'] != '0'
                            for r in selected))
        with self.assertRaises(ValueError):
            match.select(roster+[roster[-1]],pilot)

    def test_frozen_offsets(self):
        frame = dict(region_folder='01',filename='synthetic',lat='0',lon='0')
        h = hashlib.sha256(b'20260927|01|synthetic|300|2').digest()
        e,n = np.random.default_rng(int.from_bytes(h[:8],'little')).normal(0.,150.,size=2)
        self.assertEqual(match.prior(frame,300,2),(n/110574., e/111320.))

    def test_synthetic_rotation_and_empty_windows(self):
        match.control()

    def test_constant_and_paired_intervals(self):
        data = np.zeros((3,16,9,5))
        data[...,4] = .75
        data[...,0:2] = 1
        part = score.summary(data)['equal_regions']
        self.assertEqual(part['joint_correct']['dino_only'],432)
        targets = (1.,0.,-1.,.1875,-.3125,-.5)
        for name,v in zip(score.FIELDS,targets,strict=True):
            self.assertCountEqual(part['estimates'][name].values(), [v,v,v])

    def test_no_treating_offsets_as_independent(self):
        data = np.zeros((3,16,9,5))
        data[:,:8,:,0:4] = 1
        data[...,4] = .5
        out = score.summary(data)
        g1 = out['01']['estimates']
        self.assertEqual(g1['dino_success_rate'],dict(value=.5,low95=.25,high95=.75))
        self.assertCountEqual(g1['success_delta'].values(),[0.,0.,0.])
        self.assertCountEqual(g1['rootsift_brier_reduction'].values(),[0.,0.,0.])

    def test_incomplete_or_invalid_scores_fail(self):
        data = np.zeros((3,16,9,5))
        with self.assertRaises(ValueError):
            score.summary(data[:,:,:8])
        data[1,0,0,1] = 1
        with self.assertRaises(ValueError):
            score.summary(data)
        data[1,0,0,1] = np.nan
        with self.assertRaises(ValueError):
            score.summary(data)


class AggregateTests(unittest.TestCase):
    def test_report(self):
        payload = json.loads((Path(__file__).parent/'summary.json').read_bytes())
        output = payload['results']
        self.assertEqual(set(output),{'01','05','11','equal_regions'})
        self.assertEqual(sum(payload['decisions'].values()),432)
        self.assertEqual(payload['run']['code'],match.digest(match.SOURCE/'match.py'))
        self.assertEqual(payload['run']['protocol'],match.PLAN)
        for region,row in output.items():
            n = row['attempts']
            self.assertEqual(n,432 if region=='equal_regions' else 144)
            self.assertEqual(row['photographs']*9,n)
            cells = row['joint_correct']
            self.assertEqual(sum(cells.values()),n)
            est = row['estimates']
            for name in ('dino','rootsift'):
                counts = row[name]
                self.assertEqual(counts['accepted']+counts['rejected'], n)
                self.assertEqual(counts['accepted'],counts['correct']+counts['wrong'])
                self.assertEqual(counts['correct'],cells['both']+cells[name+'_only'])
                self.assertAlmostEqual(counts['correct']/n,est[name+'_success_rate']['value'])
            self.assertAlmostEqual(est['success_delta']['value'],
                                   (cells['rootsift_only']-cells['dino_only'])/n)
            self.assertAlmostEqual(est['reduction_delta']['value'],
                                   est['rootsift_brier_reduction']['value']-est['dino_brier_reduction']['value'])
            for stat,metric in est.items():
                self.assertLessEqual(metric['low95'],metric['high95'])
                if region == 'equal_regions':
                    self.assertAlmostEqual(metric['value'],sum(output[r]['estimates'][stat]['value']
                                                              for r in match.GROUPS)/3)
        self.assertEqual(payload['decisions'].get('accepted',0),output['equal_regions']['rootsift']['accepted'])


if __name__ == '__main__':
    unittest.main()
