"""Isolated retrospective development fits. Never read raw Swiss data or publish files."""
import os,sys,shutil,subprocess as sp,csv,json,hashlib,datetime as dt
from pathlib import Path
os.umask(0o077)
F=Path(__file__).resolve().parent
R=F.parents[2]
D=F/'development'
V=D/'features_real'
C=F/'reference/build/p3/clean'
W=D/'fit_source'
target=R/'build/p0/diagnostics/quarantine'
old={'v4':R/'build/p0/quarantine/predictions','v5':target/'predictors'}
summaries={'v4':R/'build/p0/reports/quarantine_summary.json','v5':target/'reports/rq12_v5_summary.json'}
files=['scripts/predictor/evaluate_predictors.py','scripts/predictor/runtime_config.py',
       'scripts/localization/integrity.py','scripts/localization/frame_exclusions.py',
       'configs/splits_v1.json','configs/runtime_settings_v1.json','configs/legacy_artifacts_v1.json',
       'results/stage8/pilot_v3/predictions.csv']+['configs/predictor_protocol_'+v+'.yaml' for v in ['v3','v4','v5']]
context=['datasets/manifests/frame_agl.csv','datasets/manifests/frame_quality.csv']
def read(p):return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(p,data):
    t=p.with_suffix('.partial')
    t.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n');os.replace(t,p)
def ok(test,msg):
    if not test:raise ValueError(str(msg))
def stamp():return dt.datetime.now(dt.timezone.utc).isoformat()
def registered(p):
    name=str(p.relative_to(R))
    ok(sha(p)==registry[name],p)
    return p
def setup(create=False):
    if create:W.mkdir()
    for name in files+context:
        p=registered(target/name) if name in context else R/name
        if name in files:ok(sha(p)==sha(F/'reference'/name),name)
        q=W/name
        if create:
            q.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(p,q)
        ok(sha(p)==sha(q),name)
    for v,base in old.items():
        registered(summaries[v])
        for name in outputs(v)+['run_manifest.json']:registered(base/name)
def outputs(v):
    return ['predictions.csv','metrics_per_fold.csv','metrics_per_fold_all_frames.csv']+(['metrics_per_fold_quality_excluded.csv'] if v=='v5' else [])
def compare(v,folder,summary,features):
    import pandas as pd
    import numpy as np
    oldman=read(registered(old[v]/'run_manifest.json'))
    man=read(folder/'run_manifest.json')
    for k in ('protocol_path','protocol_sha256','splits_sha256','runtime_settings_sha256','frame_quality_sha256','agl_sha256'):
        ok(man[k]==oldman[k],k)
    for k,n in [('features_csv_sha256','features.csv'),('embeddings_npz_sha256','embeddings.npz'),('feature_manifest_sha256','run_manifest.json')]:
        ok(man[k]==sha(features/n),k)
    if folder!=old[v]:
        ok(Path(man['features_dir'])==features,'wrong source')
        ok(man['git_commit']=='3c8995a407da0cb734ac59f854f5e9cdcbb0aec8' and man['git_dirty_scripts_or_configs'] is False,'git')
    s=read(summary)
    control=s['leakage_control_auroc']
    ok(control['pass'] is True and control['permutations']==20 and len(control['per_fold_mean'])==7,control)
    ok(s['protocol_sha256']==man['protocol_sha256'],'Summary protocol')
    out={'summary_sha256':sha(summary),'manifest_sha256':sha(folder/'run_manifest.json'),'leakage_control':control,'tables':{}}
    for name in outputs(v):
        pred=name=='predictions.csv'
        keys=['region','filename','radius_m','offset_k','model'] if pred else ['fold','model','variant']
        numerical=['p_raw','p_cal_v1','p_cal_fe','fe_slope','fe_intercept'] if pred else ['prevalence','auroc','pr_auc','brier','log_loss','ece']
        def table(p):
            x=pd.read_csv(p,dtype=str,na_filter=False)
            if pred:
                ok(len(x)==(239472 if v=='v4' else 359208) and (x.fold==x.group_7).all(),name)
                ok((x.protocol_sha256==man['protocol_sha256']).all(),name)
                ok((x.groupby('model').size()==59868).all() and set(x.in_headline)=={'True','False'} and
                   (x.groupby('model').in_headline.apply(lambda a: (a=='True').sum())==58995).all(),name)
            ok(x.fold.nunique()==7,name)
            result=x.set_index(keys).sort_index()
            ok(result.index.is_unique,name+' duplicate keys')
            return result
        ref=table(registered(old[v]/name)); got=table(folder/name)
        ok(ref.index.equals(got.index) and ref.columns.equals(got.columns),name+' keys')
        changes={};delta={}
        for c in ref.columns:
            a,b=ref[c],got[c]
            if c in numerical:
                for arr in (a,b):
                    ok(np.isfinite(arr[arr!=''].to_numpy(dtype=float)).all(),name+' nonfinite '+c)
                pairs=(a!='')&(b!='')
                diff=np.abs(a[pairs].to_numpy(dtype=float)-b[pairs].to_numpy(dtype=float))
                changes[c]=int((diff!=0).sum()+((a=='')!=(b=='')).sum())
                delta[c]=float(diff.max(initial=0))
            else:changes[c]=int((a!=b).sum())
        out['tables'][name]=dict(rows=len(ref),changed=changes,max_abs_change_on_paired_values=delta,
                            byte_identical=sha(folder/name)==sha(old[v]/name),sha256=sha(folder/name))
    out['all_table_values_match']=all(not any(row['changed'].values()) for row in out['tables'].values())
    return out
