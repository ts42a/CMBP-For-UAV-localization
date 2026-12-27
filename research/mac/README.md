# Mac development replay

For the completed December run, see the [fresh image comparison and both refits](final_run/README.md) and the [separate frozen replay](../replay/README.md). The earlier checks below use different cohorts and test suites.

[The receipt](receipt.json) separates the 631 passing tests from six historical
checks that could not run. The frozen verifier returned exit 2. Environment,
configuration, splits and regression tests passed. Missing original pilot
outcomes, features and embeddings prevent the original frozen, predictor and
label checks. The regional CUDA runs are also absent. The two fresh CPU runs
use the same 20 Chinese development images, with 180 attempts each. They check
repeatability and agreement with the retained Mac run. Historical GPU positions
remain unknown.

[The ledger check](geometry.json) reconstructed the simulated priors and checked
60,696 decisions against the recorded poses. Millimetre rounding changed no
accepted label at 100 m. These checks cannot resolve disputed flight 06 poses
or establish absolute accuracy.

[The pilot check](checks.json) used 900 Mac records selected by the original, now restricted attempt
keys. All binary labels agreed. The maximum absolute change in raw probability
from the historical pilot was 0.00001237. The input and prediction files differ
from the historical originals. Mac versions 3–5 agreed on all 3,600 registered
predictions. Version 4 excluded alternating photos within each region from
headline scoring. Version 5 kept every pilot photo for this test and added both
diagnostics. Fold Brier scores and AUROCs were recalculated from raw predictions.

## Reproduction

The two public tests need only Python 3.14 and the saved aggregates.

```sh
python -B -m unittest discover -s research/mac
```

For the private replay, use the [verified original source](../verification.md)
with the [locked environment](../../requirements-p3.txt).
Set `COPY` to its absolute path. Keep the current checkout separate.
Use the original Chinese manifests, ten embedding caches, retained full Mac
run and the two original diagnostic tables under `datasets/manifests`. The
[reproduction record](../../reports/p3/reproduction.csv) identifies the original
height and quality files. Recover any missing full-run embedding archive only
against the original feature manifest. The tool verifies all 334 source pins
and creates a new private `build/mac-audit` folder.

```sh
python -B research/mac/replay.py "$COPY"
cmp "$COPY/build/mac-audit/checks.json" research/mac/checks.json
cmp "$COPY/build/mac-audit/geometry.json" research/mac/geometry.json
```

To repeat the complete receipt, the copy additionally needs the development
imagery, locally pinned DINOv2 weights, and the private Chinese control and
analysis fixtures described in the [controlled replay](../../reports/p3/reproduction.md).
The association tests use only development metadata from the publisher update.
No Swiss matching, private Swiss ledgers or reserve evaluation enters this check.
Run these commands in the same activated Mac environment from the current checkout.

```sh
set -eu
(
  cd "$COPY"
  export CMBL_SLOW=1 PYTHONDONTWRITEBYTECODE=1 MPLCONFIGDIR="$COPY/build/mpl"
  python -B scripts/protocol/verify.py || test "$?" -eq 2
  python -B scripts/protocol/mac_cpu_benchmark.py --threads 6 --out build/validation
)
python -B research/mac/receipt.py "$COPY" | cmp - research/mac/receipt.json
```

The receipt checks the benchmark again and compares both runs with the retained
Mac observations. It allows the archived eight-decimal prior coordinates and
excludes elapsed times. Keep all working files and row-level outputs private.
