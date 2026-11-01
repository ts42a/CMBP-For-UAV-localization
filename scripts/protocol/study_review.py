"""Collect paired uncertainty, leakage controls, failures and ground-truth sensitivity.

This report runs only after the requested full analyses. It reports unsupported
hypotheses and failed controls explicitly and never declares submission readiness.
"""
from __future__ import annotations
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'scripts/localization'),str(ROOT/'scripts/predictor')]
from integrity import atomic_json, read_csv, sha256, key
from paired_contrasts import contrast
from hypothesis_report import decide
from full_study_report import full_scope, validate_labels, validate_cell_grid


def paired_review(frame):
    specs=[(('M3_dino_distinct','raw'),('M1_texture','raw'),'auroc'),
           (('M2_dino','cal_v2_fe'),('M2_dino','raw'),'brier'),
           (('M2_dino','cal_v2_fe'),('M2_dino','raw'),'log_loss')]
    values=[contrast(frame,a,b,m) for a,b,m in specs]
    return {'contrasts':values,'H2':decide(values[:1],'H2',True),'H3':decide(values[1:],'H3',True)}


def failure_summary(rows):
    by_region={}
    for region in sorted({r['region'] for r in rows}):
        subset=[r for r in rows if r['region']==region]
        counts=Counter(r['outcome_primary'] for r in subset)
        errors=[float(r['geodesic_error_m']) for r in subset if r['accepted']=='1']
        by_region[region]={'attempts':len(subset),'outcomes':dict(counts),
                           'accepted_correct_fraction':counts['accepted_correct']/len(subset),
                           'accepted_error_m_p50_p95':np.quantile(errors,[.5,.95]).tolist() if errors else None}
    incorrect=sorted((r for r in rows if r['outcome_primary']=='accepted_incorrect'),key=lambda r:float(r['geodesic_error_m']),reverse=True)
    return {'per_region':by_region,'largest_accepted_errors_for_inspection':[
        {'key':list(key(r)),'error_m':float(r['geodesic_error_m']),'pred_lat':r['pred_lat'],'pred_lon':r['pred_lon']} for r in incorrect[:20]],
        'case_selection':'Largest registered error among accepted incorrect fixes; descriptive examples, not an unbiased error-rate estimate.',
        'interpretation':'Accepted incorrect fixes can reflect matcher error, ground-truth error or both; this report does not relabel them.'}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('run_dir',type=Path);args=parser.parse_args()
    run=args.run_dir.resolve();scope=full_scope(run)
    if not scope['full_data']:raise ValueError('Full study review requires complete geographic coverage')
    for source in ('real','synthetic'):validate_labels(run,source)
    paths=[run/'reports/local_v5_summary.json',run/'h1/summary.json',run/'reports/paired.json',
           run/'reports/hypotheses.json',run/'reports/local_label_noise_bound.json',run/'replay/summary.json',
           run/'noise_bound/registered/metrics_per_fold.csv',run/'noise_bound/upper/metrics_per_fold.csv']
    predictor,h1,paired,hypotheses,noise,replay=[json.loads(p.read_text()) for p in paths[:6]]
    validate_cell_grid(replay['cells'])
    for model in ('M0_constant','M1_texture','M2_dino','M3_dino_distinct'):
        if model+'|raw' not in predictor['models']:raise ValueError('Missing predictor baseline: '+model)
    leakage=predictor['leakage_control_auroc']
    if leakage['permutations']!=20 or not np.isfinite(leakage['macro_mean']):raise ValueError('Incomplete leakage control')
    if predictor['shuffle_control_auroc']['permutations']!=20:raise ValueError('Incomplete confound diagnostic')
    if not predictor.get('sensitivity_quality_excluded'):raise ValueError('Frame-quality sensitivity is missing')
    bounds={name:paired_review(pd.read_csv(path)) for name,path in zip(('registered','upper'),paths[6:])}
    flips=[name for name in ('H2','H3') if bounds['registered'][name]['verdict']!=bounds['upper'][name]['verdict']]
    failures={source:failure_summary(read_csv(run/f'labels_{source}/outcomes.csv')) for source in ('real','synthetic')}
    limits=['Evidence is conditional on the tested dataset and frozen localizer.',
            'Repeated attempts within frames and regions are dependent; paired geographic-group intervals are reported.',
            'Recorded-route replay with simulated drift does not establish real-flight navigation performance.',
            'Protocol amendments and CPU validation limitations must be reported with their actual chronology.']
    if not leakage['pass']:limits.append('Global label-permutation leakage control failed: investigate before interpreting model gains.')
    for name in ('H1','H2','H3'):
        if hypotheses[name]['verdict']!='pass':limits.append(name+' did not meet its declared support criteria; do not claim its proposed improvement.')
    if not replay['h4_primary']['supported']:limits.append('H4 primary interval does not establish a scheduling improvement.')
    if flips:limits.append('H2/H3 support is sensitive to the extreme accepted-fix label-noise bound: '+', '.join(flips))
    record={'review_complete':True,'submission_ready':False,'scope':scope,
            'scientific_controls_passed':bool(leakage['pass']),
            'leakage_control':leakage,'confound_diagnostic':predictor['shuffle_control_auroc'],
            'H1':{'contrast':h1['contrast'],'excluding_development_group':h1['excluding_G2'],'decision':hypotheses['H1']},
            'H2_H3':{'contrasts':paired['contrasts'],'decisions':{name:hypotheses[name] for name in ('H2','H3')}},
            'H4':{'primary':replay['h4_primary'],'secondary':replay['h4_secondary'],'cells':len(replay['cells'])},
            'ground_truth_sensitivity':{'label_noise_bound':noise,'paired_intervals':bounds,'decision_changes':flips,
                                       'frame_quality_excluded':predictor['sensitivity_quality_excluded']},
            'failure_cases':failures,'conclusion_limits':limits,
            'input_sha256':{str(p.relative_to(run)):sha256(p) for p in paths}}
    atomic_json(run/'reports/scientific_review.json',record)
    print('Scientific review written; inspect intervals, controls, sensitivity and limitations before conclusions.')
    return 0


if __name__=='__main__':raise SystemExit(main())
