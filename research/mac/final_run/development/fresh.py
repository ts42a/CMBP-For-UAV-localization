"""Fresh real-image A0 run for the post-quarantine development cohort only.

Use the locked interpreter in ../reference/build/p3/clean/env with -IB.
--plan performs read-only checks without constructing a model, matching or fitting.
--start runs once, synchronously. A valid comparison may contain differences.
"""
import argparse
from collections import Counter
from contextlib import redirect_stdout, redirect_stderr
import csv
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import runpy
import signal
import subprocess
import sys
import time
import traceback

os.umask(0o077)
D = Path(__file__).resolve().parent
R = D.parents[3]
B = D.parent / 'benchmark'
ENV = D.parent / 'reference/build/p3/clean/env'
L, F = D / 'labels_real', D / 'features_real'
OLD = R / 'build/p0/quarantine'
ARCHIVE = R / 'results/full/mac_cpu_run_100pct_seed20261014'
HEAD = '3c8995a407da0cb734ac59f854f5e9cdcbb0aec8'
REGIONS = ('01','02','03','04','05','06','08','09','10','11')
THREADS = 6
CONFIG = 'configs/matcher_stage4_frozen.yaml'
N, ATTEMPTS = 6652, 59868
os.chdir(R)
for name in ('PYTHONPATH', 'PYTHONHOME', 'CMBL_EXECUTION_BACKEND'):
    os.environ.pop(name, None)
os.environ.update(CMBL_ROOT=str(R), CMBL_EXECUTION_BACKEND='mac-cpu', CUDA_VISIBLE_DEVICES='',
                  PYTHONDONTWRITEBYTECODE='1', PYTHONUNBUFFERED='1', MPLCONFIGDIR=str(D / 'mpl'),
                  PROJ_NETWORK='OFF', HF_HUB_OFFLINE='1', GIT_OPTIONAL_LOCKS='0')
for name in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[name] = str(THREADS)
sys.path[:0] = [str(R / 'scripts/localization'), str(R / 'scripts/protocol'), str(R / 'scripts')]
import numpy as np
import yaml
from integrity import atomic_json, read_csv, validate_outcomes, key, encoded_keys, digest, sha256, KEY, OUTCOME_FIELDS
from frame_exclusions import load_frame_exclusions
from query_select import select_queries
from geo_utils import geodesic_m
import mac_cpu_gate

COMMANDS = {
    'labels_real': ['scripts/label_windowed.py','--set','full','--frames-json',str(D/'frames.json'),
                    '--query-source','real','--out',str(L)],
    'features_real': ['scripts/predictor/map_features.py','--outcomes',str(L/'outcomes.csv'),
                      '--out',str(F),'--fig-name',str(D/'figures/real')]
}
STATE = {}
def stamp():
    return datetime.now(timezone.utc).isoformat()

def read(p):
    return json.loads(p.read_bytes())

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def status(phase, **updates):
    STATE.update(phase=phase, current_stage=phase, updated_utc=stamp(), **updates)
    atomic_json(D/'status.json', STATE)
    print(stamp(), STATE['status'], phase, STATE.get('frames_done',0), flush=True)

def git_check():
    def git(*args):
        return subprocess.check_output(['git',*args], text=True, cwd=R).strip()
    require(git('rev-parse','HEAD') == HEAD, 'Checkout changed')
    require(not git('status','--porcelain','--','scripts','configs','run_study.py','paper/frozen/manifest.json',
                    'reports/p3/reproduction.csv','reports/p3/reproduction.json','reports/p3/cohorts.csv',
                    'results/stage8/pilot_v3/predictions.csv','requirements-localization.txt'), 'Study sources changed')

