# Historical flight context and quality filtering

**Offline development diagnostic only.** The flight models use height above ground estimated from the recorded height and terrain sampled at the assigned image centre. This exposes the reference location. The quality screen also uses neighbouring poses and whole-flight statistics. Neither input is available to the map-only forecast at prediction time. These results do not change the transfer model, establish navigation accuracy or support a prospective claim.

## What was recovered

The [replay](../../scripts/p0/diagnostics.py) sampled the eight historical AWS Skadi terrain tiles at the original coordinates and reran both audit scripts. All 6,774 original photographs, including the 30 in region 07, were needed to reconstruct the historical CSVs. Each matched its SHA-256 digest in the archived predictor manifest. The archived regional height summary also matched. The evaluator then excluded 07 from all model fits and scores.

| File | SHA-256 |
|---|---|
| `frame_agl.csv` | `a85f960816dfc9364dc427df6d30325c5b5be094d22751aa5a9811ff4f3ce3f5` |
| `frame_quality.csv` | `8219d41b76cb42933d6842d3c15915116316daa47eb5458528f7b53feedbb0e7` |

The [v5 protocol](../../configs/predictor_protocol_v5.yaml) adds M4, which uses log height above ground, log search radius and the number of window tiles, and M5, which adds log height above ground to M2. The log input is clipped below at 10 m. The frozen code orders neighbours by photo number, even across the time reversal in 06. The [chronology audit](chronology.md) explains why that order cannot establish a forecast.

**All 336 historical metric rows reproduced exactly.** Each of the three CSVs contains 16 model and calibration combinations across seven groups. The headline, all-frame and quality-filtered tables matched byte for byte, as did the complete JSON summary with its control results and bootstrap intervals and the three archived M1–M3 reliability plots. The original per-attempt predictions were unavailable for a direct comparison. The regenerated run manifest differs in time, Git state and feature path. Its Git status covers the isolated directory. The predictor Markdown differs only in output paths and the standalone context reports differ only in line endings.

## Why the equal sample counts differ

The historical quality screen flagged only photographs **06/93–98**, all for estimated height below 150 m. It raised no jump or speed alert. Removing their 54 attempts from scoring left **83 of 89** nonpilot disputed photos in the evaluation, including all six with unresolved associations. All 92 disputed photos remained available for training whenever flight 06 belonged to a source group.

The quarantine omits 06/93–184 before fitting. The reassignment sensitivity pairs 06/93–178 with records 99–184 and omits **06/179–184** before fitting. The pilot status stays with the photograph. Recalculating terrain and the quality screen separately on each retained sequence produced zero flags in both branches. A clean screen cannot validate the association or rule out a systematic error.

| Reference | Attempts before pilot exclusion | Scored attempts | After quality screen | Extra removals |
|---|---:|---:|---:|---:|
| Original | 60,696 | 59,796 | 59,742 | 54 |
| Quarantine | 59,868 | 58,995 | 58,995 | 0 |
| Reassignment sensitivity | 60,642 | 59,742 | 59,742 | 0 |

## Effect on the flight diagnostics

Each of the seven development groups receives equal weight. The table shows the raw AUROC and the Brier score before and after fixed-effects Platt calibration (FE). Lower Brier is better. The second row reuses the original fits and only changes scoring. The last two rows use separate refits.

| Reference | M4 AUROC | M4 Brier | M4 FE Brier | M5 AUROC | M5 Brier | M5 FE Brier |
|---|---:|---:|---:|---:|---:|---:|
| Original | 0.53515 | 0.17728 | 0.18997 | 0.61982 | 0.21244 | 0.21738 |
| Original after quality screen | 0.53388 | 0.17754 | 0.19028 | 0.61871 | 0.21271 | 0.21764 |
| Quarantine | 0.53681 | 0.18183 | 0.19122 | 0.62252 | 0.22145 | 0.22526 |
| Reassignment sensitivity | 0.54146 | 0.18074 | 0.18843 | 0.62437 | 0.22173 | 0.22602 |

The original screen changed either raw Brier score by less than 0.0003. Quarantining the entire interval changed M4 by 0.00454 and M5 by 0.00901. The small response to the screen understated sensitivity to the disputed photographs. M5 ranked examples better than M4 in all four rows, while M4 had lower macro Brier. Fixed-effects calibration increased macro Brier for both diagnostics.

### Scoring only the 6,555 photos common to all three fits

For a second comparison, we kept each branch's fits and restricted evaluation to the **same 58,995 attempts**. A digest of the ordered feature rows, labels and embedding arrays matched across branches. This isolates the effect of changing the training data. On the 2,205 retained attempts from G4 each model and calibration produced identical probabilities across branches. G4 contains flight 06, so its source groups are unchanged. Training for the other six folds includes flight 06.

| Training data | M4 Brier | M4 FE Brier | M5 Brier | M5 FE Brier |
|---|---:|---:|---:|---:|
| Original | 0.18137 | 0.19268 | 0.21728 | 0.22104 |
| Quarantine | 0.18183 | 0.19122 | 0.22145 | 0.22526 |
| Reassignment sensitivity | 0.18131 | 0.18882 | 0.22225 | 0.22641 |

On this common set, the raw M4 change from original to quarantine was only 0.00046. M5 still changed by 0.00417. These are descriptive sensitivity checks on development data. They cannot determine which reference is physically correct.

## Reproduce locally

Use the private development ledger and the three feature sets and v4 refits from the [benchmark rebuild](reproduce.md). Keep the original v5 predictor archive under `results/analysis/full_rq12_seed20261014/`. The download command retrieves 87,897,495 compressed bytes if the cache is empty. It checks the compressed tile digests and skips matching cached tiles. Run the remaining commands offline.

```sh
set -e
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4
export VECLIB_MAXIMUM_THREADS=4 NUMEXPR_NUM_THREADS=4 MPLCONFIGDIR="$PWD/build/matplotlib"
.venv/bin/python -m scripts.p0.diagnostics download
for branch in original quarantine associated
do
  .venv/bin/python -m scripts.p0.diagnostics fit "$branch"
done
.venv/bin/python -m scripts.p0.diagnostic_check
.venv/bin/python -m unittest discover -s tests -p 'test_p0_diagnostic*.py'
```

All working copies, generated manifests, predictions, figures and reports stay under the ignored `build/p0/diagnostics/` tree. Each branch uses the unchanged evaluator, YAML, split and runtime settings. The pilot exclusion file is the same v3 predictions fallback used in the original study. The [reconciliation script](../../scripts/p0/diagnostic_check.py) writes `comparison.json` with aggregate metrics and digests. This replay uses the recorded acceptance-within-100-m label throughout. It excludes the separate experiment that counts every accepted fix as correct.
