"""Single-use, offline development remeasurement and model audit. No submission or release."""
import datetime as dt, hashlib, json, os, sys, subprocess as sp, traceback, time
from pathlib import Path
os.umask(0o077)
F=Path(__file__).resolve().parent
R=F.parents[2]
D=F/'development'
C=F/'reference/build/p3/clean'
python=C/'env/bin/python'
def sha(p):
    with p.open('rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def ok(test,msg):
    if not test:raise RuntimeError(msg)
def time_now():return dt.datetime.now(dt.timezone.utc).isoformat()
def status(**data):
    state.update(updated_utc=time_now(),**data)
    p=F/'workflow.tmp'
    p.write_text(json.dumps(state,indent=2)+'\n')
    os.replace(p,F/'workflow.json')
    print(state['updated_utc'],state['status'],state['stage'],flush=True)
def pins():
    return {p:sha(F/p) for p in ('development/fresh.py','refit.py','reconcile.py','workflow.py','benchmark/acceptance.json','replay.py')}
def check():
    ok(read(F/'benchmark/acceptance.json')['pass'] is True,'Missing repeatability')
    ok(sha(D/'fresh.py')=='ecf435bdda5e275d0d73ad5eaad969f9e98800f2ce37e13bac5bec315e1fbe7a','Changed launch script')
    ok('Fresh CPU check True' in (F/'development-plan.log').read_text(),'Missing reviewed plan')
    ok('v5 baseline and comparison validation passed' in (F/'refit-check2.log').read_text(),'Missing validator check')
    ok(read(F/'status.json')['status'] in ('running','verified'),'Check replay')
    ok(sp.check_output(['git','rev-parse','HEAD'],text=True,cwd=R).strip()=='3c8995a407da0cb734ac59f854f5e9cdcbb0aec8','Changed checkout')
    ok(not sp.check_output(['git','status','--porcelain'],cwd=R),'Changed checkout')
    for p in ['started.once','frames.json','labels_real','features_real','status.json','v4','v5','comparison.json','reconciliation.json','STOP']:
        ok(not os.path.lexists(D/p),'Existing development output '+p)
    for p in ['workflow.once','workflow.json']:
        ok(not os.path.lexists(F/p),'Single-use job already started')
def execute(stage,script,mode):
    ok(pins()==state['pins'],'Workflow identity changed')
    ok(not (D/'STOP').exists(),'Manual stop')
    status(stage=stage)
    sp.run([python,'-IB',F/script,mode],check=True,cwd=R,stdin=sp.DEVNULL)
    ok(pins()==state['pins'],'Workflow files changed during execution')
if __name__=='__main__':
    check()
    if sys.argv[1:]==['start']:
        with (F/'workflow.log').open('xb') as log:
            p=sp.Popen(['/usr/bin/caffeinate','-i',python,'-IB',F/'workflow.py','run'],cwd=R,
                 stdin=sp.DEVNULL,stdout=log,stderr=sp.STDOUT,close_fds=True,start_new_session=True)
        print('Mac process',p.pid,flush=True)
        for n in range(15):
            time.sleep(1)
            if p.poll()!=None:raise SystemExit((F/'workflow.log').read_text()[-500:])
            if (D/'status.json').exists():
                print((D/'status.json').read_text());break
        sys.exit()
    ok(sys.argv[1:]==['run'] and Path(sys.prefix)==C/'env','Use start with the locked interpreter')
    with (F/'workflow.once').open('x') as fp:fp.write(str(os.getpid())+'\n')
    state=dict(started_utc=time_now(),pid=os.getpid(),status='running',stage='start',pins=pins(),publication='Held for analysis, independent review and author approval')
    try:
        execute('matching and feature extraction','development/fresh.py','--start')
        d=read(D/'status.json')
        ok(d['status']=='verified' and d['phase']=='complete' and d['comparison_sha256']==sha(D/'comparison.json'),'Development not verified')
        status(development_comparison=d['comparison'],changed_attempts=d['changed_attempts'])
        execute('v4','refit.py','v4')
        execute('v5','refit.py','v5')
        execute('reconcile','reconcile.py','--verify')
        rec=read(D/'reconciliation.json')
        ok(rec['status']=='verified' and rec['headline_attempts']==58995,'Reconciliation incomplete')
        for name,expected in rec['input_sha256'].items():ok(sha(R/name)==expected,'Reconciliation hash mismatch')
        ok(d==read(D/'status.json') and sha(D/'comparison.json')==d['comparison_sha256'],'Changed image receipt')
        development=read(D/'comparison.json')
        ok(sha(D/'mismatches.csv')==development['mismatch_file_sha256'],'Changed mismatch file')
        for name,expected in development['generated_sha256'].items():ok(sha(D/name)==expected,'Changed image output '+name)
        fits={}
        for v,report in [('v4','quarantine_summary.json'),('v5','rq12_v5_summary.json')]:
            receipt=read(D/v/'comparison.json')
            ok(receipt['development_comparison_sha256']==d['comparison_sha256'],'Unrelated fit')
            ok(sha(D/v/'reports'/report)==receipt['summary_sha256'],'Changed summary')
            ok(sha(D/v/'predictors/run_manifest.json')==receipt['manifest_sha256'],'Changed manifest')
            for name,row in receipt['tables'].items():
                ok(sha(D/v/'predictors'/name)==row['sha256'],'Changed predictions or metrics')
            fits[v]=receipt['all_table_values_match']

        replay=read(F/'status.json')
        ok(replay['status']=='verified' and replay['jobs_complete']==45 and sha(C/'reproduction.json')==replay['receipt_sha256'],'Replay needs review')
        ok(sha(C/'reproduction.csv')==read(C/'reproduction.json')['comparison_sha256'],'Replay comparison registry changed')
        exact=d['comparison']=='agreement' and all(fits.values())
        status(stage='analysis complete',status='matched' if exact else 'review differences',completed_utc=time_now(),
               fits_match=fits,analysis_matches=exact,receipts={n:sha(F/n) for n in ['status.json','development/comparison.json',
                'development/v4/comparison.json','development/v5/comparison.json','development/reconciliation.json']})
    except BaseException as exc:
        status(status='failed',error=repr(exc),stopped_utc=time_now())
        traceback.print_exc();raise
