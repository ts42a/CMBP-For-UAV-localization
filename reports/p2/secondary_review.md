# Independent review of historical M2 and M3 recalibration

**The [supplement](secondary.md) reproduces the specified historical comparison. It provides no evidence of timely access to labels.** The split follows frame numbers and includes the disputed 06 records. In 200 random draws of 20 support photos, 1,389 of 3,203 evaluation photos preceded a sampled support capture in every draw. That includes all 110 evaluation photos in G4. The [chronology audit](../p0/chronology.md) also records cross-region buffer violations. The [v1 protocol and amendment A1](../recal_v1/PROTOCOL.md) reserve the decision sequence for M1. These two additional models are descriptive.

## What the 20-photo comparison shows

Lower Brier loss is better. SO uses source forecasts, TF estimates the target frequency with shrinkage and RI shifts the source log odds. The last column divides the SO to TF reduction by the SO to RI reduction. This ratio describes the observed losses. It cannot separate ranking from differences in shrinkage.

| Model | RI minus SO | RI minus TF | Conditional 95% interval for RI minus TF | Draw percentiles 10–90 | Reduction achieved by TF |
|---|---:|---:|---:|---:|---:|
| M2 | −0.161482 | −0.005268 | [−0.008812, −0.001867] | [−0.010006, −0.002211] | 96.74% |
| M3 | −0.160370 | −0.005928 | [−0.008725, −0.003283] | [−0.009515, −0.003305] | 96.30% |

- RI had higher loss than TF in G4 for both models and in G6 for M2. Each of those intervals included zero. For G5, all eight positive attempts come from one evaluation photo and all support draws contain zero positives. Removing G5 gives RI minus TF of −0.005414 and −0.006159. Removing the localizer development group G2 instead gives −0.005203 and −0.005559.
- Giving each attempt unit weight also changes TF shrinkage. M2 then gives −0.002275 [−0.005521, +0.000960] and M3 gives −0.002575 [−0.005071, −0.000211]. The first 20 by frame number use just one support set. The empirical Bayes search kept the primary RI prior width in six of seven groups for both models, changing it only in G4. These sensitivities share data and most design choices.
- I reconstructed the 295 evaluation blocks in region and frame-number order, resampled blocks independently within groups 2,000 times with seed 20261119, weighted losses by attempts within each resample and averaged groups equally. The intervals condition on the seven groups, pools and draws. They omit uncertainty across sites and dependence from shared terrain. The separate draw percentiles summarize variation over support samples.

## Independent checks

The [read-only checker](../../scripts/p2/review/check_secondary.py) imports no experiment functions. I also inspected the [runner](../../scripts/p2/secondary.py), the [v1 implementation](../../experiments/recal_v1/analysis.py) and the [source predictor](../../scripts/predictor/evaluate_predictors.py).

1. I checked the archived R1 two-run receipt, source and outcome hashes, all 60,696 attempt labels, the recovered embedding bytes and row identities. The P0 predictor v4 replay and the paper's v5 records agree exactly on 70 shared rows in each of the headline and all-frame tables. Scores recomputed from predictions differ by at most 1.60 × 10⁻¹³. All M0 and M1 row values agree with the R1 replay apart from the protocol identifiers. The original paper's row predictions were unavailable for direct comparison.
2. I rebuilt the frame roles, 100 pilot exclusions, all 5,600 random support sets, 28 deterministic sets and zero-positive frequencies. The check covers all 2,400 curve and 4,800 contrast rows across M1–M3, including group exclusions, draw counts, macro means and paired differences. The source and frequency scores, TF minus SO intervals and draw percentiles reproduced across all budgets and sensitivities. The zero-label TF row uses M0 source prevalence, the documented [exception to the general SO wording](../recal_v1/RESULTS.md).
3. For the primary 20-photo comparison I independently solved the RI score equation by bisection for 4,200 model, group and draw combinations. I substituted SO at the recorded failed fits. For RI scores, RI minus SO and RI minus TF, the largest absolute discrepancies across the checked summaries, intervals and draw percentiles were 1.53 × 10⁻¹⁰ for M1, 2.63 × 10⁻¹⁰ for M2 and 3.74 × 10⁻¹⁰ for M3. These include Brier and log loss.
4. The two [final](secondary_failures.csv) and [tuning](secondary_tuning_failures.csv) ledgers contain 330 of 67,312 and 215 of 50,400 failed fits respectively for M2 and M3 combined. I checked distinct draw and parameter keys, final rates against the curves and totals against the [receipt](secondary.json). The primary 20-photo RI fallback counts were eight for M2 and ten for M3 out of 1,400 each. I verified that the recorded prior choices minimize the saved source losses, reconstructed the pseudo-target TF losses and checked equality with primary scores wherever the same priors and draws were used.
5. This review used saved source predictions and failure identities. It did not retrain the predictors, independently rerun the optimizer to diagnose failures, or refit the slope model and sensitivity variants. For those variants I checked table consistency and the implementation. I checked all 32 Brier entries in the supplement's summary against the [curves](secondary_curves.csv). The [full contrasts](secondary_contrasts.csv) retain both metrics and the conditional intervals.

## Reproduction

From the SSD root, use the [P2 environment and historical replay prerequisites](reproduce.md#secondary-embedding-replay). The first command checks saved results. Run the second command alone, after all crop and recalibration jobs finish, to include the independent intercept calculation under D4.

```sh
.venv/bin/python -B -m scripts.p2.review.check_secondary --historical-v1
.venv/bin/python -B -m scripts.p2.review.check_secondary --historical-v1 --roots
```
