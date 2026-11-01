"""Validate the Mac CPU execution addendum for current Mac inference."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from importlib import metadata
import json
from pathlib import Path
import platform
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts/localization'))
from integrity import atomic_json, digest, key, read_csv, semantic_manifest, sha256, source_identity, validate_outcomes
from geo_utils import geodesic_m

CONFIG = 'configs/mac_cpu_execution_v1.json'
DEFAULT_BENCHMARK = ROOT / 'build/mac_cpu_validation_rq12'


def execution_identity(root=ROOT):
    root = Path(root)
    packages = {}
    for line in (root / 'requirements-localization.txt').read_text().splitlines():
        match = re.match(r'^([A-Za-z0-9_.-]+)==([^\s#]+)', line.strip())
        if match:
            name, wanted = match.groups()
            actual = metadata.version(name)
            if actual.split('+')[0] != wanted:
                raise ValueError(f'{name}: {actual} differs from pin {wanted}')
            packages[name] = actual
    return {'system': platform.system(), 'machine': platform.machine(), 'macos': platform.mac_ver()[0],
            'python': platform.python_version(), 'packages': packages, 'source_sha256': source_identity(root),
            'launcher_sha256': sha256(root / 'run_study.py'),
            'configs': {p.name: sha256(p) for p in sorted((root / 'configs').iterdir()) if p.is_file()},
            'dataset_semantic_sha256': semantic_manifest(root / 'datasets/manifests/manifest.csv'),
            'embedding_files': {p.name: sha256(p) for p in sorted((root / 'datasets/cache/embeddings').glob('region*_dinov2_vits14_224.*'))}}


def expected_benchmark(root=ROOT):
    import csv
    from query_select import select_queries
    root = Path(root)
    settings = json.loads((root / CONFIG).read_text())['benchmark']
    manifest = read_csv(root / 'datasets/manifests/manifest.csv')
    frames = []
    for region in settings['regions']:
        rows = sorted((r for r in manifest if r['region_folder'] == region), key=lambda r: int(r['num']))
        frames.extend(select_queries(rows, settings['frames_per_region'], settings['select_seed']))
    expected = {(r['region_folder'], r['filename'], 'prior', str(radius), str(offset)) for r in frames
                for radius in settings['radii_m'] for offset in settings['offsets']}
    truth = {(r['region_folder'], r['filename']): (float(r['lat']), float(r['lon'])) for r in frames}
    config = json.loads((root / CONFIG).read_text())
    source = root / config['reference']['public_primary_labels']
    if sha256(source) != config['reference']['sha256']:
        raise ValueError('Public primary-label reference changed')
    reference = {}
    with source.open(newline='', encoding='utf-8') as stream:
        for r in csv.DictReader(stream):
            if r['protocol_sha256'] != sha256(root / 'configs/predictor_protocol_v3.yaml'):
                raise ValueError('Public reference predictor identity changed')
            attempt = (r['region'], r['filename'], 'prior', r['radius_m'], r['offset_k'])
            label = int(r['label'])
            if label not in (0, 1) or (attempt in reference and reference[attempt] != label):
                raise ValueError('Invalid or inconsistent public primary labels')
            reference[attempt] = label
    if len(expected) != settings['attempts'] or expected - reference.keys():
        raise ValueError('Benchmark grid is incomplete in public reference')
    return expected, {k: reference[k] for k in expected}, truth


def assess(first, repeat, expected, primary, truth, environments, identity, rules):
    """Pure benchmark acceptance; never substitute binary labels for full positions."""
    if not expected or len(expected) != 180 or set(primary) != expected:
        raise ValueError('Exactly 180 planned benchmark keys are required')
    for env in environments:
        if (env.get('system') != 'Darwin' or env.get('machine') != 'arm64'
                or env.get('model_device') != 'cpu' or env.get('model_dtype') != 'torch.float32'
                or env.get('cuda_available') is not False or env.get('device_arg') != 'cpu'
                or env.get('tf32_matmul') is not False or env.get('tf32_cudnn') is not False):
            raise ValueError('Recorded Apple Silicon float32 CPU execution is required')
    maps = []
    for rows in (first, repeat):
        got = validate_outcomes(rows, identity)
        if got != expected:
            raise ValueError('Mac benchmark attempt grid differs from the fixed 180 keys')
        for row in rows:
            if (row['outcome_primary'] == 'accepted_correct') != bool(primary[key(row)]):
                raise ValueError(f'Primary label disagrees with public reference: {key(row)}')
            if row['pred_lat']:
                lat, lon = truth[(row['region'], row['filename'])]
                error = geodesic_m(lon, lat, float(row['pred_lon']), float(row['pred_lat']))
                if abs(error - float(row['geodesic_error_m'])) > .0011:
                    raise ValueError('Recorded geodesic error differs from dataset truth')
        maps.append({key(r): r for r in rows})
    distances = []
    for attempt in expected:
        a, b = maps[0][attempt], maps[1][attempt]
        if a['outcome_primary'] != b['outcome_primary']:
            raise ValueError('Independent Mac benchmark outcomes are not repeatable')
        if any(a[field] != b[field] for field in ('center_lat', 'center_lon', 'offset_east_m', 'offset_north_m')):
            raise ValueError('Independent benchmark queries differ')
        if a['accepted'] == b['accepted'] == '1':
            distances.append(geodesic_m(float(a['pred_lon']), float(a['pred_lat']), float(b['pred_lon']), float(b['pred_lat'])))
    within = sum(d <= rules['repeat_position_tolerance_m'] for d in distances)
    if not distances or within < rules['repeat_position_fraction_min'] * len(distances):
        raise ValueError('Mac repeated accepted-position agreement failed')
    return {'pass': True, 'attempts_per_run': len(expected), 'independent_runs': 2,
            'primary_label_disagreements': 0, 'repeat_outcome_disagreements': 0,
            'both_accepted': len(distances), 'repeat_positions_within_5m': within,
            'repeat_position_max_difference_m': max(distances),
            'validation_scope': 'public primary labels and independent Mac CPU repeatability',
            'historical_position_agreement': 'not established; private historical positions unavailable'}


def check(directory=DEFAULT_BENCHMARK, threads=6, root=ROOT):
    import yaml
    root, folder = Path(root), Path(directory)
    record = {'checked_utc': datetime.now(timezone.utc).isoformat(), 'pass': False, 'backend': 'mac-cpu'}
    try:
        settings = json.loads((root / CONFIG).read_text())
        current = execution_identity(root)
        if current['system'] != 'Darwin' or current['machine'] != 'arm64':
            raise ValueError('Mac CPU backend requires Apple Silicon macOS')
        parent = json.loads((folder / 'run_manifest.json').read_text())
        experiment = {'identity': current, 'threads': threads, 'execution_addendum_sha256': sha256(root / CONFIG)}
        if parent.get('experiment') != experiment or parent.get('experiment_sha256') != digest(experiment):
            raise ValueError('Benchmark code, configuration, data, cache, packages or threads changed; use a new benchmark directory')
        from dino_embedder import verify_model_artifacts
        verify_model_artifacts()
        expected, primary, truth = expected_benchmark(root)
        prereg = yaml.safe_load((root / 'configs/preregistration_v1.yaml').read_text())
        identity = {'config_sha256': sha256(root / prereg['inputs']['frozen_matcher']),
                    'prereg_sha256': sha256(root / 'configs/preregistration_v1.yaml'),
                    'accept_rule': prereg['accept_rule']['selected'], 'variant': 'prior'}
        outcomes, environments, hashes = [], [], {}
        for name in ('first', 'repeat'):
            directory = folder / name
            env = json.loads((directory / 'env.json').read_text())
            if env.get('torch_threads') != threads or env.get('python') != current['python'] or env.get('torch') != current['packages']['torch']:
                raise ValueError('Benchmark runtime or thread count differs')
            run = json.loads((directory / 'run_manifest.json').read_text())
            if run.get('experiment', {}).get('source_sha256') != current['source_sha256']:
                raise ValueError('Benchmark producer source differs')
            for field, wanted in identity.items():
                if run.get(field) != wanted:
                    raise ValueError('Benchmark producer identity differs: ' + field)
            outcomes.append(read_csv(directory / 'outcomes.csv'))
            environments.append(env)
            for filename in ('outcomes.csv', 'env.json', 'run_manifest.json'):
                hashes[f'{name}/{filename}'] = sha256(directory / filename)
        record.update(assess(*outcomes, expected, primary, truth, environments, identity, settings['acceptance']))
        record.update(execution_identity=current, threads=threads, execution_addendum=settings,
                      execution_addendum_sha256=sha256(root / CONFIG), inputs_sha256=hashes,
                      benchmark_directory=str(folder.resolve()))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        record['blocker'] = str(exc)
    return record


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--benchmark-dir', type=Path, default=DEFAULT_BENCHMARK)
    parser.add_argument('--threads', type=int, default=6)
    args = parser.parse_args()
    result = check(args.benchmark_dir, args.threads)
    atomic_json(args.benchmark_dir / 'acceptance.json', result)
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result['pass'] else 2)
