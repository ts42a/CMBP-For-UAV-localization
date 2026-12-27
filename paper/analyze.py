"""Supplementary analyses added after full real labelling; no registered rules change."""
from __future__ import annotations
import itertools
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'scripts/predictor'), str(ROOT/'scripts/localization'), str(ROOT/'scripts/protocol')]
from evaluate_predictors import Data, metrics
from frame_exclusions import load_frame_exclusions
from paired_contrasts import contrast
from hypothesis_report import decide
from runtime_config import SETTINGS, logistic_options
from integrity import sha256, validate_outcomes, read_csv

RUN = ROOT/'results/full/mac_cpu_run_100pct_seed20261014'
OUT = ROOT/'paper/results'


def sign_flip(delta):
    """Exact two-sided group sign randomization; assumes sign exchangeability under H0."""
    delta = np.asarray(delta, dtype=float)
    if not len(delta) or not np.isfinite(delta).all():
        raise ValueError('Sign-flip test requires finite paired differences')
    null = np.asarray(list(itertools.product((-1, 1), repeat=len(delta)))) @ delta / len(delta)
    return {'two_sided_p': float(np.mean(np.abs(null) >= abs(delta.mean())-1e-14)),
            'assignments': len(null), 'assumption': 'Independent group sign exchangeability under the null; exploratory, no multiplicity adjustment.'}


def paired_details(df, left, right, metric):
    result = contrast(df, left, right, metric)
    a = df[(df.model == left[0]) & (df.variant == left[1])].set_index('fold')[metric]
    b = df[(df.model == right[0]) & (df.variant == right[1])].set_index('fold')[metric]
    d = (a-b).dropna().sort_index()
    higher = metric in ('auroc', 'pr_auc')
    favour = d if higher else -d
    result.update(per_group=d.to_dict(), favour_left=int((favour > 0).sum()),
                  favour_right=int((favour < 0).sum()), ties=int((favour == 0).sum()),
                  sign_flip=sign_flip(d.to_numpy()))
    return result


def geometry_baseline():
    data = Data(RUN/'features_real')
    excluded, _ = load_frame_exclusions('results/stage5/pilot/outcomes.csv', ROOT)
    headline = np.array([(r, f) not in excluded for r, f in zip(data.df.region, data.df.filename)])
    records, predictions = [], []
    for group in sorted(set(data.group)):
        tr = data.group != group
        te = (data.group == group) & headline
        assert not np.any(tr & te)
        scaler = StandardScaler().fit(data.extra[tr])
        if len(np.unique(data.y[tr])) < 2:
            p = np.full(te.sum(), data.y[tr].mean())
        else:
            model = LogisticRegression(**logistic_options(SETTINGS['model_c'], SETTINGS['model_iterations']))
            model.fit(scaler.transform(data.extra[tr]), data.y[tr])
            p = model.predict_proba(scaler.transform(data.extra[te]))[:, 1]
        records.append({'fold': group, 'model': 'G_geometry_posthoc', 'variant': 'raw', **metrics(data.y[te], p)})
        for i, prob in zip(np.flatnonzero(te), p):
            predictions.append({**data.df.iloc[i][['region','filename','radius_m','offset_k']].to_dict(),
                                'fold': group, 'label': int(data.y[i]), 'p_raw': float(prob)})
    pd.DataFrame(records).to_csv(OUT/'geometry_metrics.csv', index=False)
    pd.DataFrame(predictions).to_csv(OUT/'geometry_predictions.csv', index=False)
    return {'status': 'Added after full real outcomes; supplementary, not registered',
            'features': ['log(search radius)', 'window tile count'],
            'fit': 'Source-only StandardScaler and fixed C=1 logistic regression; all source rows used, pilot frames excluded only from test scoring; no tuning or calibration.',
            'per_group': records,
            'macro': pd.DataFrame(records)[['auroc','pr_auc','brier','log_loss','ece']].mean().to_dict()}


