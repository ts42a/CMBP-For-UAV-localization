"""Measure an additional visual matcher on the prespecified development sample."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import argparse
import csv
import hashlib
import json
import math
import os
import sys
from pathlib import Path

import cv2
import numpy as np

GROUPS = {'01': 'G1', '05': 'G3', '08': 'G6', '10': 'G5', '11': 'G7'}
RADII = (100, 300, 1000)
PLAN = '9af514ad26fc838e5107793267a956616ec92ec373d84fda8010e5721778f427'
FIRST = '1bc11abcfde348fc644b321bd13fcfb36baa803f03dd028ec10dbeae51d8ae62'
HELPERS = {
    'region_map.py': 'f83d73abfc0f9489c3ee995954fa26253745dc33edb751fc89ec741ca7c75802',
    'tile_index.py': '990f055d416701a79d95b8d945e03ee9431b6b28ef5008fefdf805e9fae37e4c',
    'project_paths.py': '1acef6a32800f62e913fd57589c937d3fb23df996b8b6493dfc02eaa80493b2c',
}
MAPS = {
    '08': 'f5340341476a7eb31aa82f3b09ea27a24ec5de5ccf9e59eb3e4d70a79c649ea9',
    '10': '8f5f8276360d38494ff4817b3436d28e394dd6713bd9c923d8b09ca764af7d7d',
    '01': 'e2f0e4e5c266cf44ee7cfe1974f60ab397d373c0b022b4f79c9da5d412d3eb1d',
    '05': 'c30d2e2004b68310df8b8207fba253c37e36909c26f7112144269997861216f9',
    '11': 'a0f83786793b2670647a6087bc7c4539bfa6c910aa743326b4ef89c0e325d391',
}
SPLITS = 'b46407a738e649ed994c4fe6382110d065282f8ecc882ffddd4fad35875553b7'
PILOT = '381eeb513d3ba5ee3b014cfab869217bbc42f00087382d35147615cb45329dcc'
IMAGES = '6b7ea28b0b274615bb7603bb5d7697cd121cfc7fbebc31f86b88869d6e7d0f89'
MANIFEST = 'b4f77a530d8698d1dcdf5c474b5a8ea8dfdfb5f52c7cf9d26255fa33c8e8ec5b'
GEOREF = '900e528dc83abb38e98a41dbb078655d470722c94f7d3d624d3c259085d0849f'
SOURCE = Path(__file__).resolve().parent


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def canonical(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def rows(path):
    with path.open(newline='', encoding='utf-8-sig') as stream:
        yield from csv.DictReader(stream)


def save(path, value):
    with path.open('x') as out:
        json.dump(value, out, indent=2, allow_nan=False)
        out.write('\n')


def select(candidates, pilots):
    frames, previous = [], []
    for region in GROUPS:
        eligible = [r for r in candidates if r['region_folder'] == region and
                    (region, r['filename']) not in pilots]
        names = [r['filename'] for r in eligible]
        require(len(names) == len(set(names)), 'duplicate query')
        def ranked(prefix):
            def key(row):
                name = row['filename']
                return hashlib.sha256(f'{prefix}|{region}|{name}'.encode()).digest(), name
            return sorted(eligible, key=key)
        if region in ('01', '05', '11'):
            excluded = ranked('second-matcher-v1')[:16]
            previous.extend(region + '/' + r['filename'] for r in excluded)
            eligible = [r for r in eligible if r not in excluded]
        require(len(eligible) >= 100, 'invalid roster')
        frames.extend(ranked('second-matcher-extension-v1')[:100])
    return frames, previous


def sample(root):
    require(digest(SOURCE/'protocol.md') == PLAN, 'protocol changed')
    group_file = root/'configs/splits_v1.json'
    require(digest(group_file) == SPLITS, 'split file changed')
    groups = json.loads(group_file.read_bytes())['schemes']['primary_7group']['groups']
    require(all(r in groups[g]['regions'] for r,g in GROUPS.items()), 'split mismatch')
    pilot = root/'results/stage8/pilot_v3/predictions.csv'
    require(digest(pilot) == PILOT, 'pilot file changed')
    pilots = {(r['region'],r['filename']) for r in rows(pilot)}
    require(all(sum(p[0] == g for p in pilots) == 10 for g in GROUPS), 'pilot count')
    candidates = [r for r in rows(root/'datasets/manifests/manifest.csv') if r['region_folder'] in GROUPS]
    require(canonical(sorted((r['region_folder'], r['filename'], r['num'], r['lat'], r['lon'])
                             for r in candidates)) == MANIFEST, 'changed metadata')
    expected_maps = {f'satellite{r}.tif' for r in GROUPS}
    meta = [r for r in rows(root/'datasets/manifests/satellite_metadata.csv') if r['filename'] in expected_maps]
    require(canonical(sorted((r['filename'], r['bounds_west'], r['bounds_north'], r['pixel_scale'])
                             for r in meta)) == GEOREF, 'changed georeferencing')
    frames, previous = select(candidates, pilots)
    require(canonical(previous) == FIRST, 'initial selection changed')
    require(not set(previous).intersection(r['region_folder']+'/'+r['filename'] for r in frames),
            'overlap with previous sample')
    return frames


def prior(q, radius, k):
    region, name = q['region_folder'], q['filename']
    h = hashlib.sha256(f'20260927|{region}|{name}|{radius}|{k}'.encode()).digest()
    rng = np.random.default_rng(int.from_bytes(h[:8], 'little'))
    east, north = rng.normal(0.0, 0.5 * radius, size=2)
    lat, lon = float(q['lat']), float(q['lon'])
    return lat + north / 110574., lon + east / (111320. * np.cos(np.radians(lat)))


def window(tiles, lat, lon, radius):
    scale = 111320. * np.cos(np.radians(lat))
    return [t for t in tiles if ((t.center_lat-lat)*110574.)**2 +
            ((t.center_lon-lon)*scale)**2 <= radius**2]


def features(gray, limit, mask=None):
    kp, descriptors = cv2.SIFT_create(nfeatures=limit, contrastThreshold=0.02).detectAndCompute(gray, mask)
    if descriptors is None:
        return np.empty((0,2), np.float32), np.empty((0,128), np.float32)
    d = descriptors[:limit]
    d /= np.maximum(d.sum(axis=1,keepdims=True), 1e-12)
    return np.array([k.pt for k in kp[:limit]], np.float32), np.sqrt(d)


def query(gray):
    h,w = gray.shape
    f = 768/max(h,w)
    size = round(w*f), round(h*f)
    small = cv2.resize(gray,size,interpolation=cv2.INTER_AREA if f<1 else cv2.INTER_LINEAR)
    return features(small, 1200), np.array([(n-1)/2 for n in size])


def locate(q, map_gray, tiles):
    """The matcher receives only query descriptors, map pixels and the allowed tiles."""
    if not tiles:
        return None, 'empty', 0
    y0, y1 = min(t.row0 for t in tiles), max(t.row1 for t in tiles)
    x0, x1 = min(t.col0 for t in tiles), max(t.col1 for t in tiles)
    f = min(1., 1536/max(x1-x0, y1-y0))
    w, h = round((x1-x0)*f), round((y1-y0)*f)
    sx, sy = w/(x1-x0), h/(y1-y0)
    photo = cv2.resize(map_gray[y0:y1,x0:x1], (w,h), interpolation=cv2.INTER_AREA)
    mask = np.zeros_like(photo)
    for t in tiles:
        mask[round(sy*(t.row0-y0)):round(sy*(t.row1-y0)),
             round(sx*(t.col0-x0)):round(sx*(t.col1-x0))] = 255
    (a,qa), centre = q
    b,mb = features(photo,5000,mask)
    if min(len(a), len(b)) < 6:
        return None, 'sparse', 0
    pairs = cv2.BFMatcher(cv2.NORM_L2).knnMatch(qa,mb,k=2)
    good = [m for m,n in pairs if m.distance < 0.80*n.distance]
    src, dst, qa_seen, mb_seen = [], [], set(), set()
    for m in sorted(good, key=lambda m:(m.distance,m.queryIdx,m.trainIdx)):
        p,r = tuple(a[m.queryIdx]), tuple(b[m.trainIdx])
        if p not in qa_seen and r not in mb_seen:
            qa_seen.add(p)
            mb_seen.add(r)
            src.append(p)
            dst.append(r)
    if len(src) < 6:
        return None, 'few_matches', 0
    cv2.setRNGSeed(20261226)
    transform, mask = cv2.estimateAffinePartial2D(
        np.asarray(src), np.asarray(dst), method=cv2.RANSAC, ransacReprojThreshold=4.,
        maxIters=2000, confidence=.99, refineIters=10)
    if transform is None or not np.isfinite(transform).all():
        return None, 'no_fit', 0
    n = int(mask.sum())
    if n < 6 or n/len(src) < .15:
        return None, 'weak_fit', n
    if not .06 <= math.hypot(*transform[:,0]) <= 6.:
        return None, 'scale', n
    u,v = transform @ np.r_[centre,1.]
    x,y = x0+(u+.5)/sx, y0+(v+.5)/sy
    if not any(t.col0 <= x < t.col1 and t.row0 <= y < t.row1 for t in tiles):
        return None, 'outside', n
    return (float(x),float(y)), 'accepted', n


def setup():
    cv2.setNumThreads(1)
    cv2.ocl.setUseOpenCL(False)


def control():
    from types import SimpleNamespace
    setup()
    tile = SimpleNamespace(row0=0,row1=1024,col0=0,col1=1024)
    base = np.random.default_rng(77).integers(0,256,(1024,1024),dtype=np.uint8)
    rotated = np.rot90(base[104:872,200:968])
    desc = query(rotated)
    pos, status, _ = locate(desc, base, [tile])
    require(status == 'accepted' and math.dist(pos, (584.,488.)) < 2., 'positive control')
    require(locate(desc, base, [])[1] == 'empty', 'empty control')
    require(locate(desc, np.zeros_like(base), [tile])[0] is None, 'blank control')


def main(root, private):
    control()
    require(not private.is_relative_to(SOURCE), 'keep private files outside the public source folder')
    os.environ['CMBL_ROOT'] = str(root)
    sys.path.insert(0,str(root/'scripts/localization'))
    for helper, expected in HELPERS.items():
        require(digest(root/'scripts/localization'/helper) == expected, 'helper changed')
    from region_map import load_region, TileSpec
    frames = sample(root)
    archive = root/'results/full/mac_cpu_run_100pct_seed20261014/run_plan.json'
    require(digest(archive) == IMAGES, 'image registry changed')
    registered = json.loads(archive.read_bytes())['identity']['query_images_sha256']
    raw = root/'datasets/raw/UAV_VisLoc_dataset'
    key = lambda r: r['region_folder']+'/'+r['filename']
    images = {key(r): digest(raw/r['region_folder']/'drone'/r['filename']) for r in frames}
    require(all(registered[k] == h for k,h in images.items()), 'query image digest mismatch')
    private.mkdir(mode=0o700,parents=True,exist_ok=False)
    plan = dict(protocol=PLAN, scorer=digest(SOURCE/'score.py'), initial_selection=FIRST, code=digest(SOURCE/'match.py'), images=canonical(images),
                selection=canonical([key(r) for r in frames]), cv2=cv2.__version__, numpy=np.__version__,
                python=sys.version.split()[0], controls='positive, blank and empty passed')
    save(private/'plan.json',plan)
    with (private/'estimates.csv').open('x',newline='') as out:
        writer = csv.writer(out)
        writer.writerow(['region','filename','radius_m','offset_k','tiles','lat','lon','state','inliers'])
        for region in GROUPS:
            maps, tiles = load_region(region,TileSpec(1024,512))
            require(len(maps) == 1 and digest(maps[0].path)==MAPS[region], 'raster identity')
            raster = maps[0]
            gray = cv2.cvtColor(raster.sat[:,:,:3],cv2.COLOR_RGB2GRAY)
            def measure(r):
                found = []
                image = cv2.imread(str(raw/region/'drone'/r['filename']))
                require(image is not None, 'unreadable query')
                desc = query(cv2.cvtColor(image,cv2.COLOR_BGR2GRAY))
                for radius in RADII:
                    for k in range(3):
                        pool = window(tiles,*prior(r,radius,k),radius)
                        pos,state,n = locate(desc, gray, pool)
                        lat,lon = ('','') if pos is None else (raster.north-pos[1]*raster.sy,
                                                              raster.west+pos[0]*raster.sx)
                        found.append([region,r['filename'],radius,k,len(pool),lat,lon,state,n])
                return found
            subset = [r for r in frames if r['region_folder'] == region]
            with ThreadPoolExecutor(max_workers=10) as pool:
                for i, result in enumerate(pool.map(measure, subset), 1):
                    require(len(result) == 9, 'incomplete attempt set')
                    writer.writerows(result)
                    out.flush()
                    print(region,i,'of 100',flush=True)
            del gray
    require(plan['code']==digest(SOURCE/'match.py') and PLAN==digest(SOURCE/'protocol.md'), 'source drift')
    require(plan['scorer']==digest(SOURCE/'score.py'), 'scorer changed')
    save(private/'sealed.json',dict(plan=digest(private/'plan.json'), estimates=digest(private/'estimates.csv')))


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path.cwd())
    parser.add_argument('--private',type=Path,required=True)
    args=parser.parse_args()
    main(args.root.resolve(),args.private.resolve())
