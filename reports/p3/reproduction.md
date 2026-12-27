# Clean reproduction of the statistical analyses

This check starts from the retained development labels, map caches, control evidence, the metric match records and the sealed Swiss forecast and fix ledgers. It reconstructs missing inputs and refits development predictors. It uses neither new sites nor another Swiss inference run. The work was performed by Codex in a local copy on the same computer. The check establishes numerical reproducibility within this installation. It cannot validate physical references, operational performance, human review or independent custody.

**All 45 recorded commands completed successfully. Of the 180 checked files, 168 matched byte for byte.** Twelve had expected provenance or timing differences. Six prediction manifests recorded new run metadata. Their digests propagated into the diagnostic summary and the cohort receipt. The historical paired test recorded a new input path and its digest changed in the historical paper summary. The secondary recalibration had new start and end times. Development timing changed with machine load. Each exception was checked field by field. Among 2,050 entries in the private cohort input list, only the original v4 run manifest digest changed. No numerical tolerance was applied to the archived forecasts or reported score tables.

The [source inventory](reproduction.source.json) records the 334 files in the initial snapshot. The [execution receipt](reproduction.json) gives the digest of the separate inventory of 428 private or frozen inputs, the pinned environment, the additional P3 inputs, individual commands, UTC times, exit codes and log digests. The publisher archive, raw development dataset and large linked metric arrays are outside the two inventories. The driver checks required input identities again before issuing the [file comparisons](reproduction.csv).

## What can be checked

- **Original inputs.** [The recovery code](../../scripts/p0/rebuild.py) reconstructed 60,696 keyed pairs of 384-dimensional vectors from the existing tile embeddings and full-precision simulated priors. [The offline audit](../../scripts/p0/diagnostics.py) regenerated frame heights and quality flags for all 6,774 original records using eight pinned terrain tiles. All three file digests agree with the historical producer records. The frame heights use the supplied image-centre coordinates and remain diagnostic only.
- **P0.** The replay joined the frozen evidence to the reference ledger, rebuilt chronological roles, merged the archived rerun of the 774 reassigned attempts and rederived the crop banks. The original, quarantine and association branches use separate inputs and fits. The same seven development groups remain exposed. See [the association caveats](../p0/README.md).
- **P1.** The replay refitted the development selection, coefficients and model comparisons, then regenerated the development navigation curves. The original Swiss scorer checked the two existing ledgers, their chronology and receipts against the pinned [execution](../../configs/p1_execution.json) and [forecast digest](../p1/forecast_receipt.json). Both the 1,215-row private adjudication and the [aggregate result](../p1/evaluation.json) matched exactly. The model workers and broker were never launched.
- **P2.** The operating replay rederived all 19,125 historical A0 outcomes and recalculated the regional and paired tables. Metric scoring checked 959 development photos, the map and correspondence digests and 259,551 scored single-scale rows. The independent registration calculation repeated the scene checks for 06, 10 and 11 from cached inputs. These calculations reuse the archived image matches. The [local replay](../p2/local.md) regenerated 1,920 intercept updates, 2,736 group rows and 648 macro rows. The historical analysis retained all 53 primary failures, 330 secondary fit failures and 215 secondary tuning failures. Earlier label availability remains unverified.
- **Independent routines.** Separate code checked 42 operating diagnostics, 189 operating scores and 99 contrasts. For 24 later-flight intercepts the independent scalar solver found a maximum group Brier discrepancy of 4.99 × 10⁻⁹. The historical source and support checks covered 140 fold metric rows, 2,400 curve rows and 4,800 contrasts. The largest fold-metric discrepancy was 1.60 × 10⁻¹³.
- **P3.** The [cohort audit](cohorts.md) ran in the original workspace with fresh retrieval for 2,004 photos. The clean copy used the resulting private coverage cache for 3,993 attempts, checked the image digests and rebuilt the other coverage decisions. It repeated the G7 analysis, calibration summaries, uncertainty estimates and example selection. The [evidence](../../scripts/p3/evidence.py) and [table](../../scripts/p3/tables.py) routines reproduced all five [article tables](tables.json) byte for byte, including the supplied literature comparison. This checks numerical assembly. Source interpretation and article layout require separate reviews.

| Historical artifact | Recovered SHA-256 |
|---|---|
| Original embedding archive | `86c15e4e3385a23aa9d9610961775d55295439f497d7a482daacb7cd83181fb8` |
| Per-frame terrain height | `a85f960816dfc9364dc427df6d30325c5b5be094d22751aa5a9811ff4f3ce3f5` |
| Per-frame quality flags | `8219d41b76cb42933d6842d3c15915116316daa47eb5458528f7b53feedbb0e7` |
| Original v5 predictions | `d3c4e327d7068466eeee1528a663e4670f597b31f208b16783ec74f1d36f1c41` |

The final digest also occurs in the original `paper/results/paper_analysis.json`, where it identifies the absent historical prediction file. The regenerated file contains 364,176 rows across six models. The original paired contrast between raw M3 and raw M1 reproduced at +0.00643 AUROC, with a 95% interval of −0.05380 to +0.05417 from 10,000 resamples of seven groups. This historical contrast concerns exposed development groups. The historical sensitivity analysis repeated the upper-bound scenario in which 906 labels changed.

