# Forecasting results on the Chinese development flights

**The locked logistic forecast did worse than 0.5 on average.** Map texture improved on its geometry-only counterpart by 0.01865 Brier points. The fixed 0.5 forecast still beat it by 0.01169. A later boosted-tree comparison gave a small advantage to texture that depended on the groups included. The added comparisons cannot change the [locked transfer experiment](../p0_next/protocol.md).

## Population and decision

These are exploratory results from seven previously examined geographic groups. The event is an accepted fix within 100 m of the recorded image centre, using the [frozen DINOv2 pipeline](../../configs/matcher_stage4_frozen.yaml) with 2× and 3× contexts and `patch_20`. The reference lacks a verified physical error bound. Rejections, including empty searches, score zero. Retain attempts even if the true centre falls outside the search radius.

The 30 photos of flight 07 were already excluded. The [P0 quarantine](../p0/README.md) further removes all 92 photos numbered 93–184 on flight 06 before training or scoring. That leaves 6,652 photos and 59,868 attempts. Of the 100 historical pilot photos, three were already quarantined. The 97 retained pilots enter source fits only when their group belongs to the training population. Excluding them from scoring leaves **6,555 photos and 58,995 attempts**. Hold out one entire group at a time. Region 03 informed localizer development, so G2 has prior exposure even though its forecaster cannot train on that group. All seven groups have influenced earlier research decisions.

Use zero target labels. Average paired squared-error differences over nine perturbations per photo, then over photos, then equally over the seven groups. Here, **map minus comparator** follows checklist item 6. Negative favours the map. The transfer protocol defines reduction in the opposite direction, comparator minus map. Its sole comparison remains fixed-effects calibrated logistic texture versus 0.5. P0 chose 0.5 from three non-image candidates. It also has the lowest Brier score among all non-image controls below.

There was no mission cost ratio or defensible minimum useful difference δ before the lock. Zero marks direction only. Neither an operational gain, a gain ruled out at a practical margin, nor equivalence can be concluded. A future prespecified two-sided interval entirely below −δ would support a useful reduction. One entirely above −δ would rule out a reduction that large. Otherwise that threshold remains unresolved. Equivalence needs separate two-sided bounds. The historical M3 versus M1 raw AUROC contrast, **+0.0064 with 95% interval [−0.0538, +0.0542]**, was inconclusive and failed the [original H2 rule](../../configs/hypothesis_decisions_v1.yaml). It used the original coordinates.

## Matched predictors

All entries are equal-group Brier scores. Lower is better. The fixed forecast scored **0.25000** and pooled source prevalence scored **0.28205**. Each fitted method has a raw score and one fixed-effects Platt calibration (FE).

| Inputs | Logistic raw | Logistic FE | Boosted raw | Boosted FE |
|---|---:|---:|---:|---:|
| Geometry | 0.27793 | 0.28033 | 0.26600 | 0.27287 |
| Geometry + texture | 0.27033 | 0.26169 | 0.24537 | 0.24606 |
| Geometry + embeddings | 0.29324 | 0.30156 | 0.29456 | 0.28298 |
| Geometry + distinctiveness | 0.26978 | 0.26805 | 0.25920 | 0.26200 |
| Geometry + embeddings + distinctiveness | 0.29176 | 0.30038 | 0.29662 | 0.28403 |
| Extended geometry | 0.25589 | 0.27278 | 0.25653 | 0.27303 |
| Extended + texture | 0.25380 | 0.24809 | 0.24427 | 0.24479 |
| Extended + embeddings | 0.28709 | 0.29641 | 0.29321 | 0.28219 |
| Extended + distinctiveness | 0.25386 | 0.25876 | 0.25983 | 0.26553 |
| Extended + all map features | 0.29739 | 0.29932 | 0.28641 | 0.27777 |

The lowest observed Brier score, **0.24427**, is a post hoc minimum across 42 outputs. The raw boosted model with extended geometry and texture beat its matched geometry model by 0.01226 and beat 0.5 in four groups. The difference versus 0.5 was −0.00573 overall, +0.00615 without G4 and +0.01221 without G5. It needs independent testing. The calibrated boosted model with standard geometry and texture beat its matched geometry model in all seven groups but beat 0.5 in only four.

### Inputs and estimation

