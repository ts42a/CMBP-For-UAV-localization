"""Independent, private audit of the locked three-region experiment. Python + pyproj only."""
import argparse
from collections import Counter
import hashlib
import itertools
import json
import math
from pathlib import Path
import statistics

from pyproj import Geod

SITES = ('bellus', 'caliterra', 'waterbury')
ARMS = ('u', 'h', 'v', 'g', 'p')
REGIMES = {'last20': (60, 20), 'all_history': (60, None), 'lag0': (0, 20), 'lag5': (5, 20)}
SOURCE = 0.39735134508050096
LOCK = '4fe849ff08da16bb4df815f8df20df89ef71789306ea5046389af28025a36f20'
GEO = Geod(ellps='WGS84')
mean = statistics.fmean


def check(value, category):
    if not value:
        raise ValueError(category)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pairs(items):
    obj = dict(items)
    check(len(obj) == len(items), 'duplicate JSON key')
    return obj


def invalid_number(_):
    raise ValueError('non-finite JSON number')


def decode(data):
    return json.loads(data, object_pairs_hook=pairs, parse_constant=invalid_number)


def number(x, lo, hi):
    check(type(x) in (int, float) and math.isfinite(x) and lo <= x <= hi, 'numeric range')
    return x


def count(x):
    check(type(x) is int and x >= 0, 'invalid count')
    return x


def load_seal(root, kit):
    lock = (kit/'LOCK.json').read_bytes()
    check(sha(lock) == LOCK, 'registration lock digest')
    check(sha((kit/'PROTOCOL.md').read_bytes()) == decode(lock)['method'], 'protocol digest')
    raw = (root/'chain.json').read_bytes()
    chain = decode(raw)
    docs = []
    for name in ('roster.json', 'forecast.json', 'matches.json', 'predictions.json'):
        check(name in chain, 'incomplete seal')
        data = (root/name).read_bytes()
        check(sha(data) == chain[name], 'sealed input digest mismatch')
        docs.append(decode(data))
    return sha(raw), docs


def grid(first):
    x, y = round(first['lon'], 3), round(first['lat'], 3)
    # Half-extents in degrees for the WGS84 lattice defined at the first capture.
    hx = 8192 * (GEO.fwd(x, y, 90, .27)[0] - x)
    hy = 8192 * (GEO.fwd(x, y, 0, .27)[1] - y)
    check(-125 < x - hx < x + hx < -66 and 24 < y - hy < y + hy < 50,
          'outside contiguous US extent')
    return x, y, hx, hy


def coverage(rect, row):
    x, y, hx, hy = rect
    x0 = number(row['lon0'], -180, 180)
    y0 = number(row['lat0'], -90, 90)
    mx, my = 111320 * math.cos(math.radians(y0)), 110574
    for half, delta, scale in ((hx, x-x0, mx), (hy, y-y0, my)):
        # 1536 pixels = half of the largest 3x1024 crop.
        check((half*(1-1536/8192) - abs(delta))*scale >= 300, 'search/crop margin')
    dx2 = [((x + i*hx/16 - x0)*mx)**2 for i in range(-15, 16)]
    dy2 = [((y + j*hy/16 - y0)*my)**2 for j in range(-15, 16)]
    return sum(a+b <= 300**2 for a in dx2 for b in dy2)


def decision(m, tiles):
    check(count(m['n_window_tiles']) == tiles and count(m['n_candidates']) == min(20, tiles),
          'inconsistent retrieval')
    used = count(m['used_homography'])
    inliers = count(m['fine_inliers'])
    status = m['geo_verify_status']
    if tiles == 0:
        check(status == 'empty_window' and m['pred_lat'] == m['pred_lon'] == ''
              and used == inliers == 0, 'inconsistent empty window')
        return 0
    number(m['pred_lon'], -180, 180)
    number(m['pred_lat'], -90, 90)
    check((status == 'patch_similarity' and used == 1)
          or (status == 'tile_center_fallback' and used == inliers == 0),
          'matcher failure or inconsistent status')
    return int(status == 'patch_similarity' and used == 1 and inliers >= 20)


