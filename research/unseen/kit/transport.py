"""Transport-only retry for stalled USGS exports. Do not concatenate partial responses."""
import tempfile, subprocess
from concurrent.futures import ThreadPoolExecutor
import maps,retry,sys,time
from maps import SITES, STORE

def retrieve(url):
    with tempfile.TemporaryDirectory() as d:
        f=maps.Path(d)/'response'
        subprocess.run(['curl','-fsSL','--max-time','300','--retry','1','-o',str(f),url],check=True)
        return f.read_bytes()
maps.fetch=retry.fetch=retrieve
def missing():
    return [(s,i,j) for i in (1,2,0,3) for j in (1,2,0,3) for s in SITES if not (STORE/f'{s}.map.{i}{j}.jpg').exists()]
def get(j):
    try:maps.get(j)
    except Exception:retry.again(j)
if __name__=='__main__':
    for r in range(4):
        todo=missing()
        if not todo:break
        if r==0 and '--resume' in sys.argv:todo=todo[:9]
        print('Round',r,'tiles',todo,flush=True)
        with ThreadPoolExecutor(4) as pool:list(pool.map(retry.again if r%2==0 else get,todo))
    if missing():raise SystemExit('missing maps')
