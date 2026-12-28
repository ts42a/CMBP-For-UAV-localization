"""Retrieve only fixed public JPG prefixes from the OpenDroneMap repositories."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from hashlib import sha1, sha256
import subprocess
import json
from PIL import Image
from datetime import datetime
from statistics import median

BASE=Path(__file__).resolve().parent.parent
STORE=BASE/'private'
SITES={'bellus':'36f80864035e243aa443420b9be867770d7e8118',
       'caliterra':'bec3dc7296e90aacb3930eb9df8061849fbfe0d0',
       'waterbury':'0d0da970ae4d7b443cd84a47902ff73c306963e9'}
N=60

def fetch(url):
    return subprocess.check_output(['curl','-fsSL','--retry','3','--retry-delay','2','--max-time','105',url])

def jobs(site):
    path=STORE/(site+'.json')
    if not path.exists():
        path.write_bytes(fetch('https://api.github.com/repos/OpenDroneMap/odm_data_'+site+'/git/trees/'+SITES[site]+'?recursive=1'))
    obj=json.loads(path.read_bytes())
    if obj['sha']!=SITES[site] or obj['truncated']:raise ValueError('commit')
    choices=sorted((x for x in obj['tree'] if x['path'].startswith('images/') and x['path'].lower().endswith('.jpg')),key=lambda x:x['path'])
    return [(site,x) for x in choices[:N]]

def acquire(task):
    site,x=task
    name=Path(x['path']).name
    out=STORE/(site+'-'+name)
    b=out.read_bytes() if out.exists() else fetch(f"https://raw.githubusercontent.com/OpenDroneMap/odm_data_{site}/{SITES[site]}/{x['path']}")
    if len(b)!=x['size'] or sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()!=x['sha']:
        raise ValueError('Git object changed '+name)
    if not out.exists():out.write_bytes(b)
    return out

def metadata(path):
    with Image.open(path) as im:
        e=im.getexif()
        if e.get(274,1)!=1 or im.mode!='RGB':raise ValueError('orientation or color')
        g=e.get_ifd(34853)
        t=datetime.strptime(e.get_ifd(34665)[36867],'%Y:%m:%d %H:%M:%S')
        def deg(dms):return sum(float(x)/60**i for i,x in enumerate(dms))
        if g[1]!='N' or g[3]!='W':raise ValueError('outside US')
        return dict(file=path.name,sha256=sha256(path.read_bytes()).hexdigest(),time=t.isoformat(),lat=deg(g[2]),lon=-deg(g[4]),camera=e.get(272),size=im.size)

if __name__=='__main__':
    STORE.mkdir(mode=0o700,exist_ok=True)
    tasks=[x for batch in zip(*(jobs(site) for site in SITES),strict=True) for x in batch]
    with ThreadPoolExecutor(10) as pool:
        for n,item in enumerate(pool.map(acquire,tasks),1):
            if n%12==0:print('verified',n,flush=True)
    for site in SITES:
        images=[metadata(acquire(x)) for x in jobs(site)]
        times=[datetime.fromisoformat(x['time']) for x in images]
        print(site,len(times),len(set(times)),times==sorted(times),times[-1]-times[0],set(x['camera'] for x in images))
        (STORE/(site+'.flight.json')).write_text(json.dumps(images,indent=2)+'\n')
