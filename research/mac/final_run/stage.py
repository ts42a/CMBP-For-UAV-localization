"""Stage only the approved frozen inputs and source in a new private reference tree."""
import csv,json,hashlib,os,subprocess as sp,sys,shutil,importlib.util
from pathlib import Path
os.umask(0o077)
D=Path(__file__).resolve().parent
R=D.parents[2]
P=D/'reference'
C=P/'build/p3/clean'
assert Path.cwd().resolve()==R and not (C/'src').exists()
assert sys.flags.isolated and __debug__
full='e4b34f5eab4acdcfe543a0f562c120b8a93f3a0e'
head=sp.check_output(['git','rev-parse','HEAD'],text=True).strip()
assert head=='3c8995a407da0cb734ac59f854f5e9cdcbb0aec8'
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads((R/p).read_bytes())
def relative(f):
    assert not Path(f).is_absolute() and '..' not in Path(f).parts
    tgt=P/f
    assert tgt.resolve()==tgt
    tgt.parent.mkdir(exist_ok=True,parents=True)
    return tgt
def cp(f,h):
    tgt=relative(f)
    src=R/f
    assert src.resolve()==src and sha(src)==h,f
    if not tgt.exists():
        shutil.copyfile(src,tgt)
    assert sha(tgt)==h and not tgt.samefile(src),f
record=read('reports/p3/reproduction.json')
source=read('reports/p3/reproduction.source.json')
frozen=read('build/p3/clean/frozen.json')
for kind,loc,group in [('source','reports/p3/reproduction.source.json',source),('frozen','build/p3/clean/frozen.json',frozen)]:
    assert sha(R/loc)==record[kind]['manifest_sha256'] and len(group)==record[kind]['count']
code={**source,**{k:v for k,v in record['additional_inputs'].items() if not k.startswith('build/')}}
proc=sp.Popen(['git','cat-file','--batch'],stdin=sp.PIPE,stdout=sp.PIPE)
for path,h in code.items():
    proc.stdin.write(f'{full}:{path}\n'.encode())
    proc.stdin.flush()
    info=proc.stdout.readline().split()
    assert info[1]==b'blob',path
    data=proc.stdout.read(int(info[2]))
    assert proc.stdout.read(1)==b'\n'
    assert hashlib.sha256(data).hexdigest()==h,path
    p=relative(path)
    if not p.exists():p.write_bytes(data)
    assert sha(p)==h,path
proc.stdin.close()
assert proc.wait()==0
print('Verified Git sources and additional project files',len(code),flush=True)
for path,h in frozen.items():cp(path,h)
print('Frozen input copies',len(frozen),flush=True)
with open('reports/p3/reproduction.csv') as f:rows=list(csv.DictReader(f))
assert len(rows)==len(set(r['project_file'] for r in rows))==180
for row in rows:cp(row['project_file'],row['archived_sha256'])
cp('build/p3/cohorts.coverage.csv',record['additional_inputs']['build/p3/cohorts.coverage.csv'])
cp('build/p3/cohorts.inputs.sha256',read('reports/p3/cohorts.receipt.json')['private_input_list_sha256'])
for n in ['reports/p3/reproduction.csv','reports/p3/reproduction.json','reports/p3/reproduction.source.json']:
    cp(n,sha(R/n))
print('Originals for 180 comparisons bound to prior receipt',flush=True)
raw='datasets/raw/UAV_VisLoc_dataset'
oldraw=R/raw
assert {s.name for s in oldraw.iterdir() if s.is_dir()}=={f'{i:02d}' for i in range(1,12)}
assert not any(p.is_symlink() for p in oldraw.rglob('*'))
if not (P/raw).exists():
    sp.run(['cp','-cR',oldraw,relative(raw)],check=True)
assert not (P/raw).is_symlink()
relpaths=['datasets/raw/p0_holdout/updated_v1.1.zip']
for r in ('10','06','11'):
    b=Path('build/p2/metric')/r
    relpaths.extend([str(b/h) for h in ('complete.json','input.json','maps.json','run.json','frames')])
    relpaths.extend(sorted(str(t.relative_to(R)) for t in (R/b).glob('*.npy')))
assert relpaths==read('build/p3/clean/snapshot.json')['linked']
for rel in relpaths:
    src=(R/rel).resolve(strict=True)
    assert src==R/rel
    if not (P/rel).exists():relative(rel).symlink_to(src)
    assert (P/rel).is_symlink() and (P/rel).resolve(strict=True)==src
print('Approved development copy and read-only links',len(relpaths),flush=True)
spec=importlib.util.spec_from_file_location('stage',P/'scripts/p3/reproduce.py')
drv=importlib.util.module_from_spec(spec);spec.loader.exec_module(drv)
for scope,patterns,expected in [('source',drv.SOURCE,source),('frozen',drv.INPUT,frozen)]:
    actual={str(n) for n in drv.inputs(patterns)}
    assert actual==set(expected),(scope,actual.symmetric_difference(expected))
assert set(map(str,drv.targets()))=={r['project_file'] for r in rows}
(D/'reference.json').write_text(json.dumps({'main':head,'full':full,'sources':len(code),'frozen':len(frozen),'comparisons':len(rows),'links':len(relpaths),'inventory':{k:record[k] for k in ('source','frozen')}},indent=2)+'\n')
print('Reference ready',flush=True)

