# Mac development run on 26 and 27 December 2026

The [completed run](completion.json) reproduced the archived results on **59,868 attempts across 6,652 Chinese development photographs**. Matching began on 26 December at 02:28 UTC. The analysis finished at 22:12 UTC, or 09:12 on 27 December in Sydney. Each photograph supplied three draws at each of three search radii. The seven geographical groups are development data. No Swiss matching, new survey or reserve evaluation entered this run.

| Development sample | Photographs | Attempts | Accepted within 100 m | Accepted beyond 100 m | Rejected |
|---|---:|---:|---:|---:|---:|
| All eligible images | 6,652 | 59,868 | 28,934 | 814 | 30,120 |
| Pilots excluded from scoring | 97 | 873 | 442 | 3 | 428 |
| Scored sample | 6,555 | 58,995 | 28,492 | 811 | 29,692 |

The run excluded region 07 and 92 disputed photographs from flight 06. Pilots remained eligible for source training. The [original cohort counts](../../../reports/p3/cohorts.csv) use the names `quarantine_full`, `quarantine_pilot` and `quarantine` for these rows.

## What matched

- The [comparison](development/fresh.py) verified every attempt identity and reconstructed the prior centres at their recorded precision. The archived outcome file rounded centres to eight decimal places. The new file used full precision. The complete outcome files have different checksums. The comparison excluded three timing fields and checked the centres separately. There were zero changes in the remaining outcome fields, features or embedding values.
- The [refits](refit.py) reproduced 239,472 v4 prediction rows and 359,208 v5 rows, with four and six models per attempt respectively. Both prediction tables and all five fold metric tables matched their archived files byte for byte. A [separate check](reconcile.py) reconciled fresh labels, folds, pilot exclusions, shared predictions and Brier scores.
- The [statistical replay](../../replay/README.md) independently checked all 45 jobs and 180 comparisons using frozen evidence. Its [group intervals](../../replay/summary.json) describe the same scored development sample. Repeating the computation adds no independent observations.

| Protocol | Scored folds | All eligible photographs |
|---|---|---|
| v4 | [70 rows](v4/metrics_per_fold.csv) | [70 rows](v4/metrics_per_fold_all_frames.csv) |
| v5 | [112 rows](v5/metrics_per_fold.csv) | [112 rows](v5/metrics_per_fold_all_frames.csv) |

The fifth table applies the v5 quality exclusion. No additional photograph was flagged, so the scored v5 file supplies both identical tables. Each row describes a group, model and calibration variant. In these tables `M0_constant` uses the source success rate. The Swiss comparison and second matcher analysis use a fixed 0.5 benchmark. The [second matcher study](../../second_matcher/README.md) used a separate sample of 48 development photographs.

## Check the public results

Use Python 3.10 or newer from the repository root. The audit uses only the standard library.

```sh
(cd research/mac/final_run && shasum -a 256 -c SHA256SUMS)
python3 -B research/mac/final_run/audit.py
```

The audit checks release checksums, runs the frozen replay audit, compares the published tables and recorded prediction digests with the [archive registry](../../../reports/p3/reproduction.csv), and reconciles group counts and calibrated texture Brier scores. The public files cannot establish how each image matched. Private inputs, individual positions and per-attempt predictions stay with the custodian. With the original directory layout, the custodian can append `--run "$RUN"` to the Python command to verify the private workflow receipts and output digests. Set `RUN` to the completed run directory.

The separate [CPU benchmark](benchmark.json) covered two measurements of the same 20 development images with nine attempts apiece. Both runs agreed on binary labels and outcomes. All 105 positions accepted twice were within 5 m of one another. One disputed pilot image appears only in this diagnostic. The benchmark checks Mac repeatability. Historical GPU positions and absolute survey accuracy remain unverified.

## Controlled execution

The original workspace used a clean checkout at `3c8995a407da0cb734ac59f854f5e9cdcbb0aec8`, an owner-only `build/final/<run-id>/` directory with the relative paths preserved, and a separate environment under `reference/build/p3/clean/env`. The platform was Apple Silicon with Python 3.14.8. Run the controller scripts with Python flags `-IB` and the prescribed interpreter. Never use `-O` or `-OO`, since optimization removes the staging assertions. The scripts deliberately check the old revision, recorded checksums and the identity of the input files. The historical source and frozen-input inventory, data access and sealed evaluation rules are described in the [custodian procedure](../../../reports/p3/reproduction.md).

1. The custodian verified 428 frozen inputs, the prior comparison targets, the historical Git source, the data custody record and a fresh destination. The private `custody.json` and `cleanup.json` record that work. They are prerequisites and are excluded from this release.
2. `stage.py` built the isolated reference tree. The custodian installed the locked environment and used the historical reproduction driver to create its source snapshot. The `check` mode of `replay.py` verified the snapshot and prior comparisons before `launch.py` invoked the one-time replay.
3. `benchmark_launch.py` ran the Mac CPU acceptance test. `development/fresh.py --plan` verified 6,652 image digests, 13 rasters and 17,989 cached tiles. `refit.py check` validated both comparison routines on the archive. `reconcile.py --check` exercised the independent prediction checks. The launch requires the actual preflight logs, including `development-plan.log` and `refit-check2.log`.
4. `workflow.py start` scheduled image matching, feature extraction, both refits and reconciliation. The original model weights and verified map descriptors were fixed inputs.

The eight historical scripts resolve paths relative to their original private workspace. **Do not launch them from this public directory.** Use the public audit above to check the release.
