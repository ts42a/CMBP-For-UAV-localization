"""Reuse map-only real features for matching synthetic priors; replace labels and keys only."""
import argparse
import csv
import json
from pathlib import Path
import sys
import numpy as np
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'scripts/localization'),str(ROOT/'scripts/predictor')]
from integrity import read_csv, validate_outcomes, encoded_keys, sha256, atomic_json
from evaluate_predictors import Data
from prior_centres import PriorCentres


def join_rows(features, outcomes, centres):
    def k(r):return tuple(str(r[x]) for x in ('region','filename','radius_m','offset_k'))
    labels={k(r):r for r in outcomes}
    if len(labels)!=len(outcomes) or len(features)!=len(labels) or {k(r) for r in features}!=set(labels):
        raise ValueError('Synthetic/real attempt grids differ')
    result=[]
    for f in features:
        r=labels[k(f)]
        if f['variant']!='prior' or r['variant']!='syn_prior':raise ValueError('Wrong query-source variants')
        if tuple(map(float,(f['center_lat'],f['center_lon'])))!=centres.get(r):
            raise ValueError('Synthetic prior differs; map features cannot be reused')
        if int(f['n_window_tiles'])!=int(r['n_window_tiles']):raise ValueError('Synthetic window differs')
        result.append(dict(f,variant='syn_prior',label=int(r['outcome_primary']=='accepted_correct')))
    return result


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--real-features',required=True,type=Path)
    ap.add_argument('--synthetic-outcomes',required=True,type=Path);ap.add_argument('--out',required=True,type=Path)
    args=ap.parse_args();Data(args.real_features)
    features=read_csv(args.real_features/'features.csv');outcomes=read_csv(args.synthetic_outcomes);validate_outcomes(outcomes)
    manifest=json.loads((args.real_features/'run_manifest.json').read_text())
    producer=json.loads((args.synthetic_outcomes.parent/'run_manifest.json').read_text())
    if manifest['prereg_sha256']!=producer['experiment']['prereg_sha256']:
        raise ValueError('Synthetic prior protocol differs from real feature protocol')
    for region in {r['region'] for r in features}:
        if manifest['cache_identities'][region]!=producer['experiment']['cache_sha256'].get(f'region{region}_dinov2_vits14_224.npz'):
            raise ValueError('Synthetic map/embedding cache differs from the real feature producer')
    centres=PriorCentres(producer)
    rows=join_rows(features,outcomes,centres)
    args.out.mkdir(parents=True,exist_ok=True)
    with (args.out/'features.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    with np.load(args.real_features/'embeddings.npz',allow_pickle=False) as emb:
        np.savez_compressed(args.out/'embeddings.npz',near=emb['near'],window=emb['window'],attempt_keys=np.asarray(encoded_keys(rows)))
    manifest.update(features_csv_sha256=sha256(args.out/'features.csv'),embeddings_npz_sha256=sha256(args.out/'embeddings.npz'),
                    outcomes_sha256=sha256(args.synthetic_outcomes),outcomes_path=str(args.synthetic_outcomes.resolve()),
                    outcome_manifest_sha256=sha256(args.synthetic_outcomes.parent/'run_manifest.json'),
                    derivative='Exact map-feature reuse; only synthetic labels and variant keys replaced',
                    source_features_sha256=sha256(args.real_features/'features.csv'),source_embeddings_sha256=sha256(args.real_features/'embeddings.npz'),
                    synthetic_producer_sha256=sha256(args.synthetic_outcomes.parent/'run_manifest.json'),prior_coordinates=centres.report())
    atomic_json(args.out/'run_manifest.json',manifest);Data(args.out)
    print(f'Reused {len(rows)} map-feature rows after exact prior/window/grid checks.')


if __name__=='__main__':main()