def fresh_inputs():
    state=read(D/'status.json')
    ok(state['status']=='verified' and state['phase']=='complete' and state['attempts_done']==59868 and
       state['frames_done']==6652 and state['comparison_sha256']==sha(D/'comparison.json'),'Development incomplete')
    proof=read(D/'comparison.json')
    ok(proof['result'] in ('agreement','differences') and proof['keys_checked']==proof['prior_centers_verified']==59868
       and proof['prior_mismatches']==0 and proof['mismatch_file_sha256']==sha(D/'mismatches.csv'),'Invalid remeasurement receipt')
    for name in ('features_real/features.csv','features_real/embeddings.npz','features_real/run_manifest.json','labels_real/outcomes.csv','labels_real/run_manifest.json','frames.json','run_plan.json','env.json','backend_validation.json'):
        ok(sha(D/name)==proof['generated_sha256'][name],name)
    return sha(D/'comparison.json')
def fit(v):
    source=fresh_inputs()
    setup()
    dst=D/v
    dst.mkdir()
    name='quarantine' if v=='v4' else 'rq12_v5'
    n=6 if v=='v4' else 4
    env={k:v for k,v in os.environ.items() if k not in ['PYTHONPATH','PYTHONHOME','CMBL_ROOT']}
    env.update(PYTHONUNBUFFERED='1',MPLCONFIGDIR=str(dst/'mpl'),GIT_OPTIONAL_LOCKS='0')
    for var in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):env[var]=str(n)
    cmd=[sys.executable,'-B','scripts/predictor/evaluate_predictors.py','--protocol','configs/predictor_protocol_'+v+'.yaml',
         '--features',str(V),'--out',str(dst/'predictors'),'--reports-dir',str(dst/'reports'),'--figures-dir',str(dst/'figures'),'--name',name]
    save(dst/'launch.json',dict(utc=stamp(),cmd=cmd,threads=n,inputs={p:sha(W/p) for p in files+context},features=sha(V/'run_manifest.json')))
    with (dst/'run.log').open('xb') as log:
        sp.run(cmd,cwd=W,env=env,stdout=log,stderr=sp.STDOUT,check=True)
    setup()
    ok(source==fresh_inputs(),'Changed producer')
    results=compare(v,dst/'predictors',dst/'reports'/(name+'_summary.json'),V)
    results['development_comparison_sha256']=source
    save(dst/'comparison.json',results)
    print(stamp(),v,'all table values match:',results['all_table_values_match'],flush=True)
if __name__=='__main__':
    ok(Path(sys.prefix)==C/'env','Unexpected interpreter')
    path=R/'reports/p3/reproduction.csv'
    ok(sha(path)==read(R/'reports/p3/reproduction.json')['comparison_sha256'],'registry')
    with path.open() as f:registry={r['project_file']:r['archived_sha256'] for r in csv.DictReader(f)}
    if sys.argv[1:]==['check']:
        setup(not W.exists())
        sp.run([sys.executable,'-B','scripts/predictor/evaluate_predictors.py','--help'],cwd=W,check=True,stdout=sp.DEVNULL)
        for v in old:
            demo=compare(v,old[v],summaries[v],R/'build/p0/quarantine')
            ok(demo['all_table_values_match'],v)
            print(v,'baseline and comparison validation passed,',demo['tables']['predictions.csv']['rows'],'rows')
        print('No training started in this check.')
    elif sys.argv[1:] in [['v4'],['v5']]:
        ok((D/'comparison.json').is_file() and (V/'run_manifest.json').is_file(),'Missing fresh input checks')
        fit(sys.argv[1])
    else:raise SystemExit('use check or v4 or v5')