def inputs():
    git_check()
    inventory = ENV.parent/'frozen.json'
    require(sha256(inventory)==read(R/'reports/p3/reproduction.json')['frozen']['manifest_sha256'],
            'Archived inventory differs from tracked evidence')
    manifest = read(inventory)
    for name in ('run_plan.json','frames.json'):
        path = ARCHIVE/name
        require(sha256(path)==manifest[str(path.relative_to(R))], 'Frozen input registry changed: '+name)
    frozen = read(ARCHIVE/'run_plan.json')['identity']
    current = mac_cpu_gate.execution_identity()
    require(frozen['threads']==THREADS and all(current['packages'].get(k)==v for k,v in frozen['packages'].items()),
            'Original environment pins or thread count differ')
    require((current['system'], current['machine'], current['python']) == ('Darwin','arm64',frozen['python']),
            'Requires the locked Apple Silicon Python')
    require(current['dataset_semantic_sha256']==frozen['dataset_semantic_sha256'], 'Dataset identity differs')
    require(all(current['configs'].get(k)==v for k,v in frozen['config_sha256'].items()), 'Config differs')
    expected_files = {f'region{region}_dinov2_vits14_224.{suffix}' for region in REGIONS for suffix in ('npz','meta.json')}
    require(current['embedding_files']=={n:frozen['embedding_files_sha256'][n] for n in expected_files},
            'Tile cache inventory or digest differs from frozen descriptor registry')
    proto = yaml.safe_load((R/'configs/preregistration_v1.yaml').read_text())
    require((proto['inputs']['frozen_matcher'],proto['inputs']['matcher_id'],proto['search_window']['radii_m'],
             proto['prior_offset']['seed'],proto['prior_offset']['offsets_per_frame_per_radius'],
             proto['accept_rule']['selected'],proto['tolerances_m']['primary']) ==
            (CONFIG,'dinov2_patch_s23',[100,300,1000],20260927,3,'patch_20',100), 'Wrong prior or matcher')
    return current, frozen

def select():
    rows = read_csv(R/'datasets/manifests/manifest.csv')
    original = sorted((r for r in rows if r['region_folder'] in REGIONS),
                      key=lambda r:(r['region_folder'],int(r['num'])))
    require(len(original)==6744, 'Wrong source cohort')
    def disputed(r):
        return r['region_folder']=='06' and 93 <= int(r['num']) <= 184
    require([int(r['num']) for r in original if disputed(r)]==list(range(93,185)), 'Quarantine range incomplete')
    selected = [r for r in original if not disputed(r)]
    # Reproduce the historical pilot design on the original inventory, never re-sample after quarantine.
    pilots = {(region, r['filename']) for region in REGIONS for r in select_queries(
        [x for x in original if x['region_folder']==region], 10, 20260927)}
    ref = read(R/'configs/mac_cpu_execution_v1.json')['reference']
    keys, source = load_frame_exclusions(ref['public_primary_labels'], R)
    require(len(pilots)==100 and keys==pilots and source['sha256']==ref['sha256'], 'Pilot keys changed')
    v5 = yaml.safe_load((R/'configs/predictor_protocol_v5.yaml').read_text())
    v5keys, v5source = load_frame_exclusions(v5['evaluation']['headline_exclude_frames'], R)
    require(v5source['source']==source['source'] and v5keys==pilots, 'v5 pilot exclusions differ')
    def basic(r):
        return {'region':r['region_folder'], 'filename':r['filename'], 'num':int(r['num'])}
    require([basic(r) for r in original]==read(ARCHIVE/'frames.json')['frames'], 'Original ordering changed')
    frames = [dict(basic(r), pilot=(r['region_folder'],r['filename']) in pilots) for r in selected]
    require(len(frames)==len({(r['region'],r['filename']) for r in frames})==N, 'Invalid frame count or duplicates')
    require(frames[0]['filename']=='01_0001.JPG' and frames[-1]['filename']=='11_0590.JPG', 'Wrong endpoints')
    tables = read_csv(R/'reports/p3/cohorts.csv')
    for cohort, flag in [('quarantine_full',None), ('quarantine_pilot',True), ('quarantine',False)]:
        counts = Counter(f['region'] for f in frames if flag is None or f['pilot']==flag)
        target = {r['region']:int(r['frames']) for r in tables if r['cohort']==cohort and r['region']!='all'}
        require(counts==target,'Per-region counts differ: '+cohort)
    require(sum(f['pilot'] for f in frames)==97, 'Pilot membership differs')
    require(all(f['filename']!='06_0172.JPG' for f in frames),'Disputed benchmark frame in development')
    selection = dict(scope='All real development frames after quarantine, including pilots for source training',
                     regions=REGIONS, excluded='07 and 06 numbers 93 through 184 inclusive', selected_frames=N,
                     benchmark_note='The fixed CPU repeatability test includes 06_0172.JPG for validation only. No benchmark results enter development.',
                     attempts=ATTEMPTS, pilot_frames=97, pilot_source=source, headline_frames=6555,
                     headline_attempts=58995, per_region=dict(Counter(f['region'] for f in frames)), frames=frames)
    return selection, selected

