"""Compare the independent replay to every field of a sealed score report."""
import argparse
from datetime import datetime
import json
import math
from pathlib import Path

from verify import SITES, ARMS, REGIMES, LOCK, evaluate, sha, check, decode

WINDOWS = {'all':'all', 'first5':'early', 'later':'later', 'first5_returned':'first_history',
           'cold':'cold', 'n1_4':'1-4', 'n5_19':'5-19', 'n20':'20', 'n_over20':'over20'}


def compact(part):
    if part is None:
        return None
    flat = {'n_mean':part['n_mean'], **{'loss_'+a:part['brier'][a] for a in ARMS}}
    for a in 'hvg':
        v = part['versus'][a]
        flat.update({'gain_'+a:v['gain'], 'min_'+a:v['lower'], 'max_'+a:v['upper']})
    if 'calls' in part:
        flat.update(count=part['calls'], accepted=part['accepted'], correct=part['successes'],
                    ambiguous=part['ambiguous'], rank_start=part['start'], rank_end=part['end'],
                    n_min=min(map(int, part['n_frequency'])), n_max=max(map(int, part['n_frequency'])))
    return flat


def gate(flags):
    return dict(all_controls=flags['beyond_controls'], **{a:flags[a] for a in 'hvg'})


def project(audit):
    output = {}
    for mode in REGIMES:
        groups = audit['results'][mode]
        converted = {}
        for window, section in WINDOWS.items():
            group = groups[section]
            flags = None if group['win'] is None else {
                'gain':gate(group['win']), 'min':gate(group['robust'])}
            converted[window] = {
                'sites':{s:compact(group['sites'][s]) for s in SITES},
                'equal_region':compact(group['equal_region']),
                'omit':{s:compact(group['omit'][s]) for s in SITES}, 'gates':flags}
        converted['first5']['greater_than_later'] = {
            s:groups['early']['sites'][s]['versus']['h']['gain'] >
              groups['later']['sites'][s]['versus']['h']['gain'] for s in SITES}
        converted['first5']['helps_most'] = groups['early_dominates']
        converted['first5']['by_rank'] = [
            {'rank':i+1, 'n':{s:groups['opening'][s][i]['n'] for s in SITES},
             'across_regions':compact(groups['opening_means'][i])} for i in range(5)]
        output[mode] = converted
    return output


def compare_tree(a, b, path='report'):
    """Require exact types for counts, gates, and missing values. Never echo data values."""
    if isinstance(a, (dict,list)):
        check(type(a) is type(b), path+' container')
        if isinstance(a, dict):
            check(a.keys() == b.keys(), path+' fields')
            indices = list(a)
        else:
            check(len(a)==len(b), path+' length')
            indices = list(range(len(a)))
        pieces = [compare_tree(a[k], b[k], path+'.'+str(k)) for k in indices]
        return sum(n for n,_ in pieces), max((e for _,e in pieces), default=0.)
    if type(a) is float:
        check(type(b) in (int,float) and math.isfinite(b), path+' numeric value')
        error = abs(a-b)
        check(error <= 5e-14, path+' precision')
        return 1,error
    check(type(a) is type(b) and a==b, path+' exact value')
    return 1,0.


def audit_chain(run, kit, independent):
    links = {p:(run/(p+'-lock.json')).read_bytes()
             for p in ('input','forecast','match','prediction','score')}
    meta = {p:decode(v) for p,v in links.items()}
    stages = list(links)
    for before,after in zip(stages, stages[1:]):
        check(meta[after][before+'_lock'] == sha(links[before]), 'broken receipt chain')
    ts = [datetime.fromisoformat(decode((kit/'LOCK.json').read_bytes())['utc'])]
    ts.extend(datetime.fromisoformat(meta[p]['utc']) for p in stages)
    check(all(a<b for a,b in zip(ts,ts[1:])), 'phase order')
    chain = (run/'chain.json').read_bytes()
    check(sha(chain)==independent['chain_sha256']==meta['prediction']['chain'], 'chain digest')
    records = decode(chain)
    evidence = meta['input']['evidence']
    check(evidence['lock']==LOCK and evidence['roster']==records['roster.json'], 'input seal')
    for script in ('PROTOCOL.md','LOCK.json','run.py','score.py','maps.py','flight_data.py'):
        check(sha((kit/script).read_bytes()) == evidence['code'][script], 'evaluation code digest')
    check(meta['forecast']['forecasts']==records['forecast.json'], 'forecast seal')
    check(meta['match']['matches']==records['matches.json'], 'match seal')
    raw = (run/'results.json').read_bytes()
    check(meta['score']['results']==sha(raw), 'report seal')
    n, e = compare_tree(project(independent),decode(raw))
    return dict(chain_sha256=sha(chain), score_receipt_sha256=sha(links['score']),
                score_sha256=sha(raw), prediction_delta=independent['max_prediction_delta'],
                score_fields=n, max_score_delta=e, strict_checks='PASS')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--run', type=Path, required=True)
    cli.add_argument('--kit', type=Path, default=Path(__file__).resolve().parents[2]/'kit')
    args = cli.parse_args()
    independent = evaluate(args.run, args.kit)
    print(json.dumps(audit_chain(args.run,args.kit,independent),indent=2,sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, ArithmeticError, OSError, TypeError, KeyError, IndexError) as exc:
        msg = str(exc) if type(exc) is ValueError else type(exc).__name__
        raise SystemExit('Report verification failed: '+msg) from None
