# Who enters each analysis?

Each outcome records agreement with an annotated image centre. A0 accepts a plausible fit with at least 20 inliers. A correct accept also has WGS84 distance at most 100 m to the reference. Each scored photograph supplies three simulated offsets at each radius of 100, 300 and 1,000 m. All nine attempts remain together in the analysis. The [cohort ledger](cohorts.csv) gives individual regions and totals. A blank attempt count means the row describes the source inventory before matching.

## Chinese development photographs

| Population | Photos | Attempts | Correct | Wrong | Rejected |
|---|---:|---:|---:|---:|---:|
| Full, excluding 07 | 6,744 | 60,696 | 28,940 | 906 | 30,850 |
| Pilot subset | 100 | 900 | 442 | 9 | 449 |
| Original scoring | 6,644 | 59,796 | 28,498 | 897 | 30,401 |
| After quarantine, including pilots | 6,652 | 59,868 | 28,934 | 814 | 30,120 |
| After quarantine, scoring | 6,555 | 58,995 | 28,492 | 811 | 29,692 |
| Original crop subset, A0 | 2,125 | 19,125 | 11,328 | 262 | 7,535 |
| Crop subset after quarantine, A0 | 2,036 | 18,324 | 11,322 | 176 | 6,826 |
| Historical adaptation evaluation | 3,203 | 28,827 | 14,457 | 442 | 13,928 |
| Later-flight evaluation | 2,545 | 22,905 | 11,501 | 223 | 11,181 |

