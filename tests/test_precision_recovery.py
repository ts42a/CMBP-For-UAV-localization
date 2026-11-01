"""Precision-boundary, provenance and scientific-review regression checks."""
import copy
import csv
import io
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest

import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'scripts/localization'),str(ROOT/'scripts/protocol')]
from integrity import digest,sha256,atomic_json
from prior_centres import PriorCentres,SERIALIZATION
from label_windowed import offset_for,shift
from windowed_matcher import RegionIndex,M_PER_DEG_LAT,M_PER_DEG_LON_EQ
from repair_full_run import check_labeler_delta,code_proof,verify_repair,REPAIR,RECEIPT
from study_review import failure_summary


def prior_fixture(variant='prior',precision=False):
    exp={'frames':[{'region_folder':'01','filename':'frame.JPG','lat':'1.125','lon':'2.25'}],
         'variant':variant,'radii':[100],'offsets_per_radius':3,'offset_seed':7,
         'control_offset_m':50. if 'control' in variant else None,
         'config_sha256':'a'*64,'prereg_sha256':'b'*64,'accept_rule':'patch_20'}
    if precision:exp['coordinate_serialization']=SERIALIZATION
    if 'zero' in variant:e,n=0.,0.
    elif 'control' in variant:e,n=50.,0.
    else:e,n=offset_for(7,'01','frame.JPG',100,0)
    lat,lon=shift(1.125,2.25,e,n)
    row={'region':'01','filename':'frame.JPG','variant':variant,'radius_m':'100','offset_k':'0',
         'config_sha256':'a'*64,'prereg_sha256':'b'*64,'accept_rule':'patch_20',
         'offset_east_m':str(round(e,3)),'offset_north_m':str(round(n,3)),
         'center_lat':str(lat if precision else round(lat,8)), 'center_lon':str(lon if precision else round(lon,8))}
    return {'experiment':exp,'experiment_sha256':digest(exp)},row,(lat,lon)


