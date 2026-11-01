"""Audited in-place recovery of a stopped full run after the prior precision fix.

Original labels and producer manifests stay byte-for-byte unchanged. Original
launcher metadata and source must have been archived before editing. A fresh Mac
benchmark validates the repaired code; only the serialization-only label writer
change and enumerated downstream changes are permitted by this migration.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'scripts/localization'))
from integrity import atomic_json, digest, sha256, read_csv, validate_outcomes

REPAIR = 'repairs/coordinate_precision_v1'
RECEIPT = REPAIR + '/receipt.json'
ALLOWED = {
    'scripts/label_windowed.py', 'scripts/predictor/map_features.py',
    'scripts/localization/prior_centres.py', 'scripts/protocol/repair_full_run.py',
    'scripts/protocol/full_study_report.py', 'scripts/protocol/study_review.py',
    'scripts/predictor/evaluate_predictors.py',
}


def source_files(root):
    return {p.relative_to(root).as_posix(): sha256(p) for base in ('scripts', 'kaggle')
            for p in sorted((root/base).rglob('*.py'))}


def check_labeler_delta(before, after):
    """Reject any change to inference, query generation, acceptance or scoring."""
    after = after.replace("        'coordinate_serialization': 'float64_roundtrip_v1',\n", '')
    after = after.replace('"center_lat": clat, "center_lon": clon,',
                          '"center_lat": round(clat, 8), "center_lon": round(clon, 8),')
    if before != after:
        raise ValueError('Label computation changed beyond coordinate serialization; labels cannot be reused')


def code_proof(original, root):
    before = json.loads((original/'source_files.json').read_text())
    after = source_files(root)
    for name, wanted in before.items():
        if sha256(original/'code'/name) != wanted:
            raise ValueError('Original source archive is damaged: ' + name)
    changed = sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))
    if set(changed)-ALLOWED:
        raise ValueError('Unreviewed source changes prohibit label reuse: ' + str(set(changed)-ALLOWED))
    check_labeler_delta((original/'code/scripts/label_windowed.py').read_text(),
                       (root/'scripts/label_windowed.py').read_text())
    return {'before_source_sha256': digest(before), 'after_source_sha256': digest(after),
            'changed_files': {k: {'before': before.get(k), 'after': after.get(k)} for k in changed},
            'label_computation_unchanged': True}


def verify_repair(run, identity, root=ROOT):
    """Called on every resumed launch and when accepting a reused label producer."""
    run, root = Path(run), Path(root)
    path = run/RECEIPT
    record = json.loads(path.read_text())
    original = run/REPAIR/'original'
    old = json.loads((original/'run_plan.json').read_text())['identity']
    for name, wanted in record['original_metadata_sha256'].items():
        if sha256(original/name) != wanted:raise ValueError('Original run metadata changed: '+name)
    if code_proof(original, root) != record['code_proof']:
        raise ValueError('Repaired source differs from the audited migration')
    proof = record['code_proof']
    if old['source_sha256'] != proof['before_source_sha256'] or identity['source_sha256'] != proof['after_source_sha256']:
        raise ValueError('Migration source identity mismatch')
    if sha256(root/'test.py') != record['new_launcher_sha256'] or identity['launcher_sha256'] != record['new_launcher_sha256']:
        raise ValueError('Migration launcher changed')
    if sha256(original/'code/test.py') != old['launcher_sha256']:
        raise ValueError('Original launcher archive changed')
    for name, value in old.items():
        if name not in ('source_sha256', 'launcher_sha256', 'backend_validation_sha256'):
            if name == 'query_images_sha256' and name not in identity:continue  # plan-only; real launches hash images
            if identity.get(name) != value:raise ValueError('Migration changed a frozen run input: '+name)
    if identity['backend_validation_sha256'] != record['new_backend_validation_sha256']:
        raise ValueError('Migration backend validation changed')
    saved = json.loads((run/'backend_validation.json').read_text())
    if not saved.get('pass') or digest({k:v for k,v in saved.items() if k!='checked_utc'}) != record['new_backend_validation_sha256']:
        raise ValueError('Repaired backend receipt is absent or changed')
    for name, wanted in record['reused_real_labels_sha256'].items():
        if sha256(run/'labels_real'/name) != wanted:raise ValueError('Preserved real labels changed: '+name)
    producer=json.loads((run/'labels_real/run_manifest.json').read_text())
    if producer['experiment']['source_sha256'] != old['source_sha256'] or digest(producer['experiment']) != producer['experiment_sha256']:
        raise ValueError('Preserved label producer identity mismatch')
    expected=sha256(path)
    if identity.get('repair_receipt_sha256', expected)!=expected:
        raise ValueError('Repair receipt changed')
    return expected


def finish_migration(run):
    """Finish a recorded migration after an interruption between atomic writes."""
    original=run/REPAIR/'original'
    record=json.loads((run/RECEIPT).read_text())
    plan=json.loads((original/'run_plan.json').read_text())
    identity=dict(plan['identity'],source_sha256=record['code_proof']['after_source_sha256'],
                  launcher_sha256=record['new_launcher_sha256'],
                  backend_validation_sha256=record['new_backend_validation_sha256'])
    identity['repair_receipt_sha256']=verify_repair(run,identity)
    plan.update(identity=identity,repair_receipt=RECEIPT)
    atomic_json(run/'run_plan.json',plan)
    status=json.loads((original/'status.json').read_text())
    status.update(state='ready_to_resume',current_stage='features_real',identity_sha256=digest(identity),updated_utc=record['created_utc'])
    for name in ('pid','child_pid','progress'):status.pop(name,None)
    status['stages']={'labels_real':status['stages']['labels_real']}
    atomic_json(run/'status.json',status)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_dir',type=Path)
    parser.add_argument('--benchmark-dir',type=Path,required=True)
    args=parser.parse_args();run=args.run_dir.resolve()
    if not run.is_relative_to(ROOT/'results/full'):parser.error('Expected a results/full run')
    spec=importlib.util.spec_from_file_location('repair_launcher',ROOT/'test.py')
    launcher=importlib.util.module_from_spec(spec);spec.loader.exec_module(launcher)
    with launcher.acquire_lock(run):
        if (run/RECEIPT).exists():
            active=json.loads((run/'run_plan.json').read_text())['identity']
            status=json.loads((run/'status.json').read_text())
            if not active.get('repair_receipt_sha256') or status['identity_sha256']!=digest(active):finish_migration(run)
            else:verify_repair(run,active)
            print('Repair applied and verified');return 0
        original=run/REPAIR/'original'
        plan=json.loads((original/'run_plan.json').read_text());old=plan['identity']
        status=json.loads((original/'status.json').read_text())
        if old['mode']!='full' or old['backend']!='mac-cpu' or status['stages']['labels_real']['state']!='complete':
            raise ValueError('Recovery requires a Mac full run with completed real labels')
        if set(status['stages'])-{'preflight','labels_real','features_real'}:
            raise ValueError('Downstream results exist; this narrowly scoped recovery cannot reuse them')
        proof=code_proof(original,ROOT)
        if old['source_sha256']!=proof['before_source_sha256']:raise ValueError('Original code does not reproduce the old run identity')
        hashes=json.loads((original/'label_hashes.json').read_text())
        for name,wanted in hashes.items():
            if sha256(run/'labels_real'/name)!=wanted or status['stages']['labels_real']['outputs'].get(str(run/'labels_real'/name))!=wanted:
                raise ValueError('Completed real label output changed')
        from mac_cpu_gate import check
        gate=check(args.benchmark_dir,old['threads'])
        if not gate['pass']:raise ValueError('Fresh Mac benchmark failed: '+gate.get('blocker','unknown'))
        current=gate['execution_identity']
        checks={'configs':'config_sha256','embedding_files':'embedding_files_sha256','dataset_semantic_sha256':'dataset_semantic_sha256','python':'python'}
        for new_key,old_key in checks.items():
            if current[new_key]!=old[old_key]:raise ValueError('Frozen environment/data changed: '+old_key)
        if any(current['packages'][k]!=v for k,v in old['packages'].items()):raise ValueError('Runtime packages changed')
        selection=json.loads((run/'frames.json').read_text())
        if digest(selection)!=old['selection_sha256']:raise ValueError('Frame selection changed')
        rows=read_csv(run/'labels_real/outcomes.csv')
        expected={(r['region'],r['filename'],'prior',str(radius),str(k)) for r in selection['frames'] for radius in (100,300,1000) for k in range(3)}
        if len(selection['frames'])!=6744 or validate_outcomes(rows)!=expected:raise ValueError('Completed label grid is not the full study')
        # Check all recovered inputs against the frozen localizer's window geometry.
        from prior_centres import PriorCentres
        from region_map import load_region
        from tile_index import TileSpec
        from windowed_matcher import RegionIndex
        centres=PriorCentres(json.loads((run/'labels_real/run_manifest.json').read_text()))
        checked=0
        for region in sorted({r['region'] for r in rows}):
            rasters,tiles=load_region(region,TileSpec(1024,512));index=RegionIndex(tiles,rasters,None)
            for row in (r for r in rows if r['region']==region):
                if len(index.window(*centres.get(row),int(row['radius_m'])))!=int(row['n_window_tiles']):
                    raise ValueError('Precise prior still disagrees with label window')
                checked+=1
        stable={k:v for k,v in gate.items() if k!='checked_utc'}
        record={'schema':'coordinate_precision_repair_v1','created_utc':datetime.now(timezone.utc).isoformat(),
                'reason':'8-decimal CSV centres changed one boundary window; recover exact original prior inputs for existing labels and retain float64 precision for new labels.',
                'original_metadata_sha256':{name:sha256(original/name) for name in ('run_plan.json','status.json','backend_validation.json','frames.json','source_files.json','label_hashes.json')},
                'code_proof':proof,'new_launcher_sha256':sha256(ROOT/'test.py'),
                'new_backend_validation_sha256':digest(stable),'reused_real_labels_sha256':hashes,
                'precise_windows_verified':checked,'coordinate_recovery':centres.report(),
                'chronology':'Bug fix after full real labels were generated; original evidence retained. No outcome values, decision rules, splits or acceptance thresholds changed.'}
        atomic_json(run/'backend_validation.json',gate)
        atomic_json(run/RECEIPT,record)
        finish_migration(run)
        print(f'Repair recorded. {checked} real attempts preserved; features and downstream stages will resume.')
    return 0


if __name__=='__main__':raise SystemExit(main())