def outcome_counts():
    path = RUN/'labels_real/outcomes.csv'
    validate_outcomes(read_csv(path))
    rows = pd.read_csv(path, dtype={'region': str, 'group_7': str})
    excluded, _ = load_frame_exclusions('results/stage5/pilot/outcomes.csv', ROOT)
    headline = rows.loc[[(r, f) not in excluded for r, f in zip(rows.region, rows.filename)]]
    def count(df):
        ac = int((df.outcome_primary == 'accepted_correct').sum())
        ai = int((df.outcome_primary == 'accepted_incorrect').sum())
        return {'attempts': len(df), 'frames': len(df[['region','filename']].drop_duplicates()),
                'AC': ac, 'AI': ai, 'REJ': len(df)-ac-ai, 'AC_rate': ac/len(df),
                'AI_rate': ai/len(df), 'accepted_precision': ac/(ac+ai) if ac+ai else None,
                'AI_among_accepted': ai/(ac+ai) if ac+ai else None,
                'secondary_rates': {str(t): float(((df.accepted == 1) & (df.geodesic_error_m <= t)).mean()) for t in (25,50,100)}}
    return {'outcomes_sha256': sha256(path), 'full': count(rows), 'headline': count(headline),
            'headline_groups': {g: count(d) for g,d in headline.groupby('group_7')},
            'full_groups': {g: count(d) for g,d in rows.groupby('group_7')}}


def per_region_calibration(predictions):
    """Describe existing group-held-out probabilities by region, without refitting."""
    if not pd.api.types.is_bool_dtype(predictions['in_headline']):
        raise ValueError('Headline membership must be boolean')
    rows = predictions.loc[predictions.in_headline & predictions.model.isin(
        ['M0_constant', 'M1_texture', 'M2_dino', 'M3_dino_distinct'])].copy()
    keys = ['region', 'filename', 'radius_m', 'offset_k', 'model']
    if rows.empty or rows.duplicated(keys).any():
        raise ValueError('Empty or duplicate regional prediction rows')
    if not (rows.fold == rows.group_7).all() or (rows.groupby('region').fold.nunique() != 1).any():
        raise ValueError('Each region must retain its original held-out group')
    records = []
    for (region, model), part in rows.groupby(['region', 'model'], sort=True):
        y = part.label.to_numpy(int)
        if not np.isin(y, [0, 1]).all():
            raise ValueError('Invalid prediction labels')
        variants = [('raw', 'p_raw')]
        if model != 'M0_constant':
            variants += [('cal_v1_registered', 'p_cal_v1'), ('cal_v2_fe', 'p_cal_fe')]
        for variant, column in variants:
            p = part[column].to_numpy(float)
            if not np.isfinite(p).all() or ((p < 0) | (p > 1)).any():
                raise ValueError('Missing or invalid held-out probabilities')
            records.append({'region': region, 'fold': part.fold.iloc[0], 'model': model,
                            'variant': variant, 'frames': int(part.filename.nunique()),
                            'mean_probability': float(p.mean()),
                            'mean_probability_minus_prevalence': float(p.mean() - y.mean()),
                            **metrics(y, p)})
    return records


