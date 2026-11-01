"""Load frame-only exclusions without requiring private historical outcome labels."""
from pathlib import Path

from integrity import read_csv, sha256

PILOT_OUTCOMES = Path('results/stage5/pilot/outcomes.csv')
PILOT_PREDICTIONS = Path('results/stage8/pilot_v3/predictions.csv')


def load_frame_exclusions(path, root):
    root = Path(root).resolve()
    requested = (root / path).resolve()
    source = requested
    # The public predictor table contains the exact evaluated pilot frame keys.
    # Region 07 has no predictor rows and is already excluded from evaluation.
    # Only keys are read here; no historical outcome labels are reconstructed.
    if not source.is_file() and requested == (root / PILOT_OUTCOMES).resolve():
        source = root / PILOT_PREDICTIONS
    rows = read_csv(source)
    if not rows or any(not r.get('region') or not r.get('filename') for r in rows):
        raise ValueError(f'{source}: empty or invalid frame-exclusion table')
    if source != requested:
        expected_protocol = sha256(root / 'configs/predictor_protocol_v3.yaml')
        if {r.get('protocol_sha256') for r in rows} != {expected_protocol}:
            raise ValueError('Pilot exclusion reference differs from frozen predictor protocol')
    keys = {(r['region'], r['filename']) for r in rows}
    def display(p):
        return p.relative_to(root).as_posix() if p.is_relative_to(root) else str(p)
    return keys, {'requested': display(requested), 'source': display(source), 'sha256': sha256(source)}
