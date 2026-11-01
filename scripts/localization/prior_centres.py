"""Recover the actual prior input before map-only feature extraction.

Older label tables round prior coordinates to eight decimal places. Recover those
inputs from the immutable producer experiment, never from matcher predictions or
labels. Ground truth is used only by the original prior generator; feature
extraction receives only its resulting centre, radius and satellite map.
"""
from __future__ import annotations

from pathlib import Path
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from integrity import digest, key
from label_windowed import offset_for, shift

SERIALIZATION = 'float64_roundtrip_v1'


class PriorCentres:
    def __init__(self, producer):
        experiment = producer.get('experiment', {})
        if not experiment or digest(experiment) != producer.get('experiment_sha256'):
            raise ValueError('Precise prior recovery requires an intact producer experiment')
        self.experiment = experiment
        self.serialization = experiment.get('coordinate_serialization', 'rounded_8dp_legacy')
        if self.serialization not in (SERIALIZATION, 'rounded_8dp_legacy'):
            raise ValueError('Unknown prior coordinate serialization')
        self.frames = {(r['region_folder'], r['filename']): r for r in experiment['frames']}
        if len(self.frames) != len(experiment['frames']):
            raise ValueError('Duplicate producer frame metadata')
        self.recovered = 0

    def get(self, row):
        exp = self.experiment
        attempt = key(row)
        if row['variant'] != exp['variant'] or int(row['radius_m']) not in exp['radii'] or int(row['offset_k']) >= exp['offsets_per_radius']:
            raise ValueError(f'Prior query differs from producer experiment: {attempt}')
        for name in ('config_sha256', 'prereg_sha256', 'accept_rule'):
            if row[name] != exp[name]:
                raise ValueError(f'Prior producer identity mismatch: {name}')
        if (row['region'], row['filename']) not in self.frames:
            raise ValueError('Prior frame absent from producer experiment')
        if self.serialization == SERIALIZATION:
            # Current tables retain the exact float inputs; no truth metadata is read.
            lat, lon = float(row['center_lat']), float(row['center_lon'])
        else:
            frame = self.frames[(row['region'], row['filename'])]
            variant = row['variant'].removeprefix('syn_')
            if variant == 'zero':
                east, north = 0., 0.
            elif variant.startswith('control') and exp.get('control_offset_m') is not None:
                east, north = float(exp['control_offset_m']), 0.
            elif variant == 'prior':
                east, north = offset_for(exp['offset_seed'], row['region'], row['filename'], int(row['radius_m']), int(row['offset_k']))
            else:
                raise ValueError('Unsupported legacy prior variant')
            lat, lon = shift(float(frame['lat']), float(frame['lon']), east, north)
            if (round(lat, 8), round(lon, 8)) != (float(row['center_lat']), float(row['center_lon'])):
                raise ValueError(f'Recovered prior does not reproduce saved coordinates: {attempt}')
            if (round(east, 3), round(north, 3)) != (float(row['offset_east_m']), float(row['offset_north_m'])):
                raise ValueError(f'Recovered prior does not reproduce saved offsets: {attempt}')
            self.recovered += 1
        if not np.isfinite([lat, lon]).all() or abs(lat) > 90 or abs(lon) > 180:
            raise ValueError('Invalid prior coordinates')
        return lat, lon

    def report(self):
        return {'input_serialization': self.serialization, 'output_serialization': SERIALIZATION,
                'legacy_centres_recovered': self.recovered,
                'producer_experiment_sha256': digest(self.experiment),
                'method': 'Original deterministic prior inputs recovered before map-only extraction; no predicted position, score, error or label selects a centre.'}