## Custodian procedure

Run from the project root in an authorized private working copy containing the frozen inputs. A public supplement alone cannot perform these steps. Keep the existing study outputs unchanged. The [driver](../../scripts/p3/reproduce.py) uses a new owner-only source tree under `build/p3/clean/src`, with its own `build` and `reports` directories. It refuses an existing source tree at snapshot creation. Use a new private working copy for a second clean run. Do not run a study launcher or a Swiss inference command. The P3 stage needs `build/p3/cohorts.coverage.csv` and `build/p3/cohorts.inputs.sha256` from the full [development audit](../../scripts/p3/cohorts.py), along with its public receipt.

This execution used arm64 macOS, CPython 3.14.8 and uv 0.13.1. An existing base interpreter supplied the runtime. An empty virtual environment was populated with 54 pinned binary wheels, installed as copies. The [complete lock](../../requirements-p3.txt) combines the project, development and geospatial requirements, including the geospatial versions of certifi and pyparsing. No installed package directory from the previous environment was reused. Apple Clang with C++17 support and the pinned local DINOv2 code and weights are needed for the integration tests. The scientific steps use cached inputs and need no download.

```sh
set -eu
umask 077
mkdir -p build/p3/clean
.bootstrap/bin/uv venv --python .venv/bin/python --no-cache build/p3/clean/env
.bootstrap/bin/uv pip sync --python build/p3/clean/env/bin/python \
  --only-binary :all: --link-mode copy --strict requirements-p3.txt
build/p3/clean/env/bin/python -IB scripts/p3/reproduce.py
```

Where no existing interpreter is installed, supply the path to a CPython 3.14.8 base installation in place of `.venv/bin/python`. The driver checks the installed versions exactly and prevents bytecode writes, inherited Python path overrides and user-site package loading. It sets the thread counts from the historical commands. Some historical modules also set thread counts internally. The manifest records the initial environment passed to each subprocess. The default command runs sequentially. During this check, independent development fits, score calculations and tests also ran concurrently. The historical local calibration calculation ran separately from the crop analyses. Elapsed times under load have no standing as deployment benchmarks.

## Required private material

The driver's `SOURCE` and `INPUT` lists and the generated local manifests specify the inputs by project-relative path. These include the frozen pilot, full and analysis outputs, the historical paper metrics, v1 crop and recalibration archives, earlier control and registration records, P0 association features and fixes, geospatial caches and P2 metric inputs. Keep the original study targets alongside these inputs for comparison. The Mac copy command uses APFS cloning for the original eleven-region dataset. The replay links only the designated large metric inputs and the publisher's mixed update ZIP. It checks the ZIP digest and reads development metadata for 06. It does not open reserved flight contents. See the [P0](../p0/reproduce.md), [P1](../p1/procedure.md) and [P2](../p2/reproduce.md) records for provenance and the [data statement](../../DATA_STATEMENT.md) for restrictions.

The original Swiss inventory is limited here to the two already evaluated sites. In the private working copy the `build/p0_next/custody` roster CSVs, `build/p1/static/receipt.json` and sealed `build/p1/run` ledgers stay at their original relative paths. The scorer reads those inputs, writes a new adjudication under `build/p1/evaluation` inside the clean tree, and emits the aggregate only. No Swiss photographs or map products are staged. Keep the clean tree, input inventories, individual coverage decisions and all execution logs private. The recorded checksums permit integrity comparisons without publishing the corresponding records.

## Timings and software checks

On the same ten development maps and three radii, the timing routine reproduced the 30 window counts and required agreement with the stored probabilities within 0.000001. The elapsed times changed as expected. The table reports medians over ten windows per radius from this run during concurrent numerical work. The original [P1 timing table](../p1/dev_timing.csv) remains the historical record.

| Radius | Geometry, ms | Texture with warm cache, ms | Texture with empty cache, ms |
|---|---:|---:|---:|
| 100 m | 0.0110 | 0.0402 | 6.88 |
| 300 m | 0.0135 | 0.0466 | 92.53 |
| 1,000 m | 0.0156 | 0.0793 | 991.61 |

The clean copy passed **623 tests with zero skips**, including the 618 tests from the P0–P2 snapshot and five checks of the reproduction logic. The synthetic integration test loaded the real CPU model. Six additional synthetic tests of the independent Swiss scorer passed separately. The driver rejects skipped test suites. Run this subset after the data-dependent stages are complete.

```sh
build/p3/clean/env/bin/python -IB scripts/p3/reproduce.py tests
build/p3/clean/env/bin/python -IB scripts/p3/reproduce.py receipt
```

The receipt command rechecks the received and generated files. It writes `reproduction.csv` and `reproduction.json` under `build/p3/clean`. The original and new digests in the table concern the named project files. A fresh receipt will have different execution timestamps.

### Execution notes

The local source snapshot includes the uncommitted P0–P2 revisions. The driver records hashes of the actual files because the Git revision predates these changes. The first stage identified additional input dependencies. The local copy was completed with the reference summary, metric grid files, historical pilot and prediction metadata and registration controls. The metric scoring command was restarted after the missing grid file was staged. An unintended duplicate quarantine fit was interrupted and the full v4 quarantine calculation repeated with a separate log. Each job now has an exclusive log lock. No archived P0–P2 file was replaced.