def check_images(selected, frozen):
    actual = {}
    for r in selected:
        reg, name = r['region_folder'], r['filename']
        path = R / 'datasets/raw/UAV_VisLoc_dataset' / reg / 'drone' / name
        # Mirror label_windowed's path resolution. Reject unexpected alternate sources.
        if r.get('image_path') and Path(r['image_path']).is_file():
            require(Path(r['image_path']).samefile(path), 'Image path shadows SSD file: '+name)
        k = reg+'/'+name
        actual[k] = sha256(path)
        require(actual[k]==frozen['query_images_sha256'][k], 'Query image digest differs: '+k)
    require(len(actual)==N,'Missing query images')
    return digest(actual)

def check_tiles():
    from dino_embedder import verify_model_artifacts, load_embedding_cache
    from region_map import load_region, TileSpec
    _, pin = verify_model_artifacts()
    totals = {}
    for region in REGIONS:
        rasters, tiles = load_region(region, TileSpec(1024,512))
        path = R / f'datasets/cache/embeddings/region{region}_dinov2_vits14_224.npz'
        emb, _, meta = load_embedding_cache(path, tiles=tiles, rasters=rasters)
        require(len(emb)==len(tiles) and len(tiles)>0, 'Descriptor dimensions differ')
        totals[region] = dict(tiles=len(tiles), rasters=meta['integrity']['rasters_sha256'])
    return dict(verified_weight_sha256=pin['weights_sha256'], revision=pin['revision'], pinned_tiles=totals)

def registry():
    p = R/'reports/p3/reproduction.csv'
    require(sha256(p)==read(R/'reports/p3/reproduction.json')['comparison_sha256'], 'Comparison registry changed')
    records = {r['project_file']:r['archived_sha256'] for r in read_csv(p)}
    hashes = {}
    for name in ('outcomes.csv','features.csv','embeddings.npz','run_manifest.json'):
        path = OLD/name
        hashes[name] = sha256(path)
        require(hashes[name]==records[str(path.relative_to(R))], 'Retained comparison input changed: '+name)
    return hashes

def identity(current):
    cfg = current['configs']
    return dict(config_path=CONFIG, config_sha256=cfg[Path(CONFIG).name],
                prereg_sha256=cfg['preregistration_v1.yaml'], matcher_id='dinov2_patch_s23',
                accept_rule='patch_20', variant='prior')

def expected(selection):
    return [(f['region'], f['filename'], 'prior', str(radius), str(k))
            for f in selection['frames'] for radius in (100,300,1000) for k in range(3)]

