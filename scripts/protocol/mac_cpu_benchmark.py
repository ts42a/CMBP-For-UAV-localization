"""Run the fixed 180-attempt benchmark twice on an Apple Silicon CPU."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'scripts/localization'), str(ROOT / 'scripts/protocol')]
from integrity import atomic_json, prepare_run, sha256
from mac_cpu_gate import CONFIG, DEFAULT_BENCHMARK, execution_identity, check


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=DEFAULT_BENCHMARK)
    parser.add_argument('--threads', type=int, default=6)
    args = parser.parse_args()
    if platform.system() != 'Darwin' or platform.machine() != 'arm64':
        parser.error('Requires Apple Silicon macOS')
    if not 1 <= args.threads <= (os.cpu_count() or 1):
        parser.error('Invalid CPU thread count')
    out = args.out.resolve()
    if not out.is_relative_to(ROOT / 'build'):
        parser.error('Benchmark outputs must be under build/ to preserve historical results')
    out.mkdir(parents=True, exist_ok=True)
    # Reuse the OS-held launcher lock; a crash releases it automatically.
    import importlib.util
    spec = importlib.util.spec_from_file_location('mac_benchmark_launcher', ROOT / 'run_study.py')
    launcher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(launcher)
    with launcher.acquire_lock(out):
        identity = execution_identity()
        prepare_run(out, {'started_at': datetime.now(timezone.utc).isoformat(), 'experiment': {
            'identity': identity, 'threads': args.threads, 'execution_addendum_sha256': sha256(ROOT / CONFIG)}})
        env = os.environ.copy()
        for name in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
            env[name] = str(args.threads)
        env.update(CUDA_VISIBLE_DEVICES='', PYTHONUNBUFFERED='1', CMBL_EXECUTION_BACKEND='mac-cpu')
        for name in ('first', 'repeat'):
            if execution_identity() != identity:
                raise ValueError('Execution inputs changed during validation; start a fresh benchmark')
            command = [sys.executable, str(ROOT / 'scripts/protocol/mac_cpu_runner.py'), '--out', str(out / name)]
            print(f'[{name}] 20 frames / 180 attempts, CPU, {args.threads} threads', flush=True)
            with (out / f'{name}.log').open('a') as log:
                subprocess.check_call(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
        result = check(out, args.threads)
        atomic_json(out / 'acceptance.json', result)
        print(json.dumps({k: v for k, v in result.items() if k not in ('execution_identity', 'execution_addendum')}, indent=2))
        return 0 if result['pass'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
