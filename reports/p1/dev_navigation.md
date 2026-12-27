# Navigation with simulated priors on Chinese development flights

**Exploratory replay only.** In the half-budget example at 100 m, adding texture to geometry changed the average across seven groups by 0.44 percentage points. Omitting one group can reverse the sign. Prioritizing the largest search radii gave a higher pooled success rate than texture but more than twice the rate of wrong fixes per attempt and higher matcher cost. The evidence does not establish a safe or consistently useful selection policy. The Swiss pair and its frozen transfer decision are separate.

The task is a single coarse position update. A 100 m radius represents a hypothetical search for the correct neighbourhood and matches the training target. The 25 and 50 m thresholds show sensitivity to tighter requirements. Errors refer to the supplied coordinates, whose uncertainty remains unresolved. None of these thresholds is a validated operating tolerance.

Flight 07 was already excluded. Quarantining the 92 disputed flight 06 photos leaves 6,652. Removing 97 pilot photos leaves 6,555 photos and 58,995 opportunities in seven geographic groups. Each photo contributes three offsets at each of three search radii. This differs from earlier totals that include quarantined photos. These decisions use simulated priors without propagation, persistent drift or bias.

## Prior fallback

Only an attempted, accepted fix replaces the prior. Both skips and rejections retain the prior. Use the recorded distances with inclusive limits. Five accepted G7 fixes lie exactly at 25.000 m at recorded precision. No accepted fixes tie at 50 or 100 m. A rescue crosses into tolerance and a spoil crosses out. Precision uses accepted fixes only. Wrong fixes per attempt include every attempted rejection in the denominator.

| Limit (m) | Prior within (%) | Always within (%) | Rescues | Spoils | Wrong | Wrong/attempt (%) | Precision (%) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 25 | 4.41 | 28.26 | 14,731 | 659 | 13,770 | 23.34 | 53.01 |
| 50 | 15.00 | 50.90 | 21,598 | 422 | 3,303 | 5.60 | 88.73 |
| 100 | 36.13 | 65.25 | 17,263 | 84 | 811 | 1.37 | 97.23 |

At a search radius of 100 m, 1,608 of 9,870 accepted fixes within 100 m increased error. A forecast of accepted success therefore measures only part of the value of an attempt.

## Equal attempt budgets

Rank all opportunities within each group before replay. Use the top fraction rounded down, with the same permutation for random selection and ties (seed 20261220). Geometry and texture rank by decreasing source-calibrated logistic probability of acceptance within 100 m. Texture adds map texture to search geometry. The radius rule prioritizes the largest search radius to target uncertain priors. Choices use no measured errors. The rankings stay fixed across tolerances. This batch comparison needs the entire candidate list and cannot establish online performance. The random result is one draw. In G2, G6, G7 the calibrated geometry score is constant within each group, so the tie rule reproduces random selection exactly.

Pooled percentages below weight opportunities equally. The error quantiles include all final estimates. Update coverage counts accepted fixes per opportunity. Rescues, spoils, wrong fixes and precision use 100 m. Dashes mark undefined ratios.