def check_producers(current, selected):
    cfg = current['configs']
    producer = read(L/'run_manifest.json')
    ident = identity(current)
    common = dict(git_commit=HEAD,git_dirty_scripts_or_configs=False, prereg_sha256=ident['prereg_sha256'])
    cache = {}
    for region in REGIONS:
        name = f'region{region}_dinov2_vits14_224'
        cache[region] = {'data':current['embedding_files'][name+'.npz'],'metadata':current['embedding_files'][name+'.meta.json']}
    exp = dict(config_sha256=ident['config_sha256'], prereg_sha256=ident['prereg_sha256'],
               splits_sha256=cfg['splits_v1.json'], accept_rule='patch_20', variant='prior', radii=[100,300,1000],
               offsets_per_radius=3, offset_seed=20260927, control_offset_m=None, h1_protocol_sha256=None,
               frames=[{k:v for k,v in r.items() if k!='image_path'} for r in selected],
               source_sha256=current['source_sha256'], coordinate_serialization='float64_roundtrip_v1',
               cache_sha256={f'region{k}_dinov2_vits14_224.npz':v for k,v in cache.items()})
    require(producer['experiment']==exp and producer['experiment_sha256']==digest(exp), 'Label experiment differs')
    require(not producer['args']['resume'] and not (L/'resume_events.jsonl').exists()
            and producer['args']['frames_json']==str(D/'frames.json') and producer['args']['set']=='full'
            and producer['query_source']=='real' and producer['n_frames']==N, 'Label source or resume mismatch')
    for k,v in common.items():
        require(producer[k]==v, 'Label producer changed: '+k)
    feature = read(F/'run_manifest.json')
    for k,v in dict(common, protocol_sha256=cfg['predictor_protocol_v1.yaml'], outcomes_path=str(L/'outcomes.csv'),
                    outcomes_sha256=sha256(L/'outcomes.csv'), outcome_manifest_sha256=sha256(L/'run_manifest.json'),
                    features_csv_sha256=sha256(F/'features.csv'), embeddings_npz_sha256=sha256(F/'embeddings.npz'),
                    cache_identities=cache, n_rows=ATTEMPTS).items():
        require(feature[k]==v, 'Feature producer changed: '+k)
    require(feature['prior_coordinates']['input_serialization']=='float64_roundtrip_v1' and
            feature['prior_coordinates']['producer_experiment_sha256']==digest(exp), 'Feature prior source differs')
    require((D/'figures/real/distinct_vs_radius.png').stat().st_size>0, 'Missing map feature figure')

