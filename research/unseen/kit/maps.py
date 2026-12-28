"""Obtain independent USGS orthoimagery. WGS84 output explicitly fixes pixel edges."""
from flight_data import *
from concurrent.futures import ThreadPoolExecutor
from pyproj import Geod
from urllib.parse import urlencode
import numpy as np
import cv2, time, sys, os, io
BASEURL='https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPPlus/ImageServer'
GEOD=Geod(ellps='WGS84')
WIDTH=16384

def grid(site):
    first=metadata(STORE/(site+'-'+Path(jobs(site)[0][1]['path']).name))
    lon,lat=first['lon'],first['lat']
    # Anchor the grid on a public coordinate lattice around the first recorded capture.
    lon,lat=round(lon,3),round(lat,3)
    sx=GEOD.fwd(lon,lat,90,.27)[0]-lon
    sy=GEOD.fwd(lon,lat,0,.27)[1]-lat
    return dict(width=WIDTH,height=WIDTH,sx=sx,sy=sy,west=lon-WIDTH/2*sx,north=lat+WIDTH/2*sy)

def get(task):
    site,x,y=task
    g=grid(site)
    path=STORE/f'{site}.map.{x}{y}.jpg'
    left=g['west']+x*4096*g['sx']
    top=g['north']-y*4096*g['sy']
    bounds=[left,top-4096*g['sy'],left+4096*g['sx'],top]
    query=dict(bbox=','.join(str(d) for d in bounds),bboxSR=4326,imageSR=4326,size='2048,2048',
               format='jpg',adjustAspectRatio='false',f='image')
    url=BASEURL+'/exportImage?'+urlencode(query,safe=',')
    if not path.is_file():
        data=fetch(url)
        with Image.open(io.BytesIO(data)) as im:
            if im.size!=(2048,2048) or im.mode!='RGB':raise ValueError((site,x,y,im.size,im.mode))
            im.load()
        path.write_bytes(data)
    print(site,x,y,path.stat().st_size,flush=True)
    return path

def prepare(site):
    a=np.empty((8192,8192,3),np.uint8)
    for x in range(4):
        for y in range(4):
            with Image.open(STORE/f'{site}.map.{x}{y}.jpg') as im:
                b=np.asarray(im.convert('RGB'))
                if b.shape!=(2048,2048,3) or b.std()<3:raise ValueError('map coverage')
                a[y*2048:y*2048+2048,x*2048:x*2048+2048]=b
    r=cv2.resize(a,(WIDTH,WIDTH),interpolation=cv2.INTER_LINEAR)
    np.save(STORE/f'{site}.npy',r,allow_pickle=False)
    (STORE/f'{site}.grid.json').write_text(json.dumps(grid(site),sort_keys=True))
    print(site,r.shape,flush=True)

if __name__=='__main__':
    tasks=[(s,i,j) for i in (1,2,0,3) for j in (1,2,0,3) for s in SITES]
    def step(task):
        try:return get(task)
        except Exception as exc:print('retry required',task,type(exc),flush=True)
    with ThreadPoolExecutor(6) as pool:results=list(pool.map(step,tasks))
    if not all(results):raise SystemExit('Incomplete map download')
    for s in SITES:prepare(s)