def validate(roster, forecasts, matches):
    keys = {r['key'] for r in roster}
    check(len(roster) == len(keys) == 180 and keys == forecasts.keys() == matches.keys()
          and all(isinstance(k, str) and k for k in keys), 'membership mismatch')
    check(set(r['site'] for r in roster) == set(SITES), 'unexpected region')
    blocks, accepted, grids = {}, {}, []
    for site in SITES:
        block = sorted((r for r in roster if r['site'] == site), key=lambda r: count(r['rank']))
        blocks[site] = block
        check([r['rank'] for r in block] == list(range(1, 61)), 'invalid capture ranks')
        names = [r['filename'] for r in block]
        check(names == sorted(set(names)) and all(n and Path(n).name == n for n in names),
              'invalid original filename order')
        times = [count(r['when']) for r in block]
        check(times[0] == 0 and all(0 <= b-a <= 600 for a,b in itertools.pairwise(times)),
              'capture clock order or gap')
        rect = grid(block[0])
        grids.append(rect)
        for r in block:
            number(r['lat'], -90, 90)
            number(r['lon'], -180, 180)
            k = r['key']
            if 'sha256' in r:
                check(k == sha(('trial/'+r['sha256']).encode()), 'key hash mismatch')
            f = forecasts[k]
            number(f['p'], 0, 1)
            number(f['q'], 0, 1)
            tiles = coverage(rect, r)
            check(tiles > 0 and count(f['tiles']) == tiles, 'tile count mismatch')
            accepted[k] = decision(matches[k], tiles)
    # Triangle inequality with conservative WGS84 axis-length upper bounds.
    for (x,y,u,v), (a,b,c,d) in itertools.combinations(grids, 2):
        check(GEO.inv(x,y,a,b)[2] - 112000*(u+v+c+d) > 5000, 'map separation')
    return blocks, accepted


def replay(times, bits, priors, lag, cap):
    """Re-scan the prefix, independent of any rolling buffer or released counts."""
    records = []
    for i, now in enumerate(times):
        indexes = [j for j in range(i) if now-times[j] > 1+lag]
        if cap is not None:
            indexes = indexes[-cap:]
        n, s = len(indexes), sum(bits[j] for j in indexes)
        p, q = priors[i]
        # Re-express as the history mean shrunk toward each prior.
        weight = 2/(n+2)
        pred = {k: s/(n+2) + weight*prior for k, prior in
                zip(ARMS[:4], (p, .5, SOURCE, q))}
        pred['p'] = p
        records.append({'n': n, 's': s, 'pred': pred})
    return records


def reconstruct(blocks, accepted, forecasts):
    out = {mode: {} for mode in REGIMES}
    for site, rows in blocks.items():
        times = [r['when'] for r in rows]
        bits = [accepted[r['key']] for r in rows]
        priors = [(forecasts[r['key']]['p'], forecasts[r['key']]['q']) for r in rows]
        for mode, (lag, cap) in REGIMES.items():
            out[mode][site] = replay(times, bits, priors, lag, cap)
    return out


def compare_forecasts(blocks, pred, reference):
    check({r['key'] for block in blocks.values() for r in block} == set(reference),
          'forecast key mismatch')
    error = 0.
    for site, block in blocks.items():
        for i, row in enumerate(block):
            ref = reference[row['key']]
            check(set(ref) == set(REGIMES), 'forecast regimes mismatch')
            for mode, value in ref.items():
                audit = pred[mode][site][i]
                check(all(audit[k] == count(value[k]) for k in ('n','s')),
                      'decision history mismatch')
                for a in ARMS[:4]:
                    error = max(error, abs(audit['pred'][a] - number(value[a], 0, 1)))
    check(error <= 1e-14, 'forecast probability mismatch')
    return error


def label(row, m, bit):
    if not bit:
        return 0, False
    dist = GEO.inv(row['lon'], row['lat'], m['pred_lon'], m['pred_lat'])[2]
    check(math.isfinite(dist), 'geodesic failure')
    return int(dist <= 100), 75 <= dist <= 125


def attach(blocks, accepted, matches, pred):
    for site, block in blocks.items():
        for i, row in enumerate(block):
            k = row['key']
            y, uncertain = label(row, matches[k], accepted[k])
            for mode in pred.values():
                mode[site][i].update(rank=i+1, y=y, uncertain=uncertain, a=accepted[k])


def gain(r, comp, y):
    # Difference of squared errors expanded for independent paired arithmetic.
    b, u = r['pred'][comp], r['pred']['u']
    return (b-u)*(b+u-2*y)


def contrast(rows, comp):
    observed, lower, upper = [], [], []
    for r in rows:
        d = gain(r, comp, r['y'])
        choices = [gain(r, comp, y) for y in (0,1)] if r['uncertain'] else [d]
        observed.append(d)
        lower.append(min(choices))
        upper.append(max(choices))
    return dict(gain=mean(observed), lower=mean(lower), upper=mean(upper))