def check_grid(rows, features, selection, selected, current, *, historical):
    from label_windowed import offset_for, shift, region_to_group7
    grid = expected(selection)
    require(len(grid)==len(set(grid))==ATTEMPTS and validate_outcomes(rows,identity(current))==set(grid),
            'Attempt grid or identity differs')
    groups = region_to_group7()
    for i,(k,r,f) in enumerate(zip(grid,rows,features,strict=True)):
        q = selected[i//9]
        require(key(r)==key(f)==k and r['num']==f['num']==q['num'] and
                r['group_7']==f['group_7']==groups[k[0]], f'Unexpected key/order/group at {k}')
        e,n = offset_for(20260927,k[0],k[1],int(k[3]),int(k[4]))
        lat,lon = float(q['lat']),float(q['lon'])
        c = shift(lat,lon,e,n)
        saved = tuple(float(r[x]) for x in ('center_lat','center_lon'))
        require(saved==(tuple(round(v,8) for v in c) if historical else c)
                and tuple(float(f[x]) for x in ('center_lat','center_lon'))==c, f'Prior coordinates differ at {k}')
        require((float(r['offset_east_m']),float(r['offset_north_m']),float(r['offset_dist_m']))==
                (round(e,3),round(n,3),round(float(np.hypot(e,n)),3)), f'Prior offset differs at {k}')
        distance = geodesic_m(lon,lat,c[1],c[0])
        require(float(r['truth_dist_to_center_m'])==round(distance,3)
                and int(r['truth_within_radius'])==int(distance<=int(k[3])), f'Truth distance differs at {k}')
        if r['pred_lat']:
            err = geodesic_m(lon,lat,float(r['pred_lon']),float(r['pred_lat']))
            require(abs(err-float(r['geodesic_error_m']))<=.000501, f'Error differs at {k}')
        require(r['n_window_tiles']==f['n_window_tiles'] and int(f['label'])==int(r['outcome_primary']=='accepted_correct')
                and f['protocol_sha256']==current['configs']['predictor_protocol_v1.yaml'], f'Feature join differs at {k}')
    return digest(grid)

def verify_embeddings(folder, rows, other=None):
    differences = {}
    with np.load(folder/'embeddings.npz',allow_pickle=False) as data:
        require(list(data['attempt_keys'])==encoded_keys(rows), 'Embedding order differs from feature keys')
        for name in ('near','window'):
            a = data[name]
            require(a.dtype==np.float32 and a.shape==(ATTEMPTS,384) and np.isfinite(a).all(),
                    'Bad embedding array: '+name)
            if other:
                with np.load(other/'embeddings.npz',allow_pickle=False) as old:
                    b = old[name]
                    differences[name] = np.flatnonzero(np.any(a!=b,axis=1)).tolist()
    return differences

def compare(selection, selected, current, *, dry=False):
    historical_hashes = registry()
    old = read_csv(OLD/'outcomes.csv',OUTCOME_FIELDS)
    prior = read_csv(OLD/'features.csv')
    grid = check_grid(old,prior,selection,selected,current,historical=True)
    verify_embeddings(OLD,prior)
    if dry:
        return {'retained_keys_checked':len(old),'grid_sha256':grid,'retained_sha256':historical_hashes}
    new = read_csv(L/'outcomes.csv',OUTCOME_FIELDS)
    fresh = read_csv(F/'features.csv',prior[0].keys())
    require(check_grid(new,fresh,selection,selected,current,historical=False)==grid, 'Ordered key digest changed')
    from integrity import validate_feature_pair
    from label_windowed import region_to_group7
    import pandas as pd
    df = pd.read_csv(F/'features.csv',dtype={'region':str,'group_7':str})
    with np.load(F/'embeddings.npz',allow_pickle=False) as npz:
        validate_feature_pair(F,df,npz,region_to_group7())
    del df
    arrays = {k:set(v) for k,v in verify_embeddings(F,fresh,OLD).items()}
    ignored = {'runtime_s','frame_setup_s','frame_cpu_s','center_lat','center_lon'}
    fields = [x for x in OUTCOME_FIELDS if x not in ignored]
    totals, changes, scored, recorded = Counter(), Counter(), Counter(), Counter()
    accepted_both = within5 = mismatch = scored_diff = 0
    max_sep = max_accepted_sep = 0.
    with (D/'mismatches.csv').open('x',newline='') as out:
        log = csv.writer(out)
        log.writerow([*KEY,'pilot','changes','old_outcome','fresh_outcome','old_lat','old_lon','fresh_lat','fresh_lon',
                      'predicted_separation_m','old_values','fresh_values'])
        for i,(a,b,u,v) in enumerate(zip(old,new,prior,fresh,strict=True)):
            pilot = selection['frames'][i//9]['pilot']
            recorded[a['outcome_primary']]+=1
            totals[b['outcome_primary']]+=1
            if not pilot:
                scored[b['outcome_primary']]+=1
            sep = None
            if a['pred_lat'] and b['pred_lat']:
                sep = geodesic_m(float(a['pred_lon']),float(a['pred_lat']),float(b['pred_lon']),float(b['pred_lat']))
                max_sep=max(max_sep,sep)
                if a['accepted']==b['accepted']=='1':
                    accepted_both+=1
                    within5+=int(sep<=5)
                    max_accepted_sep=max(max_accepted_sep,sep)
            diffs = {k:(a[k],b[k]) for k in fields if a[k]!=b[k]}
            diffs.update({'feature.'+k:(u[k],v[k]) for k in u if u[k]!=v[k]})
            for array, indices in arrays.items():
                if i in indices:
                    diffs['embedding.'+array] = ('retained','different')
            if diffs:
                mismatch+=1
                scored_diff+=int(not pilot)
                changes.update(diffs.keys())
                values=[json.dumps({k:x[j] for k,x in diffs.items()},sort_keys=True) for j in (0,1)]
                log.writerow([*key(a),int(pilot),'|'.join(diffs),a['outcome_primary'],b['outcome_primary'],
                              a['pred_lat'],a['pred_lon'],b['pred_lat'],b['pred_lon'],sep,*values])
    return dict(result='differences' if mismatch else 'agreement', keys_checked=ATTEMPTS, grid_sha256=grid,
                identities_checked=ATTEMPTS, prior_centers_verified=ATTEMPTS, prior_mismatches=0,
                prior_comparison='Original outcome centers rounded to 8 decimals. Both feature tables and new outcomes use exact deterministic float64 inputs.',
                retained_sha256=historical_hashes, retained_outcomes=dict(recorded), fresh_outcomes=dict(totals),
                fresh_headline_outcomes=dict(scored), changed_attempts=mismatch, changed_headline_attempts=scored_diff,
                different_fields=dict(changes), outcome_disagreements=changes['outcome_primary'],
                acceptance_disagreements=changes['accepted'], binary_label_disagreements=changes['feature.label'],
                predicted_coordinate_max_separation_m=max_sep, both_accepted=accepted_both, both_accepted_within_5m=within5,
                both_accepted_max_separation_m=max_accepted_sep, ignored_timing_fields=sorted(x for x in ignored if x.endswith('_s')),
                mismatch_file_sha256=sha256(D/'mismatches.csv'))

def gate():
    result = mac_cpu_gate.check(B,threads=THREADS,root=R)
    require(result['pass'], 'Fresh CPU benchmark required: '+result.get('blocker','gate failed'))
    require(not any(B.rglob('resume_events.jsonl')), 'Benchmark contains a prior session')
    accepted = read(B/'acceptance.json')
    require({k:v for k,v in result.items() if k!='checked_utc'}==
            {k:v for k,v in accepted.items() if k!='checked_utc'}, 'Fresh CPU benchmark receipt differs')
    return result

class Progress:
    """Tee only the original writer's flushed progress into the status record."""
    def __init__(self, log, phase):
        self.log, self.phase, self.last = log,phase,0
    def write(self, text):
        n=self.log.write(text)
        if 'attempts=9 wall=' in text:
            STATE['frames_done']+=1
            STATE['attempts_done']=9*STATE['frames_done']
            STATE['last_frame']=text.split()[0]
        elif self.phase=='features_real' and re.match('region [0-9]+:',text):
            STATE['feature_regions_done']+=1
        return n
    def flush(self):
        self.log.flush()
        if (D/'STOP').exists():
            raise KeyboardInterrupt('Stop requested')
        if time.monotonic()-self.last>=20:
            self.last=time.monotonic()
            status(self.phase)

def produce(phase):
    if (D/'STOP').exists():
        raise KeyboardInterrupt('Stop requested')
    command=COMMANDS[phase]
    status(phase, command=command, stage_started_utc=stamp())
    dest = D/phase
    require(not os.path.lexists(dest), 'Refusing pre-existing output '+str(dest))
    original=sys.argv
    try:
        with (D/(phase+'.log')).open('x',buffering=1) as log:
            with redirect_stdout(Progress(log,phase)), redirect_stderr(log):
                sys.argv=command.copy()
                try:
                    runpy.run_path(str(R/command[0]), run_name='__main__')
                except SystemExit as exc:
                    if exc.code not in (0,None):
                        raise RuntimeError(f'{phase} exited with {exc.code}') from exc
    finally:
        sys.argv=original
    require((dest/'run_manifest.json').is_file(), phase+' did not finish')
    if phase=='labels_real':
        require(STATE['frames_done']==N, 'Frame log incomplete')
    else:
        require(STATE['feature_regions_done']==len(REGIONS), 'Feature region log incomplete')
    status(phase, command=None, stage_completed_utc=stamp())

def start():
    # No force or resume mode. The exclusive marker also covers crashes and stale output.
    for name in ('started.once','status.json','run_plan.json','backend_validation.json','frames.json',
                 'labels_real','features_real','labels_real.log','features_real.log','comparison.json',
                 'mismatches.csv','figures','STOP','env.json','mpl','predictors','reports'):
        require(not os.path.lexists(D/name), 'Refusing previous run artifact: '+name)
    with (D/'started.once').open('x') as handle:
        handle.write(str(os.getpid())+'\n')
    STATE.update(status='running',pid=os.getpid(),started_utc=stamp(),frames_done=0,attempts_done=0,
                 feature_regions_done=0,expected_frames=N, expected_attempts=ATTEMPTS)
    def stop(*_):
        raise KeyboardInterrupt('Termination requested')
    signal.signal(signal.SIGTERM,stop)
    try:
        status('benchmark')
        validation=gate()
        atomic_json(D/'backend_validation.json',validation)
        status('verify_inputs')
        current,frozen=inputs()
        require(validation['execution_identity']==current, 'Benchmark environment changed')
        selection,selected=select()
        hashes=check_images(selected,frozen)
        tiles=check_tiles()
        import torch
        torch.backends.cuda.matmul.allow_tf32=False
        torch.backends.cudnn.allow_tf32=False
        torch.backends.cudnn.benchmark=False
        require(torch.get_num_threads()==6 and not torch.cuda.is_available() and torch.get_default_dtype()==torch.float32
                and torch.get_default_device().type=='cpu', 'Wrong execution device, precision or thread count')
        env=dict(python=sys.executable,torch=str(torch.__version__),torch_threads=torch.get_num_threads(),
                 cuda_available=torch.cuda.is_available(),default_dtype=str(torch.get_default_dtype()),
                 default_device=str(torch.get_default_device()),backend=os.environ['CMBL_EXECUTION_BACKEND'])
        atomic_json(D/'env.json',env)
        plan=dict(head=HEAD,execution_identity=current,threads=6,scope='Real A0 development only, after quarantine',
                  launcher_sha256=sha256(__file__),selection_sha256=digest(selection),query_images_count=N,
                  query_images_digest=hashes,query_hash_registry=sha256(ARCHIVE/'run_plan.json'),tiles=tiles,
                  backend_validation_sha256=sha256(D/'backend_validation.json'),commands=COMMANDS)
        atomic_json(D/'frames.json',selection)
        atomic_json(D/'run_plan.json',{'identity':plan,'identity_sha256':digest(plan)})
        require(digest(read(D/'frames.json'))==plan['selection_sha256'], 'Selection serialization mismatch')
        require(mac_cpu_gate.execution_identity()==current,'Source drift before matching')
        produce('labels_real')
        require(mac_cpu_gate.execution_identity()==current,'Source drift before feature generation')
        produce('features_real')
        status('verify')
        require(inputs()[0]==current and sha256(__file__)==plan['launcher_sha256'], 'Input or code drift')
        require(check_images(selected,frozen)==hashes and check_tiles()==tiles, 'Image or map drift')
        require(sha256(D/'backend_validation.json')==plan['backend_validation_sha256']
                and digest(read(D/'frames.json'))==plan['selection_sha256'], 'Run identity changed')
        check_producers(current,selected)
        status('comparison')
        result=compare(selection,selected,current)
        result['generated_sha256']={str(p.relative_to(D)):sha256(p) for p in (
            L/'outcomes.csv',L/'run_manifest.json',F/'features.csv',F/'embeddings.npz',F/'run_manifest.json',
            D/'frames.json',D/'run_plan.json',D/'env.json',D/'backend_validation.json')}
        atomic_json(D/'comparison.json',result)
        status('complete',status='verified',comparison=result['result'],changed_attempts=result['changed_attempts'],
               completed_utc=stamp(),comparison_sha256=sha256(D/'comparison.json'))
    except BaseException as exc:
        status(STATE.get('phase','setup'), status='interrupted' if isinstance(exc,KeyboardInterrupt) else 'failed',
               error=repr(exc), stopped_utc=stamp())
        traceback.print_exc()
        raise

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--plan',action='store_true')
    mode.add_argument('--start',action='store_true')
    args=parser.parse_args()
    require(sys.flags.isolated and sys.flags.dont_write_bytecode and __debug__ and Path(sys.prefix)==ENV,
            'Use the locked reference/build/p3/clean/env/bin/python -IB')
    require(D.stat().st_mode & 0o777 == 0o700,'Private run folder must be mode 0700')
    if args.start:
        start()
        return
    current,frozen=inputs()
    selection,selected=select()
    print(json.dumps({k:v for k,v in selection.items() if k!='frames'},indent=2), flush=True)
    print('First / last',selection['frames'][0],selection['frames'][-1],flush=True)
    print('Verified image set',check_images(selected,frozen),flush=True)
    maps=check_tiles()
    print('Verified maps',sum(len(a['rasters']) for a in maps['pinned_tiles'].values()),'rasters,',
          sum(a['tiles'] for a in maps['pinned_tiles'].values()),'tiles',flush=True)
    print(json.dumps(compare(selection,selected,current,dry=True),indent=2),flush=True)
    if (B/'acceptance.json').exists():
        print('Fresh CPU check',gate()['pass'])
    else:
        print('Fresh CPU benchmark pending. --start requires a current successful receipt.')
    print('Plan only. No model construction, query inference, feature extraction, or training.')
    print(json.dumps(COMMANDS,indent=2))

if __name__=='__main__':
    main()
