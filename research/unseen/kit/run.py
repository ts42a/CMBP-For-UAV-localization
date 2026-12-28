"""Phase-separated, locally sealed replay for one simulated search per photograph."""
from pathlib import Path
import hashlib, json, math, os, sys, argparse
from datetime import datetime,timezone
from itertools import combinations
from collections import OrderedDict
from importlib.metadata import version
from concurrent.futures import ProcessPoolExecutor
from flight_data import SITES, N, BASE, STORE, metadata, jobs, acquire
from maps import grid, GEOD, WIDTH
import cv2
import numpy as np
import yaml
from PIL import Image

KIT=BASE/'kit'
ROOT=BASE.parents[4]
LOCK="4fe849ff08da16bb4df815f8df20df89ef71789306ea5046389af28025a36f20"
RUN=Path(os.environ.get('MAP_RUN',STORE/'run'))
sys.path.insert(0,str(ROOT))
from scripts.p0_next import blind
from scripts.p0.transfer import evaluate,COLUMNS,design
from scripts.label_windowed import shift,offset_for
from dino_embedder import DinoGlobalEmbedder, verify_model_artifacts
from patch_verify import PatchVerifier
import torch
from scripts.predictor.map_features import tile_texture, TEX
from scripts.p1.inference import texture_features

def require(test, reason):
    if not test: raise ValueError(reason)

def now():return datetime.now(timezone.utc).isoformat()

def digest(path):
    with path.open('rb') as src:return hashlib.file_digest(src,'sha256').hexdigest()

def save(path,x):
    tmp=path.with_name(path.name+'.temp')
    raw=json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+'\n'
    if path.exists():
        require(raw==path.read_text(),'refusing different result for '+path.name)
    else:
        tmp.write_text(raw)
        tmp.chmod(0o400)
        tmp.replace(path)
    return digest(path)

def load(name):return json.loads((RUN/name).read_bytes())

def verify_lock():
    require(digest(KIT/'LOCK.json')==LOCK,'method lock')
    cfg=json.loads((KIT/'LOCK.json').read_bytes())
    require(digest(KIT/'PROTOCOL.md')==cfg['method'],'protocol')
    for folder,group in ((ROOT,'model'),(KIT,'acquisition')):
        for f,sha in cfg[group].items():require(digest(folder/f)==sha,f)
    for s,sha in cfg['sources'].items():require(digest(STORE/(s+'.json'))==sha,s)
    verify_model_artifacts()

def collect():
    verify_lock()
    RUN.mkdir(mode=0o700,exist_ok=True)
    roster=[]; keys=set(); centers={}; limits=[]; timing={}
    for site in SITES:
        g=grid(site)
        centers[site]=(g['west']+g['width']/2*g['sx'],g['north']-g['height']/2*g['sy'])
        indexed=jobs(site)
        require(len(indexed)==N,'missing image')
        captures=[metadata(acquire(x)) for x in indexed]
        require(json.loads(json.dumps(captures))==json.loads((STORE/(site+'.flight.json')).read_bytes()),'metadata mismatch')
        previous=None
        for rank,d in enumerate(captures,1):
            t=datetime.fromisoformat(d['time'])
            if previous is None:start=t
            else: require(0<=(t-previous).total_seconds()<=600,'bad chronology')
            previous=t
            require(23<d['lat']<50 and -126<d['lon']<-65,'unexpected geography')
            require(d['sha256'] not in keys,'duplicate')
            keys.add(d['sha256'])
            fname=d['file'].removeprefix(site+'-')
            delta=offset_for(20260927,site,fname,300,0)
            lat0,lon0=map(float,shift(d['lat'],d['lon'],*delta))
            p=blind.Prior(lat0,lon0,300)
            margin=blind.margin_px(g,p)
            require(margin>0,'insufficient margin')
            limits.append(margin)
            key=hashlib.sha256(('trial/'+d['sha256']).encode()).hexdigest()
            roster.append(dict(site=site,rank=rank,when=int((t-start).total_seconds()),lat=d['lat'],lon=d['lon'],
                               lat0=lat0,lon0=lon0,filename=fname,key=key,sha256=d['sha256']))
        timing[site]=int((previous-start).total_seconds())
    # Bound each 4.43 km square by a conservative 5 km ball around its centre.
    sep=min(GEOD.inv(*centers[a],*centers[b])[2] for a,b in combinations(SITES,2))-10000
    require(sep>5000,'overlapping sites')
    record=dict(photos=len(roster),minimum_margin_px=math.floor(min(limits)),region_gap_m=math.floor(sep),
                duration_s=timing,unique=len(keys))
    save(RUN/'roster.json',roster)
    save(RUN/'coverage.json',record)
    print('Camera and simulated-prior checks',record,flush=True)