| Budget (%) | Rule | Attempts | Updates (%) | Within 25 m (%) | Within 50 m (%) | Within 100 m (%) | Rescues / spoils | Wrong/attempt (%) | Precision (%) | Median / p95 (m) |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | never | 0 | 0.00 | 4.41 | 15.00 | 36.13 | 0 / 0 | — | — | 164.1 / 968.0 |
| 25 | geometry | 14,746 | 12.16 | 10.19 | 23.50 | 42.48 | 3,760 / 17 | 0.55 | 98.87 | 134.3 / 958.1 |
| 25 | radius | 14,746 | 11.12 | 10.05 | 24.46 | 46.35 | 6,032 / 4 | 2.56 | 94.24 | 112.8 / 923.6 |
| 25 | random | 14,746 | 12.42 | 10.37 | 24.02 | 43.46 | 4,343 / 22 | 1.33 | 97.32 | 128.7 / 956.8 |
| 25 | texture | 14,746 | 14.59 | 11.06 | 24.57 | 42.68 | 3,880 / 18 | 0.77 | 98.69 | 134.4 / 959.7 |
| 50 | geometry | 29,496 | 24.59 | 16.16 | 32.41 | 49.91 | 8,153 / 28 | 0.99 | 97.99 | 100.4 / 946.4 |
| 50 | radius | 29,496 | 23.91 | 16.67 | 35.20 | 56.75 | 12,193 / 30 | 2.18 | 95.45 | 80.0 / 895.6 |
| 50 | random | 29,496 | 24.90 | 16.32 | 32.97 | 50.78 | 8,680 / 41 | 1.33 | 97.32 | 96.8 / 944.4 |
| 50 | texture | 29,496 | 27.87 | 17.88 | 34.61 | 50.95 | 8,788 / 49 | 1.07 | 98.08 | 96.0 / 944.7 |
| 75 | geometry | 44,244 | 37.07 | 22.18 | 41.57 | 57.43 | 12,633 / 70 | 1.20 | 97.56 | 71.4 / 930.1 |
| 75 | radius | 44,244 | 37.11 | 22.91 | 44.68 | 63.93 | 16,464 / 65 | 1.77 | 96.42 | 60.4 / 895.6 |
| 75 | random | 44,244 | 37.13 | 22.21 | 41.75 | 57.89 | 12,902 / 67 | 1.37 | 97.23 | 70.3 / 924.0 |
| 75 | texture | 44,244 | 39.43 | 23.63 | 43.35 | 58.60 | 13,316 / 62 | 1.26 | 97.60 | 66.8 / 923.1 |
| 100 | always | 58,995 | 49.67 | 28.26 | 50.90 | 65.25 | 17,263 / 84 | 1.37 | 97.23 | 48.0 / 895.6 |

For the half budget at 100 m the exact expected pooled result under random selection is 50.69% with a standard deviation of 0.09 percentage points. This uses the finite population variance of gains (+1 for a rescue, −1 for a spoil and zero otherwise) under sampling without replacement within groups. It measures selection randomness on these fixed opportunities only.

## Variation across geographic groups

Each difference subtracts geometry from texture and weights groups equally. Positive final differences favour texture. Positive wrong-fix differences favour geometry. Scenario matching also fixes the quota within each radius and offset index so policies cannot exploit differences in the mix of radii. All nine rows of a photo remain together for uncertainty and influence calculations. Omission changes the mean of fixed scores without refitting the forecasts.

As a post hoc risk screen, use zero additional wrong accepts per attempt. The upper limit is the mean paired difference plus the one-sided 95% Student t critical value with six degrees of freedom times the standard error over seven groups. All upper limits exceed zero. The calculation assumes independent, approximately normal group differences. Shared training flights, few groups and rare events weaken that assumption. These pointwise summaries cannot provide a safety guarantee or a prospectively frozen margin.

