"""Verify full-data coverage and the complete live replay sweep; report scientific results honestly."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'scripts/localization'), str(ROOT / 'scripts/protocol')]
from integrity import atomic_json, digest, key, read_csv, sha256, validate_outcomes

REGIONS = {'01', '02', '03', '04', '05', '06', '08', '09', '10', '11'}
POLICIES = {'P0_equal', 'P1_random', 'P2_texture', 'P3_uncalibrated', 'P4_calibrated', 'P5_untuned_product', 'P6_oracle'}


def full_scope(run, root=ROOT):
    run, root = Path(run), Path(root)
    plan = json.loads((run / 'run_plan.json').read_text())
    selection = json.loads((run / 'frames.json').read_text())
    identity = plan['identity']
    if identity['mode'] != 'full':
        return {'full_data': False, 'scope': 'local development sample; exploratory only'}
    expected = {(r['region_folder'], r['filename']) for r in read_csv(root / 'datasets/manifests/manifest.csv') if r['region_folder'] in REGIONS}
    selected = [(r['region'], r['filename']) for r in selection['frames']]
    if (len(expected) != 6744 or len(selected) != len(set(selected)) or set(selected) != expected
            or selection['selected_frames'] != len(expected) or selection['eligible_frames'] != len(expected)
            or digest(selection) != identity['selection_sha256'] or identity.get('skip_replay')):
        raise ValueError('Full study selection or replay scope is incomplete')
    receipt = json.loads((run / 'backend_validation.json').read_text())
    if receipt.get('pass') is not True or digest({k: v for k, v in receipt.items() if k != 'checked_utc'}) != identity.get('backend_validation_sha256'):
        raise ValueError('Backend validation receipt is absent or changed')
    backend = identity.get('backend')
    if backend not in ('mac-cpu', 'rtx4080'):
        raise ValueError('Unknown full-study execution backend')
    if backend == 'mac-cpu':
        environment = receipt['execution_identity']
        if any(environment[k] != identity[k] for k in ('source_sha256', 'launcher_sha256')) or environment['configs'] != identity['config_sha256']:
            raise ValueError('Mac validation is for a different source or configuration')
    return {'full_data': True, 'backend': backend,
            'scope': 'full-data evaluation under Mac CPU execution addendum' if backend == 'mac-cpu' else 'full-data evaluation under RTX 4080 acceptance',
            'validation_scope': receipt.get('validation_scope', 'historical outcome and accepted-position agreement'),
            'historical_position_agreement': receipt.get('historical_position_agreement', 'checked against historical reference'),
            'execution_addendum': receipt.get('execution_addendum')}


def validate_labels(run, source, root=ROOT):
    import yaml
    run, root = Path(run), Path(root)
    plan = json.loads((run / 'run_plan.json').read_text())
    selection = json.loads((run / 'frames.json').read_text())
    prereg = yaml.safe_load((root / 'configs/preregistration_v1.yaml').read_text())
    variant = 'prior' if source == 'real' else 'syn_prior'
    expected = {(r['region'], r['filename'], variant, str(radius), str(offset)) for r in selection['frames']
                for radius in prereg['search_window']['radii_m'] for offset in range(prereg['prior_offset']['offsets_per_frame_per_radius'])}
    folder = run / f'labels_{source}'
    rows = read_csv(folder / 'outcomes.csv')
    identity = {'variant': variant, 'config_sha256': sha256(root / prereg['inputs']['frozen_matcher']),
                'prereg_sha256': sha256(root / 'configs/preregistration_v1.yaml'), 'accept_rule': prereg['accept_rule']['selected']}
    if validate_outcomes(rows, identity) != expected:
        raise ValueError(f'{source}: incomplete full-study attempt grid')
    producer = json.loads((folder / 'run_manifest.json').read_text())
    if producer['experiment']['source_sha256'] != plan['identity']['source_sha256']:
        if source!='real' or not plan['identity'].get('repair_receipt_sha256'):
            raise ValueError(f'{source}: label producer differs from full-study source')
        from repair_full_run import verify_repair
        verify_repair(run,plan['identity'],root)
    result = {'frames': len(selection['frames']), 'attempts': len(rows), 'exact_grid': True,
              'outcomes_sha256': sha256(folder / 'outcomes.csv')}
    if source == 'real' and plan['identity']['backend'] == 'mac-cpu':
        from geo_utils import geodesic_m
        receipt = json.loads((run / 'backend_validation.json').read_text())
        reference = Path(receipt['benchmark_directory']) / 'first/outcomes.csv'
        if sha256(reference) != receipt['inputs_sha256']['first/outcomes.csv']:
            raise ValueError('Mac benchmark reference changed after launch')
        actual = {key(r): r for r in rows}
        positions = []
        for ref in read_csv(reference):
            row = actual[key(ref)]
            if row['outcome_primary'] != ref['outcome_primary']:
                raise ValueError('Full labels disagree with the accepted Mac benchmark')
            if row['accepted'] == ref['accepted'] == '1':
                positions.append(geodesic_m(float(row['pred_lon']), float(row['pred_lat']), float(ref['pred_lon']), float(ref['pred_lat'])))
        if not positions or sum(d <= 5 for d in positions) < .95 * len(positions):
            raise ValueError('Full labels do not reproduce Mac benchmark accepted positions')
        result['mac_benchmark_overlap'] = {'attempts': 180, 'outcome_disagreements': 0,
                                          'both_accepted': len(positions), 'positions_within_5m': sum(d <= 5 for d in positions)}
    return result


def validate_cell_grid(cells):
    from run_replay import full_cells
    expected = set(full_cells())
    got = [(r['level'], r['budget'], r['seed']) for r in cells]
    if len(got) != 80 or len(set(got)) != 80 or set(got) != expected:
        raise ValueError('Full study requires exactly all 80 declared replay cells')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_dir', type=Path)
    args = parser.parse_args()
    run = args.run_dir.resolve()
    scope = full_scope(run)
    if not scope['full_data']:
        raise ValueError('This report requires a validated full-data study')
    labels = {source: validate_labels(run, source) for source in ('real', 'synthetic')}
    from run_replay import cell_identity, completion_valid
    replay = json.loads((run / 'replay/summary.json').read_text())
    validate_cell_grid(replay['cells'])
    reviewed = 0
    for cell in replay['cells']:
        summary = Path(cell['summary']).resolve()
        if not summary.is_relative_to(run / 'replay'):
            raise ValueError('Replay summary escaped the run folder')
        identity = cell_identity(run / 'frames.json', run / 'features_real', cell['level'], cell['budget'], cell['seed'], True, run / 'replay/live_cache')
        if not completion_valid(summary.parent, identity):
            raise ValueError('Incomplete or changed replay cell: ' + str(summary.parent))
        value = json.loads(summary.read_text())
        pairs = [(r['region'], r['policy']) for r in value['results']]
        if len(pairs) != 70 or set(pairs) != {(r, p) for r in REGIONS for p in POLICIES}:
            raise ValueError('Replay cell is missing a region or policy')
        for region in REGIONS:
            for policy in POLICIES - {'P0_equal', 'P1_random'}:
                a = json.loads((summary.parent / f'{region}_{policy}.json').read_text())
                b = json.loads((summary.parent / f'{region}_{policy}_matched_equal.json').read_text())
                if a['metrics']['attempts'] != b['metrics']['attempts']:
                    raise ValueError('Replay comparison is not matched by actual attempts')
            for length in (5, 10, 20):
                for policy in POLICIES - {'P6_oracle'}:
                    stress = json.loads((summary.parent / f'{region}_{policy}_stress{length}.json').read_text())
                    if stress['metrics']['attempts'] != stress['matched_equal_metrics']['attempts']:
                        raise ValueError('Stress comparison is not matched by actual attempts')
        reviewed += 1
    hypotheses = json.loads((run / 'reports/hypotheses.json').read_text())
    fidelity = json.loads((run / 'reports/fidelity.json').read_text())
    review=json.loads((run/'reports/scientific_review.json').read_text())
    if not review.get('review_complete'):raise ValueError('Scientific review is incomplete')
    record = {'scientific_controls_passed':review['scientific_controls_passed'],
              'conclusion_limits':review['conclusion_limits'],'execution_complete': True, 'submission_ready': False, 'scope': scope,
              'labels': labels, 'replay_cells_verified': reviewed, 'replay_outcome_source': 'A_live',
              'H1_H2_H3': {k: hypotheses[k] for k in ('H1', 'H2', 'H3')},
              'H4_primary': replay['h4_primary'], 'H4_secondary': replay['h4_secondary'],
              'hybrid_fidelity_status': fidelity['status'],
              'interpretation': 'Computational coverage validated. Interpret effect sizes, uncertainty, sanity checks, limitations and novelty before submission. Fidelity status does not change the live replay source.',
              'input_sha256': {str(p.relative_to(run)): sha256(p) for p in (run / 'run_plan.json', run / 'frames.json', run / 'replay/summary.json', run / 'reports/hypotheses.json', run / 'reports/fidelity.json', run / 'reports/scientific_review.json')}}
    atomic_json(run / 'reports/study_completion.json', record)
    print('Full study coverage verified: 6744 frames, both 60696-attempt label grids, all 80 live replay cells.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
