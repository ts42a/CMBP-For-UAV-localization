"""Download, validate, extract and build local UAV-VisLoc metadata.

    python scripts/audit/prepare_dataset.py --background
    python scripts/audit/prepare_dataset.py --status

Long-running work and machine-local audit reports stay under build/data-setup/.
Use the same command again after a failure; the download and extraction resume.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts/localization'))
from integrity import atomic_json

WORK = ROOT / 'build/data-setup'


def existing_extracted_dataset(root=None):
    """Recognize a complete manual extraction before attempting any network download."""
    root = Path(root) if root is not None else ROOT / 'datasets/raw/UAV_VisLoc_dataset'
    if not (root / 'README_dataset.txt').is_file() or not list(root.glob('satellite*coordinates*range*.csv')):
        return False
    try:
        for number in range(1, 12):
            region = f'{number:02d}'
            folder = root / region
            with (folder / f'{region}.csv').open(encoding='utf-8', newline='') as stream:
                rows = list(csv.DictReader(stream))
            names = [row['filename'].strip().casefold() for row in rows]
            images = {p.name.casefold(): p for p in (folder / 'drone').iterdir()
                      if p.is_file() and p.suffix.lower() in ('.jpg', '.jpeg')}
            if not names or len(names) != len(set(names)) or set(names) != set(images):
                return False
            if any(image.stat().st_size == 0 for image in images.values()):
                return False
            maps = sorted(folder.glob('satellite09_*.tif')) if region == '09' else [folder / f'satellite{region}.tif']
            if len(maps) != (4 if region == '09' else 1) or any(not p.is_file() or p.stat().st_size == 0 for p in maps):
                return False
    except (OSError, KeyError, csv.Error):
        return False
    return True


def acquire_lock(path):
    handle = path.open('a+b')
    if handle.tell() == 0:
        handle.write(b'0')
        handle.flush()
    handle.seek(0)
    try:
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        raise RuntimeError('Dataset setup is already running') from None
    return handle


def run_steps(work=WORK):
    work.mkdir(parents=True, exist_ok=True)
    with acquire_lock(work / 'setup.lock'):
        status = {'pid': os.getpid(), 'state': 'running', 'steps': {},
                  'started_utc': datetime.now(timezone.utc).isoformat()}
        steps = [
            ('download', ['scripts/audit/download_full_release.py']),
            ('extract', ['scripts/audit/extract_full_release.py']),
            ('manifest', ['scripts/audit/full_dataset_audit.py', '--reports-dir', str(work / 'reports')]),
            ('terrain', ['scripts/audit/agl_height.py', '--reports-dir', str(work / 'reports')]),
            ('quality', ['scripts/audit/frame_quality.py', '--reports-dir', str(work / 'reports')]),
        ]
        if existing_extracted_dataset():
            status['source'] = 'existing_extracted_dataset'
            for name in ('download', 'extract'):
                status['steps'][name] = {'state': 'skipped', 'reason': 'Complete manually extracted dataset already present'}
            steps = steps[2:]
            print('Complete extracted dataset found; validating local files without redownloading.', flush=True)
        for name, command in steps:
            status['current_step'] = name
            status['steps'][name] = {'state': 'running'}
            atomic_json(work / 'status.json', status)
            print(f'[{name}] starting', flush=True)
            try:
                code = subprocess.call([sys.executable, *command], cwd=ROOT)
                if code:
                    raise RuntimeError(f'{name} exited with code {code}')
            except BaseException as exc:
                status.update(state='interrupted' if isinstance(exc, KeyboardInterrupt) else 'failed',
                              error=str(exc), updated_utc=datetime.now(timezone.utc).isoformat())
                status['steps'][name]['state'] = status['state']
                atomic_json(work / 'status.json', status)
                raise
            status['steps'][name]['state'] = 'complete'
            atomic_json(work / 'status.json', status)
        status.update(state='complete', current_step=None, updated_utc=datetime.now(timezone.utc).isoformat())
        atomic_json(work / 'status.json', status)
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--background', action='store_true')
    mode.add_argument('--status', action='store_true')
    args = parser.parse_args()
    if args.status:
        path = WORK / 'status.json'
        if not path.is_file():
            print('Dataset setup has not started')
            return 2
        print(json.dumps(json.loads(path.read_text()), indent=2))
        for part in (ROOT / 'datasets/raw').glob('UAV_VisLoc_dataset.zip*.part'):
            print(f'Download partial: {part.stat().st_size:,} bytes')
        return 0
    if args.background:
        WORK.mkdir(parents=True, exist_ok=True)
        # The child owns the lifetime lock. A second child exits without touching
        # the active status, and all existing logs are retained by append mode.
        with (WORK / 'setup.log').open('ab') as log:
            child = subprocess.Popen([sys.executable, '-u', str(Path(__file__).resolve())], cwd=ROOT,
                                     stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                     start_new_session=True)
        print(f'Dataset setup launched (PID {child.pid}); log: {WORK / "setup.log"}')
        return 0
    return run_steps()


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError) as exc:
        print(f'SETUP_FAILED: {exc}', file=sys.stderr)
        raise SystemExit(1)
