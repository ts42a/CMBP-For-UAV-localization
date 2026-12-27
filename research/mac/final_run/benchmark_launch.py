"""New, single-use Mac CPU benchmark using the locked local installation."""
import os,subprocess as sp,sys,time
from pathlib import Path
os.umask(0o077)
d=Path(__file__).resolve().parent
r=d.parents[2]
if (d/'benchmark').exists() or not (d/'cleanup.json').is_file():raise SystemExit('No fresh, reviewed destination')
env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1',MPLCONFIGDIR=str(d/'bench-mpl'),CMBL_ROOT=str(r),PYTHONUNBUFFERED='1')
with (d/'benchmark.log').open('xb') as log:
    p=sp.Popen(['/usr/bin/caffeinate','-i',d/'reference/build/p3/clean/env/bin/python','-B',r/'scripts/protocol/mac_cpu_benchmark.py','--threads','6','--out',d/'benchmark'],stdin=sp.DEVNULL,stdout=log,stderr=sp.STDOUT,env=env,cwd=r,start_new_session=True,close_fds=True)
(d/'benchmark.pid').write_text(str(p.pid)+'\n')
print('Mac benchmark process',p.pid,flush=True)
time.sleep(2)
if p.poll()!=None:raise SystemExit(f'Stopped with {p.returncode}')
print((d/'benchmark.log').read_text()[-350:])