def main():
    df = pd.read_csv(OUT/'predictors/metrics_per_fold.csv')
    regional = per_region_calibration(pd.read_csv(OUT/'predictors/predictions.csv', dtype={'region': str}))
    regional_df = pd.DataFrame(regional)
    # Additive scores must recover the existing group scores with attempt weighting.
    for (fold, model, variant), part in regional_df.groupby(['fold', 'model', 'variant']):
        expected = df[(df.fold == fold) & (df.model == model) & (df.variant == variant)].iloc[0]
        if part.n.sum() != expected['n']:
            raise ValueError('Regional counts differ from headline group counts')
        for score in ('brier', 'log_loss'):
            if not np.isclose(np.average(part[score], weights=part.n), expected[score], atol=1e-12, rtol=0):
                raise ValueError('Regional scores differ from frozen group scores')
    regional_df.to_csv(OUT/'per_region_calibration.csv', index=False)
    specs = [(('M2_dino','raw'),('M1_texture','raw'),'auroc'),
             (('M3_dino_distinct','raw'),('M2_dino','raw'),'auroc'),
             (('M3_dino_distinct','raw'),('M1_texture','raw'),'auroc'),
             (('M2_dino','cal_v2_fe'),('M2_dino','raw'),'brier'),
             (('M2_dino','cal_v2_fe'),('M2_dino','raw'),'log_loss')]
    results = {name: [paired_details(frame, a,b,m) for a,b,m in specs]
               for name,frame in [('all_groups',df),('excluding_G2',df[df.fold != 'G2'])]}
    # RQ1: do map features add discrimination beyond search geometry alone? Post hoc, descriptive.
    geometry = geometry_baseline()
    with_geometry = pd.concat([df, pd.DataFrame(geometry['per_group'])], ignore_index=True)
    rq1_specs = [((m, 'raw'), ('G_geometry_posthoc', 'raw'), 'auroc') for m in ('M1_texture', 'M2_dino', 'M3_dino_distinct')]
    rq1 = {name: [paired_details(frame, a, b, m) for a, b, m in rq1_specs]
           for name, frame in [('all_groups', with_geometry), ('excluding_G2', with_geometry[with_geometry.fold != 'G2'])]}
    specs_all = specs + rq1_specs
    results_all = {name: results[name] + rq1[name] for name in results}
    summaries, group_rows = [], []
    for population, comparisons in results_all.items():
        for (left, right, metric), comparison in zip(specs_all, comparisons):
            key = {'population': population, 'left_model': left[0], 'left_variant': left[1],
                   'right_model': right[0], 'right_variant': right[1], 'metric': metric}
            summaries.append({**key, 'mean_left_minus_right': comparison['difference'],
                              'ci95_lower': comparison['ci95'][0], 'ci95_upper': comparison['ci95'][1],
                              'groups_favour_left': comparison['favour_left'],
                              'groups_favour_right': comparison['favour_right'], 'ties': comparison['ties'],
                              'exact_sign_flip_p': comparison['sign_flip']['two_sided_p']})
            for group, difference in comparison['per_group'].items():
                group_rows.append({**key, 'group': group, 'left_minus_right': difference})
    pd.DataFrame(summaries).to_csv(OUT/'supplementary_contrasts.csv', index=False)
    pd.DataFrame(group_rows).to_csv(OUT/'supplementary_group_differences.csv', index=False)
    registered = json.loads((OUT/'paired.json').read_text())['contrasts']
    decisions = {'H2': decide(registered[:1], 'H2', True), 'H3': decide(registered[1:], 'H3', True),
                 'H1': {'verdict': 'future_work'}, 'H4': {'verdict': 'future_work'}}
    noise = {}
    for name in ('registered','upper'):
        frame = pd.read_csv(OUT/f'noise_bound/{name}/metrics_per_fold.csv')
        values = [contrast(frame,a,b,m) for a,b,m in specs[2:]]
        noise[name] = {'contrasts': values, 'H2': decide(values[:1],'H2',True), 'H3': decide(values[1:],'H3',True)}
    report = {'scope': 'RQ1/RQ2; supplementary comparisons do not change hypothesis_decisions_v1',
              'chronology': 'Decision rules declared 2026-10-14 after full labelling began; supplementary analyses added after full real labels.',
              'paired_supplementary': results,
              'per_region_calibration': {
                  'status': 'Descriptive regional breakdown added 2026-10-18; no refitting or new decision rule',
                  'population': 'Headline attempts only; region 07 and pilot test frames excluded',
                  'interpretation': 'Regions within a held-out group share the same fitted predictor and calibrator. The inferential unit remains the seven groups, not the ten regions.',
                  'rows': regional},
              'rq1_map_vs_geometry': {'status': 'Added after full real outcomes; descriptive, no decision rule',
                                      'contrasts': rq1},
              'decisions': decisions, 'noise_sensitivity': noise,
              'geometry_baseline': geometry, 'counts': outcome_counts(),
              'inputs_sha256': {str(p.relative_to(ROOT)): sha256(p) for p in
                               [OUT/'predictors/metrics_per_fold.csv', OUT/'predictors/predictions.csv', OUT/'paired.json', ROOT/'configs/hypothesis_decisions_v1.yaml']}}
    (OUT/'paper_analysis.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    print(json.dumps(decisions, indent=2))


if __name__ == '__main__':
    main()
