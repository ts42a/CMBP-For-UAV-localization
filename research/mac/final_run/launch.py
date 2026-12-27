"""Submit one local run with no scheduled restart. Keep logs on the controlled SSD."""
import os,subprocess as sp,sys,time,json
from pathlib import Path
os.umask(0o077)
d=Path(__file__).resolve().parent
if (d/'started.once').exists() or (d/'status.json').exists() or (d/'reference/build/p3/clean/logs').exists():
    raise SystemExit('Run already attempted, refusing a second writer')
with (d/'run.log').open('ab') as log, (d/'errors.log').open('ab') as err:
    p=sp.Popen(['/usr/bin/caffeinate','-i',d/'reference/build/p3/clean/env/bin/python','-IB',d/'replay.py','start'],stdin=sp.DEVNULL,stdout=log,stderr=err,cwd=d,start_new_session=True,close_fds=True)
print('Submitted as',p.pid,flush=True)
for _ in range(24):
    time.sleep(0.5)
    if p.poll() is not None:raise SystemExit(f'Stopped with {p.returncode}')
    f=d/'status.json'
    if f.exists() and json.loads(f.read_text())['phase']!='preflight':
        print(f.read_text(),flush=True);break
else:raise SystemExit('Check process and logs')