def summarize(rows):
    if not rows:
        return None
    hist = Counter(r['n'] for r in rows)
    return {
        'calls': len(rows), 'accepted': sum(r['a'] for r in rows),
        'start': rows[0].get('rank'), 'end': rows[-1].get('rank'),
        'successes': sum(r['y'] for r in rows), 'ambiguous': sum(r['uncertain'] for r in rows),
        'n_frequency': dict(hist), 'n_mean': mean(r['n'] for r in rows),
        'brier': {a: mean((r['y']-r['pred'][a])**2 for r in rows) for a in ARMS},
        'versus': {a: contrast(rows, a) for a in ARMS[1:]}
    }


def pool(parts):
    if not all(parts):
        return None
    return {
        'n_mean': mean(r['n_mean'] for r in parts),
        'brier': {a: mean(r['brier'][a] for r in parts) for a in ARMS},
        'versus': {a: {m: mean(r['versus'][a][m] for r in parts)
                       for m in ('gain', 'lower', 'upper')} for a in ARMS[1:]}
    }


def strata(rows):
    warm = [r for r in rows if r['n'] > 0]
    return {
        'all': rows, 'early': rows[:5], 'later': rows[5:],
        'first_history': warm[:5],
        'cold': [r for r in rows if not r['n']],
        '1-4': [r for r in rows if 1 <= r['n'] <= 4],
        '5-19': [r for r in rows if 5 <= r['n'] <= 19],
        '20': [r for r in rows if r['n'] == 20],
        'over20': [r for r in rows if r['n'] > 20]
    }


def verdict(parts, bound):
    if not all(parts):
        return None
    wins = {a: all(r['versus'][a][bound] > 0 for r in parts) for a in ARMS[1:]}
    wins['beyond_controls'] = all(wins[a] for a in ('h','v','g'))
    return wins


def report(regions):
    series = {s: strata(regions[s]) for s in SITES}
    out = {}
    for window in series[SITES[0]]:
        named = {s: summarize(series[s][window]) for s in SITES}
        parts = list(named.values())
        complete = window != 'first_history' or all(r and r['calls']==5 for r in parts)
        out[window] = {
            'sites': named, 'equal_region': pool(parts) if complete else None,
            'omit': {s: pool([named[t] for t in SITES if t != s]) if complete else None for s in SITES},
            'win': verdict(parts, 'gain') if complete else None,
            'robust': verdict(parts, 'lower') if complete else None
        }
    out['early_dominates'] = out['early']['win']['h'] and all(
        out['early']['sites'][s]['versus']['h']['gain'] >
        out['later']['sites'][s]['versus']['h']['gain'] for s in SITES)
    out['early_dominates_robust'] = out['early']['robust']['h'] and all(
        out['early']['sites'][s]['versus']['h']['lower'] >
        out['later']['sites'][s]['versus']['h']['upper'] for s in SITES)
    # One anonymous loss record per early opportunity. Never include raw identifiers.
    out['opening'] = {s: [dict(rank=i, n=r['n'], brier=summarize([r])['brier'])
                          for i, r in enumerate(regions[s][:5], 1)] for s in SITES}
    out['opening_means'] = [pool([summarize([regions[s][i]]) for s in SITES]) for i in range(5)]
    return out


def evaluate(root, kit):
    seal, (roster, forecasts, matches, reference) = load_seal(root, kit)
    blocks, accepted = validate(roster, forecasts, matches)
    forecasts2 = reconstruct(blocks, accepted, forecasts)
    digest = sha(json.dumps(forecasts2, sort_keys=True, allow_nan=False).encode())
    error = compare_forecasts(blocks, forecasts2, reference)
    attach(blocks, accepted, matches, forecasts2)
    results = {mode: report(sites) for mode, sites in forecasts2.items()}
    check(sha((root/'chain.json').read_bytes()) == seal, 'changed seal')
    return dict(chain_sha256=seal, audit_prediction_sha256=digest,
                max_prediction_delta=error, results=results)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--run', type=Path, required=True)
    cli.add_argument('--kit', type=Path, default=Path(__file__).resolve().parents[2]/'kit')
    args = cli.parse_args()
    try:
        output = evaluate(args.run, args.kit)
    except (ValueError, ArithmeticError, OSError, TypeError, KeyError, IndexError) as exc:
        message = str(exc) if type(exc) is ValueError else type(exc).__name__
        raise SystemExit('Verification failed: '+message) from None
    print(json.dumps(output, allow_nan=False, sort_keys=True, indent=2))
