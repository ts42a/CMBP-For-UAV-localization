"""Join the sealed estimates to the prior experiment and emit aggregate statistics."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import math
import os
from pathlib import Path

import numpy as np
from pyproj import Geod

if __package__:
    from . import match
else:
    import match

require = match.require
GEOD = Geod(ellps='WGS84')
DINO = '4fecf6bcc4888984b1ebf57d962c62bca78f448564e082f864e20d7faf106724'
FORECAST = '170e8c18a6f87ade9c4984b0c6d904c4d6fb9b50ae6dc4228500bc4c23e2ef5d'
V4 = '0b94ba828645737e727481914e11431ae924c01819c8ac065b349b8203cdcc54'
FIELDS = ('dino_success_rate', 'rootsift_success_rate', 'success_delta',
          'dino_brier_reduction', 'rootsift_brier_reduction', 'reduction_delta')
REJECTIONS = {'empty', 'sparse', 'few_matches', 'no_fit', 'weak_fit', 'scale', 'outside'}


def key(row):
    return row['region'], row['filename'], int(row['radius_m']), int(row['offset_k'])


def selected_rows(path, checksum, wanted, model=None):
    require(match.digest(path) == checksum, 'reference digest mismatch')
    data = {}
    for row in match.rows(path):
        if model and row['model'] != model:
            continue
        k = key(row)
        if k in wanted:
            require(k not in data, 'duplicate reference row')
            data[k] = row
    require(set(data) == wanted, 'incomplete reference rows')
    return data


def distance(frame, lon, lat):
    require(-180 <= lon <= 180 and -90 <= lat <= 90, 'invalid estimate')
    d = GEOD.inv(float(frame['lon']),float(frame['lat']),lon,lat)[2]
    require(math.isfinite(d), 'invalid geodesic distance')
    return d


def evaluate(frame, estimate, old, prediction):
    region,name,radius,k = key(estimate)
    require(key(old) == key(prediction) == key(estimate), 'attempt mismatch')
    require((region,name) == (frame['region_folder'],frame['filename']), 'frame mismatch')
    require(prediction['fold'] == prediction['group_7'] == old['group_7'] == match.GROUPS[region]
            and prediction['protocol_sha256'] == V4 and prediction['in_headline'] == 'True'
            and prediction['model'] == 'M1_texture', 'wrong predictor, protocol or sample')
    require(old['variant'] == 'prior' and old['matcher_id'] == 'dinov2_patch_s23'
            and old['accept_rule'] == 'patch_20', 'wrong reference localizer')
    centre = tuple(round(z,8) for z in match.prior(frame, radius, k))
    require((float(old['center_lat']),float(old['center_lon'])) == centre
            and old['n_window_tiles'] == estimate['tiles'], 'different prior or tile count')
    da = int(old['accepted'])
    require(da in (0,1), 'unrecognised baseline decision')
    if da:
        d = distance(frame,float(old['pred_lon']),float(old['pred_lat']))
        require(abs(float(old['geodesic_error_m'])-d) <= .000501, 'reference error mismatch')
    dy = int(da and d <= 100.)
    expected = ('accepted_correct' if dy else 'accepted_incorrect') if da else 'rejected'
    require(old['outcome_primary'] == expected and int(prediction['label']) == dy, 'outcome mismatch')
    sa = int(estimate['state'] == 'accepted')
    require((int(estimate['tiles']) == 0) == (estimate['state'] == 'empty'), 'empty window mismatch')
    if sa:
        require(int(estimate['inliers']) >= 6, 'inlier count inconsistent')
        err = distance(frame,float(estimate['lon']),float(estimate['lat']))
        require((round(err,3) <= 100) == (err <= 100), 'threshold rounding changed a label')
        sy = int(err <= 100)
    else:
        require(estimate['state'] in REJECTIONS and estimate['lat'] == estimate['lon'] == '',
                'unrecognised second matcher decision')
        sy = 0
    probability = float(prediction['p_cal_fe'])
    require(0 <= probability <= 1, 'invalid forecast')
    return da,dy,sa,sy,probability


def metrics(data):
    dy,sy,p = data[...,1], data[...,3], data[...,4]
    dr,sr = 0.25-(dy-p)**2, 0.25-(sy-p)**2
    return np.stack([dy,sy,sy-dy,dr,sr,sr-dr],axis=-1)


def summary(data):
    # Preserve each photo's nine attempts as one paired observation.
    require(data.shape == (5,100,9,5) and np.isfinite(data).all(), 'incomplete or invalid sample')
    require(np.isin(data[...,:4],[0,1]).all() and (data[...,1] <= data[...,0]).all()
            and (data[...,3] <= data[...,2]).all() and ((0 <= data[...,4]) & (data[...,4] <= 1)).all(),
            'invalid score inputs')
    photos = metrics(data).mean(axis=2)
    draw = np.random.default_rng(20261227).integers(0,100,size=(10000,5,100))
    boot = photos[np.arange(5)[None,:,None],draw].mean(axis=2)
    result = {}
    for i,name in enumerate([*match.GROUPS,'equal_regions']):
        part, samples = (data[i],boot[:,i]) if i<5 else (data,boot.mean(axis=1))
        da,dy,sa,sy,p = part.reshape(-1,5).T
        lo,hi = np.quantile(samples,[.025,.975],axis=0,method='linear')
        est = metrics(part).reshape(-1,len(FIELDS)).mean(axis=0)
        def counts(a,y):
            return dict(accepted=int(a.sum()),correct=int(y.sum()),wrong=int((a-y).sum()),
                        rejected=int((1-a).sum()),
                        photos_with_accept=int(a.reshape(-1,9).any(axis=1).sum()),
                        photos_with_success=int(y.reshape(-1,9).any(axis=1).sum()))
        result[name] = dict(
            photographs=len(da)//9,attempts=len(da),mean_forecast=float(p.mean()),
            dino=counts(da,dy),rootsift=counts(sa,sy),
            joint_correct=dict(both=int((dy*sy).sum()),dino_only=int((dy*(1-sy)).sum()),
                               rootsift_only=int(((1-dy)*sy).sum()),neither=int(((1-dy)*(1-sy)).sum())),
            estimates={k:dict(value=float(v),low95=float(a),high95=float(b))
                       for k,v,a,b in zip(FIELDS,est,lo,hi,strict=True)})
    return result


def score(root,private):
    seal = json.loads((private/'sealed.json').read_bytes())
    require(seal['estimates'] == match.digest(private/'estimates.csv')
            and seal['plan'] == match.digest(private/'plan.json'), 'changed estimates or plan')
    plan = json.loads((private/'plan.json').read_bytes())
    require(plan['protocol'] == match.PLAN and plan['code'] == match.digest(match.SOURCE/'match.py'),
            'matcher changed')
    require(plan['scorer']==match.digest(Path(__file__)) and plan['initial_selection']==match.FIRST,
            'changed scorer or prior sample')
    frames = match.sample(root)
    require(plan['selection'] == match.canonical([r['region_folder']+'/'+r['filename'] for r in frames]),
            'different frame selection')
    expected = [(r['region_folder'],r['filename'],radius,k)
                for r in frames for radius in match.RADII for k in range(3)]
    estimates = list(match.rows(private/'estimates.csv'))
    require(len(set(expected)) == 4500 and [key(r) for r in estimates] == expected, 'attempt ordering or count')
    reference = root/'build/p0/quarantine'
    old = selected_rows(reference/'outcomes.csv',DINO,set(expected))
    pred = selected_rows(reference/'predictions/predictions.csv',FORECAST,set(expected),'M1_texture')
    scored = [evaluate(frames[i//9],estimate,old[k],pred[k])
              for i,(k,estimate) in enumerate(zip(expected,estimates,strict=True))]
    result = summary(np.asarray(scored).reshape(5,100,9,5))
    omitted = {g:{k:sum(result[h]['estimates'][k]['value'] for h in match.GROUPS if g!=h)/4
                  for k in FIELDS} for g in match.GROUPS}
    for g in match.GROUPS:
        result[g]['decisions'] = dict(sorted(Counter(r['state'] for r in estimates if r['region']==g).items()))
    return dict(omit_region=omitted,scope='Retrospective development sample only. No Swiss re-evaluation.',
                paired_intervals='Stratified photograph bootstrap, 10000 draws, conditional on five regions',
                contrasts='RootSIFT minus DINOv2. Brier reduction is 0.25 minus loss with fixed M1_texture.',
                run=plan, private_sha256={**seal,'dino':DINO,'forecast':FORECAST},
                decisions=dict(sorted(Counter(r['state'] for r in estimates).items())),
                results=result)


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path.cwd())
    parser.add_argument('--private',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    match.save(args.output, score(args.root.resolve(),args.private.resolve()))
