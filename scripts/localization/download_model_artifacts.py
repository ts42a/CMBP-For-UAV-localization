"""Install missing DINOv2 source/weights from the frozen upstream identities.

    python scripts/localization/download_model_artifacts.py

Uses TORCH_HOME when set, otherwise the standard PyTorch hub cache. Existing
artifacts are verified, never silently replaced. No model is trained or tuned.
"""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import sys
import tempfile

import torch

from dino_embedder import PIN_PATH, verify_model_artifacts
from integrity import sha256

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts/protocol'))
from safe_import import stage_zip


def main():
    pin = json.loads(PIN_PATH.read_text(encoding='utf-8'))
    hub = Path(torch.hub.get_dir())
    hub.mkdir(parents=True, exist_ok=True)
    repo = hub / pin['cache_directory']
    alternate = hub / ('facebookresearch_dinov2_' + pin['revision'])
    if not repo.is_dir() and not alternate.is_dir():
        with tempfile.TemporaryDirectory(prefix='dinov2-download-', dir=hub) as folder:
            archive = Path(folder) / 'source.zip'
            url = f"https://codeload.github.com/{pin['repository']}/zip/{pin['revision']}"
            torch.hub.download_url_to_file(url, str(archive))
            prefix = f"dinov2-{pin['revision']}/"
            _, source = stage_zip(archive, Path(folder) / 'stage', prefix, max_bytes=100 * 1024**2)
            actual = {p.relative_to(source).as_posix(): sha256(p) for p in source.rglob('*.py')}
            if actual != pin['python_files']:
                raise ValueError('Downloaded DINOv2 source differs from frozen Python file inventory')
            source.rename(repo)
    weights = hub / 'checkpoints' / pin['weights_file']
    if not weights.exists():
        weights.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='weights-', dir=weights.parent) as folder:
            staged = Path(folder) / pin['weights_file']
            url = f"https://dl.fbaipublicfiles.com/dinov2/{pin['model']}/{pin['weights_file']}"
            torch.hub.download_url_to_file(url, str(staged), hash_prefix=pin['weights_sha256'])
            shutil.move(staged, weights)
    source, _ = verify_model_artifacts()
    print(f'Verified pinned DINOv2 source: {source}')
    print(f'Verified weights: {weights}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
