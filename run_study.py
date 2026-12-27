#!/usr/bin/env python3
"""Mac CPU study launcher. RQ1/RQ2 by default; opt into H1 and/or H4."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import signal
import subprocess
import sys

ROOT=Path(__file__).resolve().parent
REGIONS=('01','02','03','04','05','06','08','09','10','11')


def resolve_backend(mode, requested='auto', system=None, machine=None):
    if mode=='local':
        if requested!='auto':raise ValueError('--backend applies to Full mode only')
        return 'cpu'
    if requested not in ('auto','mac-cpu'):raise ValueError('Only Mac CPU full execution is supported')
    if (system or platform.system())!='Darwin' or (machine or platform.machine())!='arm64':
        raise ValueError('Mac CPU Full mode requires Apple Silicon macOS')
    return 'mac-cpu'


def stop_stage(process):
    """Stop the complete replay process tree so checkpoint resume has one writer."""
    if os.name=='nt':
        subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'],capture_output=True)
    else:
        try:os.killpg(process.pid,signal.SIGTERM)
        except ProcessLookupError:pass
    try:process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        if os.name!='nt':
            try:os.killpg(process.pid,signal.SIGKILL)
            except ProcessLookupError:pass
        else:process.kill()
        process.wait()

def acquire_lock(folder):
    """OS-held lock releases automatically if the runner crashes; prevents duplicate writers."""
    import atexit
    handle=(Path(folder)/'runner.lock').open('a+b')
    if handle.tell()==0:handle.write(b'0');handle.flush()
    handle.seek(0)
    try:
        if os.name=='nt':
            import msvcrt
            msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
    except OSError:
        handle.close();raise RuntimeError('This run folder already has an active runner')
    atexit.register(handle.close)
    return handle

def select_frames(rows,percent,seed):
    """Proportional allocation with deterministic contiguous blocks for valid route replay."""
    if not math.isfinite(percent) or not 0<percent<=100:raise ValueError('Data percentage must be >0 and <=100')
    groups={r:sorted([x for x in rows if x['region_folder']==r],key=lambda x:int(x['num'])) for r in REGIONS}
    if any(not v for v in groups.values()):raise ValueError('All ten eligible regions are required')
    total=sum(map(len,groups.values()));target=round(total*percent/100)
    if target<2*len(groups):raise ValueError('Choose enough data for at least two frames per region')
    raw={r:len(v)*target/total for r,v in groups.items()}
    counts={r:max(2,math.floor(q)) for r,q in raw.items()}
    while sum(counts.values())>target:
        eligible=[r for r in groups if counts[r]>2]
        if not eligible:raise ValueError('Sample too small')
        r=max(eligible,key=lambda r:counts[r]-raw[r]);counts[r]-=1
    while sum(counts.values())<target:
        r=max((r for r in groups if counts[r]<len(groups[r])),key=lambda r:raw[r]-counts[r]);counts[r]+=1
    frames=[]
    for r,data in groups.items():
        available=len(data)-counts[r]+1
        start=int.from_bytes(hashlib.sha256(f'{seed}|{r}|local-block'.encode()).digest()[:8],'little')%available
        frames.extend({'region':r,'filename':x['filename'],'num':int(x['num'])} for x in data[start:start+counts[r]])
    return {'schema_version':'local_frame_selection_v1','seed':seed,'requested_percent':percent,
        'actual_percent':100*len(frames)/total,'eligible_frames':total,'selected_frames':len(frames),
        'selection':'proportional contiguous blocks per region; local diagnostic, not a random-frame geographic estimate',
        'per_region':counts,'frames':frames}


def stage_order(include_h1=False, include_h4=False):
    names=['preflight','labels_real','features_real','predictors','paired','noise_bound','outcome_summary','rq12_report']
    if include_h1:names+=['labels_synthetic','features_synthetic','h1']
    if include_h4:names+=['replay','fidelity']
    return names


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--mode',choices=['local','full'],default='full')
    ap.add_argument('--backend',choices=['auto','mac-cpu'],default='auto')
    ap.add_argument('--threads',type=int,default=6)
    ap.add_argument('--percent',type=float)
    ap.add_argument('--seed',type=int,default=20261014)
    ap.add_argument('--include-h1',action='store_true',help='Also run synthetic supervision after RQ1/RQ2')
    ap.add_argument('--include-h4',action='store_true',help='Also run the unchanged historical live replay design; not current paper evidence')
    ap.add_argument('--inputs',default='results/full/mac_cpu_run_100pct_seed20261014',help='Read-only frozen real run for Full mode')
    ap.add_argument('--run-dir')
    ap.add_argument('--mac-benchmark-dir',default='build/mac_cpu_validation_rq12',help='Fresh current-source validation for optional inference')
    ap.add_argument('--plan-only',action='store_true');ap.add_argument('--status',action='store_true');ap.add_argument('--stop',action='store_true')
    args=ap.parse_args()
    suffix=('','_h1')[args.include_h1]+('','_h4')[args.include_h4]
    out=(ROOT/(args.run_dir or f'results/analysis/{args.mode}_rq12{suffix}_seed{args.seed}')).resolve()
    if not out.is_relative_to(ROOT/'results'):ap.error('Run directory must be under results/')
    if args.stop and out.is_relative_to(ROOT / 'results/full'):
        ap.error('Frozen full runs are read-only')
    if args.status or args.stop:
        if not (out/'status.json').is_file():ap.error('No saved run status at '+str(out))
        if args.stop:(out/'STOP').write_text(datetime.now(timezone.utc).isoformat());print('Stop requested; allow up to 30 seconds.')
        print((out/'status.json').read_text());return 0
    if not out.is_relative_to(ROOT/'results/analysis'):ap.error('New analysis outputs must be under results/analysis/; frozen full runs are read-only')
    if not 1<=args.threads<=max(1,os.cpu_count() or 1):ap.error('Invalid thread count')
    if args.percent is not None and not 0 < args.percent <= 100:
        ap.error('Data percentage must be >0 and <=100')
    backend=resolve_backend(args.mode,args.backend)
    if args.mode=='full' and args.percent not in (None,100):ap.error('Full uses 100% of the frozen real run')
    sys.path[:0]=[str(ROOT/'scripts/localization'),str(ROOT/'scripts/protocol')]
    from integrity import atomic_json,digest,sha256,read_csv,source_identity,validate_outcomes
    from importlib.metadata import version
    source_run=(ROOT/args.inputs).resolve()
    if args.mode=='full':
        from paper.frozen_inputs import validate
        evidence=validate(source_run)
        old_plan=json.loads((source_run/'run_plan.json').read_text())['identity']
        if args.threads!=old_plan['threads']:ap.error('Use the frozen six-thread execution setting')
        if any(version(k)!=v for k,v in old_plan['packages'].items()):ap.error('Frozen analysis package versions changed')
        selection=json.loads((source_run/'frames.json').read_text())
        real_labels=source_run/'labels_real';real_features=source_run/'features_real'
    else:
        selection=select_frames(read_csv(ROOT/'datasets/manifests/manifest.csv'),8 if args.percent is None else args.percent,args.seed)
        evidence={'scope':'local exploratory sample'};real_labels=out/'labels_real';real_features=out/'features_real'
    validation=None
    if args.mode=='full' and (args.include_h1 or args.include_h4):
        from mac_cpu_gate import check
        validation=check(ROOT/args.mac_benchmark_dir,args.threads)
        if not validation['pass']:ap.error('Optional inference needs a fresh Mac benchmark: '+validation.get('blocker','unknown'))
        for name,h in old_plan['query_images_sha256'].items():
            region,filename=name.split('/')
            if sha256(ROOT/'datasets/raw/UAV_VisLoc_dataset'/region/'drone'/filename)!=h:ap.error('Frozen query image changed: '+name)
    scope={'rq12':True,'h1':args.include_h1,'h4':args.include_h4}
    identity={'mode':args.mode,'scope':scope,'backend':backend,'threads':args.threads,
              'selection_sha256':digest(selection),'source_sha256':source_identity(ROOT),'launcher_sha256':sha256(Path(__file__)),
              'paper_sources':{p.name:sha256(p) for p in sorted((ROOT/'paper').glob('*.py'))},
              'evidence':evidence,'python':platform.python_version(),
              'packages':{k:version(k) for k in ('torch','numpy','scikit-learn','opencv-python')},
              'configs':{p.name:sha256(p) for p in sorted((ROOT/'configs').iterdir()) if p.is_file()}}
    if validation:identity['backend_validation_sha256']=digest({k:v for k,v in validation.items() if k!='checked_utc'})
    print(f"Scope: RQ1/RQ2{'; H1' if args.include_h1 else ''}{'; historical H4' if args.include_h4 else ''}; {selection['selected_frames']} frames")
    print('Stages:', ' -> '.join(stage_order(args.include_h1,args.include_h4)))
    print('Read-only real inputs:',real_features if args.mode=='full' else 'new local sample')
    print('Output:',out)
    if args.include_h4:print('H4 design unchanged; requested future amendments/optimizations are not applied. No H4 paper claim is implied.')
    if args.plan_only:return 0
    out.mkdir(parents=True,exist_ok=True);lock=acquire_lock(out)
    try:
        plan=out/'run_plan.json'
        if plan.exists() and json.loads(plan.read_text())['identity']!=identity:raise ValueError('Analysis identity changed; select a new --run-dir')
        atomic_json(plan,{'identity':identity,'scope':scope})
        atomic_json(out/'frames.json',selection)
        if validation:atomic_json(out/'backend_validation.json',validation)
        (out/'STOP').unlink(missing_ok=True)
        (out/'logs').mkdir(exist_ok=True);(out/'reports').mkdir(exist_ok=True)
        status_path=out/'status.json'
        status=json.loads(status_path.read_text()) if status_path.exists() else {'stages':{},'identity_sha256':digest(identity)}
        env=dict(os.environ,PYTHONUNBUFFERED='1',CUDA_VISIBLE_DEVICES='',CMBL_EXECUTION_BACKEND=backend)
        for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):env[name]=str(args.threads)
        py=sys.executable
        def stage(name,command,outputs):
            outputs=list(map(Path,outputs))
            if (out/'STOP').exists():raise KeyboardInterrupt
            prior=status['stages'].get(name,{})
            if prior.get('state')=='complete' and all(p.is_file() for p in outputs) and prior.get('outputs')=={str(p):sha256(p) for p in outputs}:
                print(name+': completed outputs verified',flush=True);return
            log=out/'logs'/f'{name}.log'
            status.update(state='running',current_stage=name,pid=os.getpid(),updated_utc=datetime.now(timezone.utc).isoformat())
            status['stages'][name]={'state':'running','command':command,'log':str(log)};atomic_json(status_path,status)
            print(f'[{name}] {log}',flush=True)
            with log.open('a') as stream:
                process=subprocess.Popen(command,cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT,start_new_session=os.name!='nt')
                try:
                    while True:
                        try:code=process.wait(timeout=30);break
                        except subprocess.TimeoutExpired:
                            if (out/'STOP').exists():raise KeyboardInterrupt
                            print(f'[{name}] running',flush=True)
                except KeyboardInterrupt:
                    stop_stage(process);status.update(state='interrupted');status['stages'][name]['state']='interrupted';atomic_json(status_path,status);raise
            if code or not all(p.is_file() for p in outputs):
                status['state']='failed';status['stages'][name].update(state='failed',exit_code=code);atomic_json(status_path,status)
                raise RuntimeError(f'{name} failed; inspect {log}')
            status['stages'][name].update(state='complete',outputs={str(p):sha256(p) for p in outputs});atomic_json(status_path,status)
        stage('preflight',[py,'scripts/protocol/verify.py','--only','env,frozen_config,splits,workflow'],[ROOT/'build/verify/last_verify.json'])
        if args.mode=='local':
            stage('labels_real',[py,'scripts/label_windowed.py','--set','full','--frames-json',str(out/'frames.json'),'--out',str(real_labels),'--resume'],[real_labels/'outcomes.csv',real_labels/'run_manifest.json'])
            stage('features_real',[py,'scripts/predictor/map_features.py','--outcomes',str(real_labels/'outcomes.csv'),'--out',str(real_features),'--fig-name',str(out/'figures/real')],[real_features/'features.csv',real_features/'embeddings.npz',real_features/'run_manifest.json'])
        else:
            for name,folder,files in [('labels_real',real_labels,['outcomes.csv','run_manifest.json']),('features_real',real_features,['features.csv','embeddings.npz','run_manifest.json'])]:
                status['stages'][name]={'state':'complete','reuse':'read-only frozen artifact','outputs':{str(folder/f):sha256(folder/f) for f in files}}
            atomic_json(status_path,status)
        labels=read_csv(real_labels/'outcomes.csv')
        expected={(r['region'],r['filename'],'prior',str(rad),str(k)) for r in selection['frames'] for rad in (100,300,1000) for k in range(3)}
        if validate_outcomes(labels)!=expected:raise ValueError('Real attempt grid differs from selection')
        pred=out/'predictors';reports=out/'reports'
        stage('predictors',[py,'scripts/predictor/evaluate_predictors.py','--protocol','configs/predictor_protocol_v5.yaml','--features',str(real_features),'--out',str(pred),'--name','rq12_v5','--reports-dir',str(reports),'--figures-dir',str(out/'figures')],[pred/'predictions.csv',pred/'metrics_per_fold.csv',reports/'rq12_v5_summary.json'])
        stage('paired',[py,'scripts/predictor/paired_contrasts.py',str(pred/'metrics_per_fold.csv'),'--out',str(reports/'paired.json')],[reports/'paired.json'])
        stage('noise_bound',[py,'scripts/predictor/label_noise_bound.py','--features',str(real_features),'--outcomes',str(real_labels/'outcomes.csv'),'--out',str(out/'noise_bound'),'--name','rq12_v5','--reports-dir',str(reports)],[reports/'rq12_v5_label_noise_bound.json'])
        stage('outcome_summary',[py,'scripts/analysis/summarize_windowed.py',str(real_labels),'--name',str(reports/'outcomes'),'--no-gallery'],[reports/'outcomes_summary.json'])
        stage('rq12_report',[py,'scripts/protocol/rq12_report.py',str(out)],[reports/'rq12_completion.json'])
        if args.include_h1:
            syn=out/'labels_synthetic';features=out/'features_synthetic'
            stage('labels_synthetic',[py,'scripts/label_windowed.py','--set','full','--frames-json',str(out/'frames.json'),'--query-source','synthetic','--out',str(syn),'--resume'],[syn/'outcomes.csv',syn/'run_manifest.json'])
            stage('features_synthetic',[py,'scripts/predictor/relabel_features.py','--real-features',str(real_features),'--synthetic-outcomes',str(syn/'outcomes.csv'),'--out',str(features)],[features/'features.csv',features/'embeddings.npz',features/'run_manifest.json'])
            stage('h1',[py,'scripts/h1/evaluate_h1.py','--real',str(real_features),'--synthetic',str(features),'--out',str(out/'h1')],[out/'h1/summary.json'])
        if args.include_h4:
            stage('replay',[py,'scripts/protocol/run_replay.py','--frames',str(out/'frames.json'),'--features',str(real_features),'--out',str(out/'replay'),'--stress',*(['--all-cells'] if args.mode=='full' else [])],[out/'replay/summary.json'])
            stage('fidelity',[py,'scripts/protocol/replay_fidelity.py','--replay',str(out/'replay'),'--frames',str(out/'frames.json'),'--labels',str(real_labels/'outcomes.csv'),'--out',str(reports/'fidelity.json')],[reports/'fidelity.json'])
        status.update(state='complete',current_stage=None,updated_utc=datetime.now(timezone.utc).isoformat());status.pop('pid',None);atomic_json(status_path,status)
        print('Requested computation complete. Scientific conclusions remain subject to the recorded decisions and limitations.')
    finally:lock.close()
    return 0


if __name__=='__main__':
    try:raise SystemExit(main())
    except KeyboardInterrupt:print('Stopped. Rerun the identical command to resume.');raise SystemExit(130)


