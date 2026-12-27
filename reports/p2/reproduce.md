# Reproducing P2 on the SSD

Use the repository root and the [pinned Python environment](../p0/reproduce.md). The study used the local Python 3.14 installation on arm64 macOS, Apple Clang, the pinned CPU model and the [P0 geospatial packages](../p0_next/reproduce.md). Original photos, feature archives, correspondence arrays and per-attempt outputs remain on the SSD. A source-only checkout cannot reproduce the numerical checks. Neither the historical data nor this directory is a prospective test.

## Check this delivery first

```sh
shasum -a 256 -c reports/p1/SHA256SUMS
shasum -a 256 -c reports/p2/SHA256SUMS
shasum -a 256 -c reports/p2/operating_inputs.sha256
export PYTHONPATH="$PWD/build/p0_next/deps"
.venv/bin/python -B -m scripts.p2.operating --check
.venv/bin/python -B -m scripts.p2.review.prior_height
.venv/bin/python -B -m scripts.p2.review.check_terrain
.venv/bin/python -B -m scripts.p2.review.check_secondary --historical-v1
.venv/bin/python -B -m unittest discover -s tests -p 'test_p2*.py' -v
```

Use the independent reviews of [operating decisions](verification.md), [local labels](verification_terrain.md), [secondary models](secondary_review.md) and [geometry](geometry_review.md) for the full verification commands. A skipped test is unavailable evidence. The tests compile the paired fitter in a temporary folder with a C++17 compiler. The saved runs use the original compiled library and its digest.

With the original local inputs present, all 618 tests in the repository suite passed, including the real-weights test. Six additional synthetic P1 scoring checks also passed. Run the suite separately from the image and calibration jobs.

```sh
CMBL_SLOW=1 MPLCONFIGDIR="$PWD/build/matplotlib" .venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m unittest scripts.p1.review.test_outcomes
.venv/bin/python -m ruff check scripts tests experiments run_study.py paper/*.py
.venv/bin/python -m ruff format --check scripts/p2 tests/test_p2*.py
```

## Rebuild only in a separate copy

Keep the historical crop and recalibration results, P0 archive and P1 development caches. Use a fresh output area at `build/p2` in the separate copy. Keep the original evidence intact. The new metric diagnostics and the historical v1 replay are separate jobs. Complete one before starting the other. Use the [label replay commands](local.md#reproduction) and the [operating commands](operating.md#denominators-inference-and-verification). To regenerate those operating tables, omit `--check`. The [prior-height script](../../scripts/p2/review/prior_height.py) writes its table with `--write`.

### Secondary embedding replay

Run the [R2 supplement](../../scripts/p2/secondary.py) alone after restoring [the byte-identical P0 embeddings](../p0/README.md). This requires the original features, OOF predictions, both gates and historical split. The flag acknowledges the frame-order defect. Repeating this analysis cannot validate early availability.

```sh
.venv/bin/python -B -m scripts.p2.secondary --historical-v1
.venv/bin/python -B -m scripts.p2.review.check_secondary --historical-v1 --roots
```

### New geometry and detail controls

Map products and trial records occupy tens of gigabytes. Use a single native numerical thread per worker. Run identities include the map files, the original matcher, the new analysis code and the compiler output. New builds may have different dynamic library hashes and timestamps. Compare the rates, counts, coordinate checks and paired tables separately from local receipts.

```sh
export PYTHONPATH="$PWD/build/p0_next/deps"
export OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export CMBL_EXECUTION_BACKEND=mac-cpu
mkdir -p build/p2/metric
clang++ -O3 -std=c++17 -ffp-contract=off -fno-fast-math -dynamiclib \
  scripts/p2/similarity.cpp -o build/p2/metric/similarity.dylib
for r in 10 06 11
do
  .venv/bin/python -u -m scripts.p2.metric_maps "$r" || exit 1
done
.venv/bin/python -m scripts.p2.metric_controls
.venv/bin/python -u -m scripts.p2.metric_run 10 --workers 4
.venv/bin/python -u -m scripts.p2.metric_run 06 --workers 5
.venv/bin/python -u -m scripts.p2.metric_run 11 --workers 6
.venv/bin/python -m scripts.p2.metric_score
```

[Preparation](../../scripts/p2/metric_maps.py) verifies each original raster against the model cache registry, checks the header and creates immutable map arrays for that region. [Control checks](../../scripts/p2/metric_controls.py) repeat the independent scene registration in a temporary folder. [The runner](../../scripts/p2/metric_run.py) reads the original photos, the recorded prior generator and the approved maps. No score selects candidates or fits. Map preparation for a different region can run concurrently. The [fitter](../../scripts/p2/metric_fit.py) calls the [paired solver](../../scripts/p2/similarity.cpp). Every frame has one private result JSON and an NPZ with fixed mutual correspondence indices, rotated query coordinates, and the query centre. The satellite index is in the full 32 × 32 row-major token grid. The metadata columns are rung in native pixels, tile index, rotation and count. Keep the NPZ next to its hash-bound result.

[Scoring](../../scripts/p2/metric_score.py) requires every planned roster key and compares the original candidate order and historical classifications. It writes one aggregate and one contrast table per region. The [receipt](metric_audit.json) binds the completed groups, paired data, scorer and archive. Use the existing verification commands to inspect these artifacts without a new inference run.
