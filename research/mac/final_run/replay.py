"""One-shot controlled replay. Use the exact Git driver in an isolated tree."""
from pathlib import Path
import hashlib, json, os, sys, csv, subprocess as sp, traceback, importlib.util, time
from datetime import datetime,timezone
os.umask(0o077)
if not sys.flags.isolated or not __debug__:raise RuntimeError('Use the locked Python with -IB')
D=Path(__file__).resolve().parent
R=D.parents[2]
P=D/'reference'
C=P/'build/p3/clean'
S=C/'src'
os.chdir(P)
for k in ('CMBL_ROOT','PYTHONPATH','PYTHONHOME','CMBL_EXECUTION_BACKEND'):
    os.environ.pop(k,None)
os.environ.update(MPLCONFIGDIR=str(C/'mpl'),GIT_CEILING_DIRECTORIES=str(C),PYTHONDONTWRITEBYTECODE='1',PROJ_NETWORK='OFF')
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(path):return json.loads(path.read_bytes())
def stamp():return datetime.now(timezone.utc).isoformat()
def save(path,val):
    tmp=path.with_suffix('.part')
    tmp.write_text(json.dumps(val,indent=2)+'\n');os.replace(tmp,path)
def table(path):
    with path.open(newline='') as f:return list(csv.DictReader(f,strict=True))
expect=read(P/'reports/p3/reproduction.json')
script=P/'scripts/p3/reproduce.py'
assert sha(script)==expect['additional_inputs']['scripts/p3/reproduce.py']=='f7b38cc6a439e62a626ebccff1201b94256a5051778a8781c81349cf6095dae4'
def driver():
    spec=importlib.util.spec_from_file_location('reproduce',script)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    return m
run=driver()
orig=driver()
orig.ROOT=R
# Three original v5 manifests name the actual SSD project by absolute path.
# Bind those comparisons to that exact original location. Neither manifest is edited.
archived=table(P/'reports/p3/reproduction.csv')
checks={row['project_file']:row for row in archived}
assert len(archived)==len(checks)==180
assert sha(P/'reports/p3/reproduction.csv')==expect['comparison_sha256']
absolute={f'build/p0/diagnostics/{b}/predictors/run_manifest.json' for b in run.BRANCHES}
standard_compare=run.compare
def compare(name,old,new):
    rec=checks[name]
    assert old==P/name and sha(old)==rec['archived_sha256']==sha(R/name),name
    if name in absolute:
        branch=Path(name).parts[-3]
        assert read(R/name)['features_dir']==str(R/'build/p0'/branch)
        assert read(new)['features_dir']==str(orig.SRC/'build/p0'/branch)
        result=orig.compare(name,R/name,new)
    else:
        result=standard_compare(name,old,new)
    assert result==rec['agreement'],name
    return result
run.compare=compare
def preflight(previous=False):
    assert run.runtime()==expect['environment']
    assert R.joinpath('reports/p3/reproduction.json').read_bytes()==P.joinpath('reports/p3/reproduction.json').read_bytes()
    assert read(D/'custody.json')['verified']
    x=run.validate_snapshot()
    for k in ('frozen','source'):assert x[k]==expect[k]
    for n,h in expect['additional_inputs'].items():assert sha(P/n)==h
    assert {str(x) for x in run.targets()}==set(checks)
    assert {str(n.relative_to(S)) for n in S.rglob('*') if n.is_symlink()}==set(read(C/'snapshot.json')['linked'])
    for n in read(C/'snapshot.json')['linked']:assert (S/n).resolve(strict=True)==R/n
    assert not (C/'logs').exists() and not (S/'build/p0/original').exists()
    assert not (S/'build/p1/evaluation').exists() and not (S/'reports/p3/tables.json').exists()
    if previous:
        # Check compatibility of the comparison code on an existing proof, without copying any old output.
        prior=R/'build/p3/clean/src'
        run.SRC=orig.SRC=prior
        for n,rec in checks.items():
            rel=Path(n)
            new=prior/rel
            if rel.parent==Path('paper/results') and not rel.name.startswith(('outcomes_','paper_v5_label_')):
                new=prior/'legacy'/rel
            assert sha(new)==rec['fresh_sha256'],n
            compare(n,P/n,new)
        run.SRC=orig.SRC=S
    return x
if sys.argv[1:]==['check']:
    print(preflight(True))
    print('Validated 180 reference comparisons and all absolute paths. No fit started.')
    sys.exit()
assert sys.argv[1:]==['start']
with (D/'started.once').open('x') as f:f.write(str(os.getpid())+'\n')
state={'run_id':D.name,'started_utc':stamp(),'pid':os.getpid(),'expected_jobs':len(expect['jobs']),'status':'running','driver_sha256':sha(script),'launcher_sha256':sha(Path(__file__)),'archived_manifest_roots_checked':sorted(absolute)}
def status(name):
    state.update(phase=name,updated_utc=stamp(),jobs_complete=sum((C/'logs'/(n+'.json')).exists() and read(C/'logs'/(n+'.json'))['exit']==0 for n in expect['jobs']))
    save(D/'status.json',state)
    print(stamp(),state['status'],name,state['jobs_complete'],flush=True)
try:
    status('preflight')
    preflight()
    assert (D/'cleanup.json').is_file()
    for action in run.STEPS[1:]:
        status(action.__name__)
        action()
    status('verify')
    receipt=read(C/'reproduction.json')
    assert receipt['comparisons']==expect['comparisons']
    assert receipt['test_counts']==expect['test_counts']
    assert set(receipt['jobs'])==set(expect['jobs']) and len(receipt['jobs'])==45
    assert receipt['additional_inputs']==expect['additional_inputs']
    assert receipt['comparison_sha256']==sha(C/'reproduction.csv')
    for row in table(C/'reproduction.csv'):
        ref=checks[row['project_file']]
        assert ref['agreement']==row['agreement'] and ref['archived_sha256']==row['archived_sha256']
    state.update(verified_comparisons=receipt['comparisons'],test_counts=receipt['test_counts'],receipt_sha256=sha(C/'reproduction.json'))
    state.update(status='verified',completed_utc=stamp())
    status('complete')
except BaseException as exc:
    state.update(status='failed',error=str(exc),stopped_utc=stamp())
    status(state.get('phase','preflight'))
    traceback.print_exc()
    raise