def inputs():
    collect()
    active=[KIT/p for p in ['run.py','score.py','PROTOCOL.md','LOCK.json','flight_data.py','maps.py']]
    active.extend([KIT/'transport.py',KIT/'retry.py',KIT/'test_score.py',KIT/'replay.command'])
    if (KIT/'AMENDMENT.md').exists():active.extend((KIT/'AMENDMENT.md',KIT/'AMENDMENT.sha256'))
    records=[ROOT/f for f in ['scripts/p1/inference.py','scripts/localization/geo_utils.py','scripts/localization/region_map.py','scripts/localization/frozen_matcher.py']]
    files=[]
    for s in SITES:
        if not (KIT/'AMENDMENT.md').exists():
            files.extend([STORE/f'{s}.map.{x}{y}.jpg' for x in range(4) for y in range(4)])
        files.extend([STORE/(s+ext) for ext in ('.npy','.flight.json','.grid.json')])
        with (STORE/(s+'.grid.json')).open() as stream:require(json.load(stream)==grid(s),'wrong grid')
        img=np.load(STORE/(s+'.npy'),mmap_mode='r')
        require(img.shape==(WIDTH,WIDTH,3) and img.dtype==np.uint8,'wrong map')
        for j in range(0,WIDTH,512):
            line=img[j:j+512]
            require(np.all(np.std(line.reshape(512,-1,512,3),axis=(0,2,3))>1),'uniform map block')
    evidence=dict(lock=LOCK,code={p.name:digest(p) for p in active+records},
                  roster=digest(RUN/'roster.json'),maps={p.name:digest(p) for p in files},
                  software={k:version(k) for k in ('pillow','torch','torchvision','numpy','pyproj','scipy','pandas')},
                  python=sys.version,opencv=cv2.__version__)
    if (RUN/'input-lock.json').exists():
        require(load('input-lock.json')['evidence']==evidence,'input drift')
    else:save(RUN/'input-lock.json',dict(utc=now(),evidence=evidence))
    print('Input receipt',digest(RUN/'input-lock.json'),flush=True)

def init(threads):
    torch.set_num_threads(threads)
    torch.set_num_interop_threads(1)
    cv2.setNumThreads(1)

def index_for(site):
    g=json.loads((STORE/(site+'.grid.json')).read_bytes())
    return blind.map_index(g,np.asarray(np.load(STORE/(site+'.npy'),mmap_mode='r')))

def predict(job):
    site,requests=job
    idx=index_for(site)
    rgb=idx.rasters[0].sat
    frozen=json.loads((ROOT/'build/p0/transfer/frozen_model.json').read_bytes())
    table=np.empty((len(idx.tiles),5))
    for i,t in enumerate(idx.tiles):
        fields=tile_texture(rgb[t.row0:t.row1,t.col0:t.col1])
        table[i]=[fields[k] for k in TEX]
    results=[]
    for i,prior in enumerate(requests):
        vals=texture_features(idx,table,prior)
        if i==0:require(vals==blind.features(idx,prior),'feature mismatch')
        _,p=blind.predict(vals)
        keys=COLUMNS['geometry']
        q=float(evaluate(design({k:vals[k] for k in keys},keys),frozen['geometry']))
        require(0<p<1 and 0<q<1,'invalid forecast')
        results.append(dict(p=p,q=q,tiles=vals['n_window_tiles']))
    return results

def forecast_all():
    inputs()
    roster=load('roster.json')
    groups={s:[r for r in roster if r['site']==s] for s in SITES}
    tasks=[(s,[blind.Prior(r['lat0'],r['lon0'],300) for r in g]) for s,g in groups.items()]
    forecasts={}
    with ProcessPoolExecutor(3,initializer=init,initargs=(1,)) as pool:
        for g,values in zip(groups.values(),pool.map(predict,tasks),strict=True):
            for row,v in zip(g,values,strict=True):forecasts[row['key']]=v
    require(len(forecasts)==180,'count')
    h=save(RUN/'forecast.json',forecasts)
    path=RUN/'forecast-lock.json'
    if not path.exists():save(path,dict(utc=now(),input_lock=digest(RUN/'input-lock.json'),forecasts=h))
    require(load('forecast-lock.json')['forecasts']==h,'forecast drift')
    print('All map forecasts sealed',h,flush=True)

