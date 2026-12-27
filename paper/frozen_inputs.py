"""Read-only acceptance of the exact real artifacts frozen before the launcher refactor."""
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'scripts/localization'),str(ROOT/'scripts/predictor')]
from integrity import sha256, digest, read_csv, validate_outcomes
from evaluate_predictors import Data


def validate(run, root=ROOT):
    run=Path(run).resolve();root=Path(root).resolve()
    manifest=root/'paper/frozen/manifest.json'
    frozen=json.loads(manifest.read_text())
    if not run.is_relative_to(root/'results/full'):raise ValueError('Expected a frozen full real input folder')
    for name in ('labels_real/outcomes.csv','labels_real/run_manifest.json','features_real/features.csv',
                 'features_real/embeddings.npz','features_real/run_manifest.json','run_plan.json','frames.json',
                 'backend_validation.json','repairs/coordinate_precision_v1/receipt.json'):
        path=run/name;key=path.relative_to(root).as_posix()
        if frozen['inputs'].get(key)!=sha256(path):raise ValueError('Frozen real input changed: '+key)
    plan=json.loads((run/'run_plan.json').read_text())
    selection=json.loads((run/'frames.json').read_text())
    expected={(r['region'],r['filename'],'prior',str(rad),str(k)) for r in selection['frames'] for rad in (100,300,1000) for k in range(3)}
    if len(selection['frames'])!=6744 or len(expected)!=60696:raise ValueError('Frozen full frame grid incomplete')
    if validate_outcomes(read_csv(run/'labels_real/outcomes.csv'))!=expected:raise ValueError('Frozen label grid incomplete')
    producer=json.loads((run/'labels_real/run_manifest.json').read_text())
    if digest(producer['experiment'])!=producer['experiment_sha256']:raise ValueError('Frozen producer digest invalid')
    gate=json.loads((run/'backend_validation.json').read_text())
    if not gate['pass'] or gate['threads']!=6:raise ValueError('Frozen Mac evidence is not accepted')
    Data(run/'features_real')
    # New analysis may change source, but never the frozen scientific configuration.
    for name,wanted in frozen['source'].items():
        if name.startswith('configs/') and sha256(root/name)!=wanted:raise ValueError('Frozen scientific configuration changed: '+name)
    return {'input_run':str(run),'freeze_manifest_sha256':sha256(manifest),
            'frames':6744,'attempts':60696,'original_run_identity_sha256':digest(plan['identity']),
            'scope':'Full real-data RQ1/RQ2 under the recorded Mac CPU execution and precision-repair addenda; H1/H4 optional future experiments.'}