The [P0 audit](../p0/README.md) reconciles 6,774 photographs in the local release. The original publication reports 6,742. The 32-photo discrepancy remains unexplained. Four rasters cover 09, bringing 11 logical maps to 14 rasters. The thin raster in 07 lacks adequate map coverage. Removing its 30 photos leaves 6,744 with 60,696 attempts and 47.68% correct accepts. Removing 100 pilot photographs from scoring leaves 6,644 with 59,796 attempts and 47.66% correct accepts. Pilots may enter source training. Quarantining the 92 disputed photos in 06 removes three pilots and 89 scored photos. The remaining 97 pilots stay out of the 6,555 scored photos. Two separate [P0 sensitivity analyses](../p0/README.md#effect-on-development-results) each scored 59,742 attempts. Reassignment excluded photos numbered 179–184 of 06, while the historical quality filter excluded a different six photos. Neither defines the quarantine cohort.

### Crop comparison

The [crop protocol, sections 0, 3 and 4](../crop_policy_v1/PROTOCOL.md) records that the authors knew the A0 results before choosing the hypotheses and scale ladder. In 06 and 10, every original success came from the 2-tile context. The new arms were specified before their own outcomes. Region 06 was primary. Region 10 was descriptive because all eight original successes came from one photo. The metadata-height comparison used 11 and 04. Region 05 contributed to the descriptive size comparison. Pilots from 01, 02 and 05 informed the smaller pair. Buffering excluded nonpilots within six frame numbers of each 05 pilot.

The five other regions (01, 02, 03, 08 and 09) account for 4,405 missing photographs. The 05 buffer accounts for 114. The remaining 2,125 yield 19,125 attempts on each of five single sizes and on each derived policy. In 06, S1.33 alone scored **1,300/3,006 (43.2%)**. A1, the pair S1.33 and S2, scored **1,321/3,006 (43.9%)**. A1 failed the [historical risk criterion](../p2/operating.md).

### Adaptation

The [historical split](../recal_v1/PROTOCOL.md) took the first 40% of each region by frame number, rounded down. It allocated 2,654 photos to the support pool and left six per region as gaps (60 total). A within-region 300 m screen excluded 727 more, leaving 3,203 photos and 28,827 evaluation attempts. Of these, 1,010 photos and 9,090 attempts also occur in the crop comparison. Do not sum these experiments. Repeated support draws reuse the evaluation attempts. Frame numbers fail to enforce time order and the original screen missed some cross-region neighbours. The [later-flight replay](../p2/local.md) has different roles and 2,545 evaluation photos from only three groups.

## Which searches could cover the centre?

The radius limits **tile centres**. It does not bound the retrieved crop edges. Inside includes equality by WGS84 prior distance. Empty windows are rejections, already counted in the applicable radius row. A crop covers the reference if the recorded centre lies within its half-open raster rectangle after clipping away padding. This measures available map area, without assuming visibility or valid feature tokens. The winner is the best plausible fit, including fits below the acceptance threshold.

| Original attempts | Attempts | Correct | Wrong | Rejected |
|---|---:|---:|---:|---:|
| Inside radius | 51,782 | 26,151 | 766 | 24,865 |
| Outside radius | 8,014 | 2,347 | 131 | 5,536 |
| Empty window | 340 | 0 | 0 | 340 |
| At least one tested crop covers | 58,397 | 28,498 | 876 | 29,023 |
| No tested crop covers, nonempty | 1,059 | 0 | 21 | 1,038 |
| Winning crop covers | 51,891 | 28,496 | 512 | 22,883 |
| Winning crop misses | 7,565 | 2 | 385 | 7,178 |

Rows overlap. Of 8,014 attempts outside the radius, 7,199 had a tested crop covering the centre. Of 2,347 successes there, the winning crop covered the centre in 2,345. Two successes involved a single photo and the same 2-tile winner. Although its edge excluded the reference, the fix fell 57.39 m from it. The 3-tile context on that tile included the centre.

[Radius counts](cohorts.radius.csv) show the empty windows inside each stratum. [Coverage counts](cohorts.coverage.csv) cross both crop definitions with radius and window status for the original and quarantined populations. In these files, `all` denotes a margin and `none` means no crop existed. Use one partition at a time.

### How we recovered crop coverage

For every attempt we used the full-precision prior, reconstructed all eligible tile centres and checked the stored window count. For each nonempty window we also checked the winning tile, raster and fit geometry. A0 tests both concentric sizes on each of up to 20 retrieved tiles. Their union is the larger square. We used the [archived crop comparison](../crop_policy_v1/PROTOCOL.md) candidate lists where available. Elsewhere, a covered winning tile at either size proves coverage. A window with no eligible covering tile rules it out. Fewer uncovered tiles than retrieved candidates guarantees coverage. For the remaining attempts, we reran only frozen DINOv2 query retrieval on 2,004 development photos and checked the top score, score gap and inclusion of the original winner. The historical patch verifier outcomes stayed fixed.

| Source of coverage classification | Attempts |
|---|---:|
| winner_tile | 35,848 |
| archive | 18,872 |
| retrieval_replay | 3,993 |
| unavoidable | 475 |
| empty | 340 |
| no_eligible_tile | 268 |

## Why the historical embedding forecast failed on G7

The other six groups had a pooled success rate of 43.7%. G7 had 4,646 successes in 5,220 attempts (89.0%, conditional 95% interval 86.2% to 91.6%). The embedding model M2 made the base-rate error larger. Its mean was 6.1% and its median was 2.9%. Among 4,380 forecasts below 10%, 3,840 succeeded (87.7%).

[Refitting M2](cohorts.g7.csv) reproduced all 5,220 raw G7 probabilities within 0.00000001. With the six source groups defining zero for the standardized predictors, the raw model intercept was -0.544 log odds. On G7, mean contributions were -0.032 for nearest-tile embeddings, -2.860 for window-mean embeddings and -0.009 for geometry. The window-mean terms account for most of the fall to -3.445 mean log odds in this fitted model. The components are correlated. These contributions describe the fitted score. They cannot establish causation or predict what retraining without a feature would do. The probability mean averages individual predictions after the logistic transformation.

The source-only calibration multiplied the raw log odds by 0.6327 and added -0.0456. This raised the mean to 12.1% but left 5,202 estimates below 50%. The slope preserved ordering (AUROC 0.561). Without G7 labels this adjustment had no information about the local base rate. These records do not identify the physical cause of the shift. The texture model M1 gave 41.3% after source calibration and 41.8% after refitting with 06 quarantined. None supports an operational confidence threshold.

### Reading the reliability tables

[Group reliability](cohorts.reliability.csv) gives each raw and fixed-effects calibrated model on both rosters. M0 is the source prevalence. M1 uses texture, M2 embeddings and M3 embeddings with distinctiveness, all with geometry. Bin `all` uses every attempt in that group. Bins 0 through 9 cover fixed widths of 0.1, include the lower endpoint and place 1 in bin 9. Only occupied bins appear. A photo can contribute to several bins. Sum attempts and successes across bins, never distinct photo counts. Means, quantiles and Brier scores use attempts within group. A group average across sites requires equal group weights.

Pointwise 95% percentile intervals for frequency and Brier loss reuse source fits. We resampled the [1 km blocks](../crop_policy_v1/PROTOCOL.md) within each region 2,000 times with replacement using NumPy default_rng seeded by [20261221, group number]. Every photo retains all nine perturbations. We report intervals only with at least five contributing blocks and at least 95% nonempty resamples. Single-class bins lack frequency intervals. The blocks follow frame numbers for spatial grouping and imply no chronology. The intervals depend on approximate independence across blocks, condition on these flights and fits, and exclude model-training and new-site uncertainty.

For description only, we regressed the held-out event on the forecast log odds, clipping probabilities to [0.000001, 0.999999]. Target intercept and slope use a joint logistic fit. Their 95% intervals use a block-cluster sandwich covariance scaled by B/(B−1) and a t critical value with B−1 degrees of freedom for B blocks. We withhold estimates for constant forecasts, unstable fits and fewer than five blocks contributing either class. G5 has just one positive photo. Its sparse bootstrap warrants caution. In the reliability table, columns with prefix `source_` are the original fitted calibration parameters applied before target labels. The columns with prefix `target_` diagnose performance after scoring and never adjust the reported forecasts.

See [two accepted examples](cases.md) for the difference between the inlier rule and the error criterion. The [reproduction script](../../scripts/p3/cohorts.py) reads only Chinese development records. It keeps individual records private. Its default mode repeats the required retrieval. The optional `--cached-coverage` mode checks the [recorded digest](cohorts.receipt.json) and reuses just the previously retrieved coverage decisions.