def prep(site):
    idx=index_for(site)
    rgb=idx.rasters[0].sat
    model=DinoGlobalEmbedder(device='cpu')
    arr=model.embed_rgb_arrays([rgb[t.row0:t.row1,t.col0:t.col1] for t in idx.tiles])
    require(arr.shape==(961,384) and np.isfinite(arr).all() and np.allclose(np.linalg.norm(arr,axis=1),1,atol=1e-5),'embeddings')
    file=RUN/(site+'.emb.npy')
    np.save(file,arr,allow_pickle=False)
    return digest(file)

def match_single(idx,prior,rgb,resources):
    v=blind.localize(idx,prior,rgb,*resources)
    require(not idx.tile_cache,'query retained')
    return {k:v[k] for k in ('geo_verify_status','used_homography','fine_inliers','pred_lat','pred_lon',
                              'n_window_tiles','n_candidates')}

class MapDescriptorCache(PatchVerifier):
    """Retain deterministic features of the map, never queries, matches, or labels."""
    def __init__(self,*args):
        super().__init__(*args)
        self.descriptors=OrderedDict()

    def sat_feats(self,raster,tile,scale):
        key=(tile.raster_id,tile.tile_id,float(scale))
        if key not in self.descriptors:
            self.descriptors[key]=super().sat_feats(raster,tile,scale)
            if len(self.descriptors)>96:self.descriptors.popitem(last=False)
        self.descriptors.move_to_end(key)
        return self.descriptors[key]

def match_site(task):
    site,requests=task
    idx=index_for(site)
    idx.embs=np.load(RUN/(site+'.emb.npy'),allow_pickle=False)
    embedder=DinoGlobalEmbedder(device='cpu')
    cfg=yaml.safe_load((ROOT/'configs/matcher_stage4_frozen.yaml').read_bytes())
    resources=(embedder,cfg,MapDescriptorCache(embedder.model,cfg['fine_match']))
    results=[]
    for i,(path,prior) in enumerate(requests):
        with Image.open(path) as im:rgb=np.array(im.convert('RGB'))
        results.append(match_single(idx,prior,rgb,resources))
        if i in (4,59):
            control=(embedder,cfg,PatchVerifier(embedder.model,cfg['fine_match']))
            require(results[-1]==match_single(idx,prior,rgb,control),'descriptor cache mismatch')
        if (i+1)%10==0:print(now(),site,i+1,'of',N,flush=True)
    return results

def match_all():
    inputs()
    seal=load('forecast-lock.json')
    require(seal['input_lock']==digest(RUN/'input-lock.json') and seal['forecasts']==digest(RUN/'forecast.json'),'seal changed')
    roster=load('roster.json')
    groups={s:[r for r in roster if r['site']==s] for s in SITES}
    tasks=[(s,[(STORE/(s+'-'+r['filename']),blind.Prior(r['lat0'],r['lon0'],300)) for r in g]) for s,g in groups.items()]
    results={}
    print(now(),'Preparing map descriptors',flush=True)
    with ProcessPoolExecutor(3,initializer=init,initargs=(2,)) as pool:
        hashes=dict(zip(SITES,pool.map(prep,SITES),strict=True))
        save(RUN/'embeddings.json',hashes)
        print(now(),'Matching started',flush=True)
        for g,values in zip(groups.values(),pool.map(match_site,tasks),strict=True):
            for row,v in zip(g,values,strict=True):results[row['key']]=v
    forecasts=load('forecast.json')
    require(len(results)==180 and all(forecasts[k]['tiles']==v['n_window_tiles'] for k,v in results.items()),'window mismatch')
    h=save(RUN/'matches.json',results)
    if not (RUN/'match-lock.json').exists():save(RUN/'match-lock.json',dict(utc=now(),forecast_lock=digest(RUN/'forecast-lock.json'),matches=h))
    print(now(),'All results sealed',h,flush=True)

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    commands={'check':collect,'seal':inputs,'forecast':forecast_all,'match':match_all}
    cli.add_argument('step',choices=commands)
    commands[cli.parse_args().step]()
