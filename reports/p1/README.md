# P1 decision on the frozen Swiss comparison

**The fixed 0.5 forecast beat the texture forecast at both sites.** On 20 December 2026 UTC the evaluator completed all 1,215 planned attempts from 135 photos. It used zero target labels for forecasting. The average Brier loss was 0.250000 for the constant and 0.459806 for texture. Lower loss is better. The result gives no reason to adopt the frozen texture forecast for this task.

## What happened

The event was an accepted DINOv2 fix within 100 m of the projected image centre. Under [Swiss protocol v2](../p0_next/protocol.md), the Brier reduction is the loss at 0.5 minus the loss for texture. A positive reduction would favour texture. Each photo contributes nine perturbed priors, and the two sites have equal weight.

| Site | Photos | Attempts | Rejected | Accepted within 100 m | Accepted outside 100 m | Texture Brier | Brier reduction |
|---|---:|---:|---:|---:|---:|---:|---:|
| Yverdon | 25 | 225 | 220 | 2 | 3 | 0.452895 | −0.202895 |
| Vufflens | 110 | 990 | 960 | 5 | 25 | 0.466717 | −0.216717 |
| Totals for counts, equal sites for scores | 135 | 1,215 | 1,180 | 7 | 28 | 0.459806 | −0.209806 |

Only **7 of 35 accepted fixes** were within tolerance. All 1,180 rejections were below the 20-inlier cutoff. There were no empty searches, missing outputs or software failures. The 5 m uncertainty calculation left zero ambiguous outcomes. Doubling the allowance to 10 m left every label unchanged. The lower and upper reductions therefore coincide at −0.209806 in both analyses. Omitting either site leaves the negative reduction shown for the remaining site.

A constant 0.5 always has Brier loss 0.25 on binary outcomes. Its win here does not make it a good estimate of the rare success rate. The outcome counts describe a weak localizer in this transfer setting. They do not establish the cause. The [reference audit](../p0_next/README.md) checked survey markers and estimated ground intersections. The uncertainty allowances have no guaranteed coverage. The 2023 aerial maps postdate the flights, and resampling the 20 cm overview onto the amended 10 cm grid does not restore detail. Camera scale and the selection of photos with visible survey markers constrain interpretation.

See the [evaluator's report](evaluation.md), [complete aggregate scores](evaluation.json) and [independent checks](independent.md). The [P0 record](../p0_next/README.md) describes the sealed inputs before this evaluation. Both Swiss sites are now used. The unverified Chinese flights 14 and 21 and other reserve surveys remain outside this test. Nothing here resolves the disputed coordinates on flight 06.

## How the five P1 questions were handled

The [development comparison](dev_models.md) uses seven previously examined Chinese groups and 58,995 scored attempts after exclusions. All choices for the Swiss test remained as frozen. Development tables express loss differences in the opposite order, with negative values favouring texture.

| Question | Evidence and limit |
|---|---|
| 6. Primary comparison | One paired, equal-site Brier comparison with zero target labels. Zero is a directional boundary. There is no mission-derived margin, equivalence conclusion or population significance test. The earlier AUROC difference of +0.0064 with 95% interval [−0.0538, +0.0542] remains inconclusive. |
| 7. Matched predictors | [Development results](dev_models.csv) compare constants, prevalence, geometry, texture, embeddings and distinctiveness, with logistic and boosted models. Height depended on a hidden true position. No timely flight metadata feed was verified. The best exploratory score of 0.24427 was selected after seeing 42 outputs and lost its advantage if either G4 or G5 was omitted. |
| 8. Scope | The test concerns the frozen DINOv2 retrieval, verification, crop scales and `patch_20` acceptance rule. The comparison used one localizer and one fixed crop policy. No claim extends to other systems or live satellite maps. |
| 9. Navigation | The [development replay](dev_navigation.md) covers simulated priors, prior fallback, 25, 50 and 100 m tolerances, matched attempt budgets, errors, costs and risk. Its zero-increase risk screen was retrospective. Each upper limit exceeded zero. No operational safety margin was established. |
| 10. Geographic uncertainty | Each Swiss survey contributes one site. Both leave-one-out effects and label extremes are reported above. [Development influence](dev_influence.csv), [flight differences](dev_flights.csv) and [planning scenarios](dev_precision.json) illustrate heterogeneity and precision assumptions. Two surveys cannot support a population claim. |

At half the attempts and 100 m, the mean across development groups was **47.59%** within tolerance for texture, **47.15%** for geometry, **48.04%** in expectation under random selection and **53.16%** for largest-radius first. The radius policy incurred more wrong fixes and higher matcher cost. Texture's 0.44 percentage point advantage over geometry changed sign in a leave-one-group-out analysis. The upper limit on its increase in wrong accepts per attempt was +0.31 percentage points. There is no demonstrated navigation benefit over random selection. See the [policy curves](dev_curves.csv), [paired contrasts](dev_paired.csv), [random-selection moments](dev_random.csv), [forecast overhead](dev_models.md#forecast-overhead) and [independent development review](dev_verification.md).

## Evidence on the SSD

The [procedure](procedure.md) and [execution seal](../../configs/p1_execution.json) bind the frozen P0 inputs, code, cohorts and [map descriptors](map_receipt.json). The [forecast receipt](forecast_receipt.json) and [independent calculation](forecast_review.json) precede matching. The evaluator and reviewers worked in separate agent contexts on this machine. These are local integrity records without an external timestamp or third-party custody.

The three navigation tables are copies of the aggregate CSV files produced by the [replay](dev_navigation.md#reproduction), with the prefix `dev_` added. The aggregate files and code can be checked from the repository root with `shasum -a 256 -c reports/p1/SHA256SUMS`. For the private reconstruction, use the [independent verification commands](independent.md) and the following read-only comparison against existing outputs. Preserve `build/p1/run` and `build/p1/evaluation` with the custodian. Do not rerun matching.

```sh
export PYTHONPATH="$PWD/build/p0_next/deps"
.venv/bin/python -m scripts.p0_next.seal
.venv/bin/python -m scripts.p1.score --forecasts-sha256 af11b7fa85b4a9ff3e1e5a05d0066fc40c58a1dd690d763021576536ce60e610
```