| Match | Budget (%) | Limit (m) | Final difference (pp) | Omit one group (pp) | Wrong difference (pp) | Upper limit (pp) |
|---|---:|---:|---:|---:|---:|---:|
| scenario | 25 | 25 | 0.47 | 0.22 to 0.72 | 1.53 | 4.39 |
| scenario | 25 | 50 | 0.56 | 0.10 to 0.98 | 0.66 | 2.45 |
| scenario | 25 | 100 | 0.54 | 0.22 to 0.75 | -0.14 | 0.20 |
| scenario | 50 | 25 | 0.94 | 0.47 to 1.31 | 0.97 | 2.86 |
| scenario | 50 | 50 | 1.22 | 0.64 to 1.75 | -0.04 | 1.07 |
| scenario | 50 | 100 | 0.82 | 0.34 to 1.11 | -0.16 | 0.11 |
| scenario | 75 | 25 | 0.68 | 0.40 to 0.94 | 0.58 | 1.44 |
| scenario | 75 | 50 | 0.96 | 0.56 to 1.25 | -0.02 | 0.45 |
| scenario | 75 | 100 | 0.59 | 0.30 to 0.79 | -0.04 | 0.20 |
| site | 25 | 25 | 0.39 | 0.05 to 0.67 | 2.96 | 5.48 |
| site | 25 | 50 | 0.36 | -0.20 to 0.94 | 1.34 | 3.39 |
| site | 25 | 100 | -0.12 | -0.77 to 0.49 | 0.08 | 0.65 |
| site | 50 | 25 | 0.96 | 0.45 to 1.39 | 1.79 | 3.68 |
| site | 50 | 50 | 1.19 | 0.42 to 1.87 | 0.36 | 1.39 |
| site | 50 | 100 | 0.44 | -0.38 to 1.15 | 0.02 | 0.31 |
| site | 75 | 25 | 0.98 | 0.74 to 1.25 | 0.70 | 1.65 |
| site | 75 | 50 | 1.17 | 0.79 to 1.55 | 0.20 | 0.64 |
| site | 75 | 100 | 0.92 | 0.49 to 1.41 | 0.09 | 0.35 |

At half the attempts and 100 m, the final percentage within tolerance varies by site. G2 contains the historical localizer development region.

| Group | Attempts | Random (%) | Radius (%) | Geometry (%) | Texture (%) | Texture minus geometry (pp) |
|---|---:|---:|---:|---:|---:|---:|
| G1 | 8,406 | 41.82 | 44.78 | 39.79 | 45.18 | 5.39 |
| G2 | 6,687 | 62.88 | 73.19 | 62.88 | 59.08 | -3.80 |
| G3 | 2,083 | 41.68 | 44.54 | 38.71 | 40.36 | 1.66 |
| G4 | 1,102 | 40.91 | 43.31 | 38.87 | 40.09 | 1.22 |
| G5 | 603 | 35.82 | 35.82 | 35.49 | 35.49 | 0.00 |
| G6 | 8,005 | 50.77 | 56.60 | 50.77 | 52.55 | 1.77 |
| G7 | 2,610 | 63.52 | 73.87 | 63.52 | 60.36 | -3.16 |

## Cost sensitivity

The amortized estimate counts recorded matcher seconds for attempted rows plus one setup per photo with any attempt. The separate estimate charges the full setup for every attempted draw. Earlier calls may have warmed the matcher cache in both estimates. Both exclude feature extraction, prediction and ranking. The last three columns add hypothetical total forecast overhead to the amortized estimate for every opportunity, including skipped ones. See the separate [forecast timing experiment](dev_models.md#forecast-overhead) for measured overhead. Attempt budgets do not equalize time.

| Rule at 50% | Separate s/opportunity | Amortized s/opportunity | Add 1 ms | Add 10 ms | Add 100 ms |
|---|---:|---:|---:|---:|---:|
| random | 0.8563 | 0.5850 | — | — | — |
| geometry | 0.7874 | 0.5163 | 0.5173 | 0.5263 | 0.6163 |
| texture | 0.7976 | 0.5105 | 0.5115 | 0.5205 | 0.6105 |
| radius | 1.0852 | 0.8141 | — | — | — |

At this budget, 5.79 ms of extra texture overhead per opportunity relative to geometry would erase its apparent amortized time advantage. With separate setups, texture already costs more before charging for forecasting.

## Reproduction

After generating `build/p1/dev/locked.csv`, run `.venv/bin/python -B -m scripts.p1.dev_navigation`. The script checks both forecasts against the development file digest and each key, label and calibrated texture score against the quarantined P0 cache within an absolute probability tolerance of 0.000001. It fits no models and runs no localization. `build/p1/dev_navigation/curves.csv` contains all pooled and group outcomes and cost scenarios. `paired.csv` gives contrasts and each omitted-group mean. `random.csv` gives exact random selection moments under site quotas. `inputs.sha256` records input identities.