- Geometry uses log search radius and window tile count. Extended geometry adds competitor count and a no-competitor indicator. Both are available from tile locations alone. The reference is the tile nearest the perturbed prior. Competitors are within radius plus 450 m of the prior and farther than 400 m from that tile centre.
- Texture comprises entropy, edge density, mean gradient, Laplacian variance and valid fraction at the nearest tile and averaged over the window. Embeddings use separate standardized nearest and window-mean DINOv2 vectors, compressed to 16 principal components each. Empty windows use nearest-tile summaries. Distinctiveness uses one minus maximum cosine similarity and one minus mean of the five highest available similarities. Absent competitors give both distances one and activate the indicator. Standard geometry with distinctiveness adds that indicator alongside the distances. Extended geometry already contains it.
- **Flight metadata unavailable.** Historical M4 reported raw Brier 0.17728 and 0.18183 after quarantine. Its [reproduced height](../p0/diagnostics.md) subtracts terrain at the true image centre from recorded altitude. That centre is unknown to the forecaster. There is no verified pre-exposure feed for the recorded height or angles. Prior-centred terrain alone would still need a timely altitude measurement. Exclude the entire flight-metadata arm, future route summaries, query pixels, clocks, identifiers, true position, quality filters and matcher confidence. Map coordinates serve only to extract features at the perturbed prior.
- The [fit script](../../scripts/p1/dev_models.py) uses the same outer folds, internal holdouts and equal tuning budget of one fixed configuration per learner. Logistic regression uses standardized features, L2 regularization and C = 1. Histogram gradient boosting uses 80 iterations, learning rate 0.07, up to 15 leaves, at least 50 rows per leaf, L2 penalty 1, seed 0 and no early stopping. Every fit uses all source attempts with equal weight. Source-only scalers and principal components are re-estimated for each training set. Trees use unscaled numeric inputs after any embedding compression.
- For each outer group, obtain calibration predictions on each of the six remaining groups from models fitted only to the other five. A pair of excluded groups yields the same training set in either order, so one fit can supply both predictions. Fit the nonnegative logit slope with source group intercepts and then fit a pooled intercept with that slope fixed. Refit the base learner on all six source groups for the held-out forecast. No target outcomes enter fitting, calibration or tuning.
- Reuse verified P0 prevalence, logistic texture, embedding and embedding-plus-distinctiveness predictions, with keyed embeddings restored by [P0](../../scripts/p0/rebuild.py). Refit logistic geometry and check all four P0 candidate losses in all seven groups. All other arms use the same quarantined records. Neither a second localizer nor a different crop policy was tested. A new verifier would require separately chosen acceptance criteria, new outcomes and new forecast fits. Shared retrieval would still limit inference to verifier dependence. No local recalibration or support sampling enters this zero-label comparison.

[All model metrics](dev_models.csv) include macro AUROC, average precision, log loss, ten-bin calibration error, and differences from matched geometry. [Group and flight metrics](dev_metrics.csv) give the underlying counts and averages. Single-class groups or flights would have blank AUROC and average precision. All seven groups and ten flights contain both classes here. [Group Brier scores](dev_group_brier.csv) and [all omitted-group differences](dev_omit_vs_half.csv) keep each model visible.

## Geographic influence

The following contrasts use the calibrated logistic forecasts. Each omission removes just the indicated group score without refitting. The remaining six groups have equal weight.

| Group | Flights | Photos | Successes / attempts | Texture − 0.5 | Omit group | Texture − geometry | Omit group |
|---|---|---:|---:|---:|---:|---:|---:|
| G1 | 01, 02 | 1,868 | 3,324 / 16,812 | +0.09379 | −0.00200 | +0.02670 | −0.02620 |
| G2 | 03, 04 | 1,486 | 11,678 / 13,374 | +0.09201 | −0.00170 | −0.02277 | −0.01796 |
| G3 | 05 | 463 | 749 / 4,167 | −0.00349 | +0.01422 | −0.00187 | −0.02144 |
| G4 | 06 | 245 | 330 / 2,205 | −0.04454 | +0.02106 | −0.04057 | −0.01499 |
| G5 | 10 | 134 | 8 / 1,206 | −0.12335 | +0.03419 | −0.11255 | −0.00300 |
| G6 | 08, 09 | 1,779 | 7,757 / 16,011 | −0.01640 | +0.01637 | −0.01616 | −0.01906 |
| G7 | 11 | 580 | 4,646 / 5,220 | +0.08378 | −0.00033 | +0.03670 | −0.02787 |

