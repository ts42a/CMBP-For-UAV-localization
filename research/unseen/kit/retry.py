"""Retry failed USGS exports via ImageServer's JSON manifest and verify extents."""
from maps import *
from urllib.parse import urlsplit

def again(task):
    site,x,y=task
    path=STORE/f'{site}.map.{x}{y}.jpg'
    if path.exists():return
    g=grid(site)
    left=g['west']+x*4096*g['sx']
    top=g['north']-y*4096*g['sy']
    bounds=[left,top-4096*g['sy'],left+4096*g['sx'],top]
    query=dict(bbox=','.join(str(d) for d in bounds),bboxSR=4326,imageSR=4326,size='2048,2048',
               format='jpg',adjustAspectRatio='false',f='json')
    url=BASEURL+'/exportImage?'+urlencode(query,safe=',')
    try:
        m=json.loads(fetch(url))
        if 'error' in m:print('error',task,str(m['error'])[:100],flush=True);return
        ext=[m['extent'][k] for k in ('xmin','ymin','xmax','ymax')]
        if m['width']!=2048 or m['height']!=2048 or np.max(abs(np.array(ext)-np.array(bounds)))>1e-8:raise ValueError('extent')
        href=m['href']
        if not urlsplit(href).hostname.endswith('.nationalmap.gov'):raise ValueError('image host')
        b=fetch(href)
        with Image.open(io.BytesIO(b)) as im:
            if im.size!=(2048,2048) or im.mode!='RGB':raise ValueError('image')
            im.load()
        if not path.exists():path.write_bytes(b)
        print('ok',task,len(b),flush=True)
    except Exception as e:print(task,type(e).__name__,flush=True)
if __name__=='__main__':
    tasks=[(s,i,j) for i in (1,2,0,3) for j in (1,2,0,3) for s in SITES if not (STORE/f'{s}.map.{i}{j}.jpg').exists()]
    with ThreadPoolExecutor(3) as pool:list(pool.map(again,tasks[:int(sys.argv[1])]))