class PrecisionTests(unittest.TestCase):
    def test_rounding_changes_boundary_but_recovery_restores_original_window(self):
        producer,row,exact=prior_fixture()
        lat,lon=exact;rounded=(float(row['center_lat']),float(row['center_lon']))
        dy=(rounded[0]-lat)*M_PER_DEG_LAT;dx=(rounded[1]-lon)*M_PER_DEG_LON_EQ*np.cos(np.radians(lat))
        displacement=np.hypot(dx,dy);distance=100+displacement/2
        tile=SimpleNamespace(center_lat=lat+distance*dy/displacement/M_PER_DEG_LAT,
                             center_lon=lon+distance*dx/displacement/(M_PER_DEG_LON_EQ*np.cos(np.radians(lat))))
        idx=RegionIndex([tile],[],None)
        self.assertEqual(len(idx.window(*exact,100)),0)
        self.assertEqual(len(idx.window(*rounded,100)),1)
        self.assertEqual(len(idx.window(*PriorCentres(producer).get(row),100)),0)

    def test_float64_csv_roundtrip_needs_no_truth(self):
        producer,row,exact=prior_fixture(precision=True)
        producer['experiment']['frames'][0].update(lat='unavailable',lon='unavailable')
        producer['experiment_sha256']=digest(producer['experiment'])
        stream=io.StringIO();writer=csv.DictWriter(stream,fieldnames=list(row));writer.writeheader();writer.writerow(row);stream.seek(0)
        self.assertEqual(PriorCentres(producer).get(next(csv.DictReader(stream))),exact)

    def test_real_synthetic_and_control_prior_variants(self):
        for variant in ('prior','syn_prior','zero','syn_zero','control50','syn_control50'):
            with self.subTest(variant=variant):
                producer,row,exact=prior_fixture(variant)
                self.assertEqual(PriorCentres(producer).get(row),exact)

    def test_wrong_centre_offset_and_producer_rejected(self):
        producer,row,_=prior_fixture()
        for changed in (dict(row,center_lat='1.0'),dict(row,offset_east_m='0'),dict(row,offset_k='3')):
            with self.assertRaises(ValueError):PriorCentres(producer).get(changed)
        bad=copy.deepcopy(producer);bad['experiment']['offset_seed']=8
        with self.assertRaises(ValueError):PriorCentres(bad)
        bad['experiment_sha256']=digest(bad['experiment'])
        with self.assertRaises(ValueError):PriorCentres(bad).get(row)

    def test_label_computation_cannot_change_during_repair(self):
        before='    result = localize()\n    "center_lat": round(clat, 8), "center_lon": round(clon, 8),\n'
        after=before.replace('round(clat, 8)','clat').replace('round(clon, 8)','clon')+"        'coordinate_serialization': 'float64_roundtrip_v1',\n"
        check_labeler_delta(before,after)
        with self.assertRaises(ValueError):check_labeler_delta(before,after.replace('localize()','different_matcher()'))

    def test_reuse_receipt_rejects_tampered_labels_and_unreviewed_code(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);run=root/'run';original=run/REPAIR/'original'
            (root/'scripts').mkdir();(original/'code/scripts').mkdir(parents=True)
            before='"center_lat": round(clat, 8), "center_lon": round(clon, 8),\n'
            (original/'code/scripts/label_windowed.py').write_text(before)
            (root/'scripts/label_windowed.py').write_text('"center_lat": clat, "center_lon": clon,\n')
            (root/'test.py').write_text('new launcher');(original/'code/test.py').write_text('old launcher')
            files={'scripts/label_windowed.py':sha256(original/'code/scripts/label_windowed.py')}
            atomic_json(original/'source_files.json',files)
            old={'source_sha256':digest(files),'launcher_sha256':sha256(original/'code/test.py'),'backend_validation_sha256':'old','threads':6}
            atomic_json(original/'run_plan.json',{'identity':old})
            (run/'labels_real').mkdir();(run/'labels_real/outcomes.csv').write_text('original labels')
            exp={'source_sha256':old['source_sha256']}
            atomic_json(run/'labels_real/run_manifest.json',{'experiment':exp,'experiment_sha256':digest(exp)})
            gate={'pass':True};atomic_json(run/'backend_validation.json',gate)
            proof=code_proof(original,root)
            record={'original_metadata_sha256':{'run_plan.json':sha256(original/'run_plan.json')},'code_proof':proof,
                    'new_launcher_sha256':sha256(root/'test.py'),'new_backend_validation_sha256':digest(gate),
                    'reused_real_labels_sha256':{name:sha256(run/'labels_real'/name) for name in ('outcomes.csv','run_manifest.json')}}
            atomic_json(run/RECEIPT,record)
            identity=dict(old,source_sha256=proof['after_source_sha256'],launcher_sha256=sha256(root/'test.py'),backend_validation_sha256=digest(gate))
            identity['repair_receipt_sha256']=verify_repair(run,identity,root)
            with self.assertRaises(ValueError):verify_repair(run,dict(identity,threads=8),root)
            (run/'labels_real/outcomes.csv').write_text('edited labels')
            with self.assertRaises(ValueError):verify_repair(run,identity,root)
            (run/'labels_real/outcomes.csv').write_text('original labels')
            (root/'scripts/unreviewed.py').write_text('changed computation')
            with self.assertRaises(ValueError):verify_repair(run,identity,root)

    def test_failure_report_keeps_rejected_and_incorrect_distinct(self):
        _,row,_=prior_fixture()
        rows=[dict(row,outcome_primary='rejected',accepted='0',geodesic_error_m='',pred_lat='',pred_lon=''),
              dict(row,offset_k='1',outcome_primary='accepted_incorrect',accepted='1',geodesic_error_m='200',pred_lat='1',pred_lon='2')]
        result=failure_summary(rows)
        self.assertEqual(result['per_region']['01']['outcomes'],{'rejected':1,'accepted_incorrect':1})
        self.assertEqual(result['largest_accepted_errors_for_inspection'][0]['error_m'],200)
        self.assertEqual(result['per_region']['01']['accepted_correct_fraction'],0)


if __name__=='__main__':unittest.main()