All eight successes in G5 came from one photo. In G1, texture minus geometry changed from +0.10867 in 01 to −0.03565 in 02. G7 received mean calibrated texture probability 0.41754 against frequency 0.89004. See [flight estimates](dev_flights.csv) and [group influence](dev_influence.csv). Overlapping training groups constrain interpretation. There is no independent-site confidence interval from this development replay. The earlier 20-frame sign-flip diagnostic (14/128 = 0.109 under independence and symmetry, reported in the revision checklist) concerns a different population and timing regime.

## Precision for a future geographic study

These illustrative precision targets have no operational interpretation. Under independent approximately normal site contrasts, solve for the smallest site count n with the two-sided 95% Student t critical value at n−1 degrees of freedom times planning SD divided by √n at most the stated half-width. The observed SD of texture minus 0.5 is 0.08247. The earlier normal approximation gave 66 sites for 0.02. The t calculation gives 68.

| Scenario | Independent sites for Brier ±0.02 | Sites for Brier ±0.01 | Sites for wrong rate ±0.005 |
|---|---:|---:|---:|
| Observed group variation only | 68 | 264 | 11 |
| 1 flight × 100 photos | 100 | 392 | 83 |
| 2 flights × 100 photos | 84 | 328 | 47 |
| 4 flights × 500 photos | 76 | 295 | 28 |

For sensitivity, add to the observed group variance the mean within-group variance of flight means divided by flights per site k, plus the mean within-flight photo variance multiplied by (0.05 + 0.95/m)/k for m photos per flight. This assumes independent flights conditional on site and a hypothetical within-flight photo correlation of 0.05. Every photo contributes one mean of nine draws. These additions deliberately count some within-site variation twice to test the effect of greater clustering. Only three groups contain two flights. Seven exposed groups give weak variance information.

Wrong rate means accepted fixes farther than 100 m per attempt under always attempting. Rare, skewed rates can make a normal approximation unreliable. As a separate check, suppose every independent site has the same fixed survey effort and a common probability of **any** wrong fix. If every site records zero such events, the one-sided exact 95% binomial upper bound is 1 − 0.05^(1/n), requiring 59 sites for a bound ≤5% or 299 for ≤1%. This is a different endpoint from per-attempt risk. Neither calculation validates a risk threshold. See [planning inputs and scenarios](dev_precision.json) and the [paired policy diagnostics](dev_navigation.md).

## Forecast overhead

On each of the ten development maps, use the middle eligible record in archive order for each radius. The [timing script](../../scripts/p1/dev_timing.py) builds fold-specific models from the other groups and checks all probabilities against stored forecasts within 0.000001. The 30 windows use one CPU thread on arm64 macOS, with the map index and coefficients available. Measure window lookup, required tile statistics, feature assembly and probability evaluation. Geometry and warmed texture use the median of 30 calls per window. Uncached texture uses one first call with an empty texture cache. Disk page caches are uncontrolled. No query image or localization is processed.

| Radius | Geometry, ms | Texture cached, ms | Texture uncached, ms |
|---|---:|---:|---:|
| 100 m | 0.0085 | 0.0267 | 6.46 |
| 300 m | 0.0091 | 0.0285 | 74.67 |
| 1,000 m | 0.0089 | 0.0591 | 715.94 |

Entries are medians over ten maps. The [window measurements](dev_timing.csv) exclude index creation, ranking the opportunity list and model fitting. A warmed texture cache needs a prior compute and storage budget. The [retrospective half-budget comparison](dev_navigation.md#cost-sensitivity) has a historical matcher cost difference of only 5.79 ms per opportunity. Cache strategy could reverse that ordering. These measurements cannot predict flight hardware latency.

## Reproduction

Start with the [P0 quarantined development files](../p0/reproduce.md) and frozen selection in this checkout. The first command builds private, keyed model outputs and a digest manifest under `build/p1/dev/`. Subsequent commands regenerate the published aggregates and diagnostics. Timing varies by run.

```sh
.venv/bin/python -B -m scripts.p1.dev_models
.venv/bin/python -B -m scripts.p1.dev_scores
.venv/bin/python -B -m scripts.p1.dev_timing
.venv/bin/python -B -m scripts.p1.dev_navigation
.venv/bin/python -B -m unittest discover -s tests -p 'test_p1_dev*.py'
```
