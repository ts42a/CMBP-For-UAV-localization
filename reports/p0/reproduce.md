# P0 reproduction and checks

Run from the project root using the Python 3.14 environment in [the pinned requirements](../../requirements-localization.txt). This is a replay of a particular development archive. Start with a separate copy of the project and an empty `build/p0` for a fresh run. Keep the original outputs, `datasets/raw/UAV_VisLoc_dataset.zip` and unpacked data, manifests, [model artifacts](../../configs/dinov2_artifacts_v1.json), original tile embedding caches, Stage 5 pilot selection metadata and historic results available. A source checkout alone is insufficient. See [dataset setup](../../README.md#dataset-and-model-setup) and [data statement](../../DATA_STATEMENT.md).

The metadata audit, map check and diagnostics use network retrieval on a first run. Leave the reserved area at its dedicated path. No command below evaluates localization on it. For an existing completed installation, use the verification commands at the end without repeating expensive downloads or model fits.

## Reconcile the original data

The reservation fetch supplies the later publisher's update ZIP. The development download fetches directory entries and flight 06 query ranges only. The Sentinel check has a separate public cache. See the [control screen](controls.md), [all-pairs motion screen](motion_screen.md), [map test](registration.md), [direct check](direct.md) and [reservation](holdout.md) for inputs, thresholds and assumptions.

```sh
set -e
mkdir -p build/p0 build/matplotlib
export MPLCONFIGDIR="$PWD/build/matplotlib"
.venv/bin/python -m scripts.p0.holdout_fetch --complete
.venv/bin/python -m scripts.p0.fetch_development indexes
.venv/bin/python -m scripts.p0.fetch_development queries06
.venv/bin/python scripts/p0/controls.py
.venv/bin/python scripts/p0/controls_map.py
.venv/bin/python scripts/p0/controls_summary.py
.venv/bin/python scripts/p0/controls_followup.py
.venv/bin/python scripts/p0/motion_screen.py
.venv/bin/python -m scripts.p0.release
.venv/bin/python -m scripts.p0.evidence
.venv/bin/python -m scripts.p0.identity
.venv/bin/python -m scripts.p0.registration_fetch --fetch
.venv/bin/python -m scripts.p0.registration
.venv/bin/python scripts/p0/direct.py
.venv/bin/python scripts/p0/direct_assess.py
.venv/bin/python -m experiments.recal_v1.splits --audit-recorded --corrected
```

The movement evidence is required for the reassignment. The command for the [chronology diagnostic](chronology.md) reconstructs a private metadata simulation only. It does not establish when an actual label was available. Append `--sheets` to the controls summary command only for local development-image review.

## Reconstruct, rerun and refit

The original outcome and feature archive is under `results/full/mac_cpu_run_100pct_seed20261014`. The missing historical feature matrix must regenerate to SHA-256 `86c15e4e3385a23aa9d9610961775d55295439f497d7a482daacb7cd83181fb8`. Regenerate every disputed prior and rerun retrieval for the candidate association before merging. The changed attempts are keyed by image, variant, radius and offset. The producer’s immutable manifest covers the scripts present when it started. Additional audit scripts were written later, so replay in a clean output directory if the source fingerprint has changed. Never modify a saved manifest to force a resume.

```sh
set -e
export OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=6 MKL_NUM_THREADS=6
export NUMEXPR_NUM_THREADS=6 VECLIB_MAXIMUM_THREADS=6 MPLCONFIGDIR="$PWD/build/matplotlib"
.venv/bin/python -m scripts.p0.rebuild recover
.venv/bin/python -m scripts.p0.rebuild quarantine
OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 .venv/bin/python scripts/label_windowed.py \
  --set full --regions 06 --p0-association-06 --out build/p0/labels
.venv/bin/python scripts/predictor/map_features.py --outcomes build/p0/labels/outcomes.csv \
  --out build/p0/features --fig-name "$PWD/build/p0/figures"
.venv/bin/python -m scripts.p0.rebuild merge
for branch in original quarantine associated
do
  .venv/bin/python scripts/predictor/evaluate_predictors.py \
    --protocol configs/predictor_protocol_v4.yaml --features "build/p0/$branch" \
    --out "build/p0/$branch/predictions" --name "$branch" \
    --figures-dir build/p0/figures --reports-dir build/p0/reports
done
.venv/bin/python -m scripts.p0.transfer
.venv/bin/python -m scripts.p0.crop_replay
```

For the regional crop replay the same seven single-scale and mechanism arms share new candidate lists. A bounded cache stores only map descriptors in this one region. No frame-specific matches enter another query. The derived A0 bank must agree with the separate baseline rerun. The historical A1 selection on 01, 02 and 05 and A2 bank rule remain fixed. Qualify all counts as descriptive. Archive the A0–A2 and individual arm outputs under `build/p0/crop06`. Existing v1 confidence intervals and decision labels must never be attached to a changed cohort.

The [historical diagnostics](diagnostics.md#reproduce-locally) have a separate isolated v5 recovery and comparison procedure. Run it after the three v4 predictor fits. It also requires the original v5 archived study and eight public terrain tiles.

## Verify

The comparison independently joins the reference roster, checks branch inputs and the [transfer lock](../../configs/p0_transfer_lock.json), verifies model, group and pilot membership, recomputes Brier scores and requires exact baseline metric reproduction. The tests with `CMBL_SLOW=1` require the real DINOv2 model. The holdout command reads headers, checksums, indexes, and metadata for separation and completeness. It does not run the matcher or load the publisher’s ground-truth lookup.

```sh
set -e
.venv/bin/python -m scripts.p0.compare > build/p0/verified_benchmark.json
cmp reports/p0/benchmark.json build/p0/verified_benchmark.json
.venv/bin/python -m scripts.p0.crop_compare > build/p0/verified_crops.json
cmp reports/p0/crops.json build/p0/verified_crops.json
.venv/bin/python -m scripts.p0.holdout > build/p0/verified_holdout.json
cmp reports/p0/reservation.json build/p0/verified_holdout.json
CMBL_SLOW=1 MPLCONFIGDIR="$PWD/build/matplotlib" .venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m ruff check scripts tests experiments run_study.py paper/*.py
git diff --check
```

Additional independent spot checks and alternate estimators are described in the [review](independent.md). A successful software run does not clear the external validation requirements in the [decision record](README.md).
