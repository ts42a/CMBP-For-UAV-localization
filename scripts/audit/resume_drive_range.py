"""Diagnose whether the public Drive link accepts resume from the local partial file."""
from __future__ import annotations

import argparse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DRIVE_ID = '1xYODANyilEMM3CfWh85APwkTHQeLTcCT'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', default=f'https://drive.google.com/uc?export=download&id={DRIVE_ID}&confirm=t')
    args = parser.parse_args()
    parts = sorted((ROOT / 'datasets/raw').glob('UAV_VisLoc_dataset.zip*.part'))
    if len(parts) > 1:
        parser.error('Multiple partial files; inspect them before choosing one to resume')
    start = parts[0].stat().st_size if parts else 0
    request = urllib.request.Request(args.url, headers={'User-Agent': 'Mozilla/5.0', 'Range': f'bytes={start}-'})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            content_range = response.headers.get('Content-Range', '')
            resumable = response.status == 206 and content_range.startswith(f'bytes {start}-')
            print('offset', start, 'status', response.status, 'content-range', content_range,
                  'content-type', response.headers.get('Content-Type'), 'resumable', resumable)
            return 0 if resumable else 2
    except OSError as exc:
        print(type(exc).__name__, str(exc))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
