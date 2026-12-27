# Crop policy at the original acceptance rule

**Retain A0 as the benchmark.** In region 06 the smaller A1 bank increased correct accepts, but the historical test failed to establish acceptable risk. In region 11 the metadata rule A2 met the historical noninferiority criterion for correct accepts without showing superiority to A0. In 04 it selected A0 on every frame. No new cutoff or crop policy was selected.

The [historical protocol](../crop_policy_v1/PROTOCOL.md) kept a plausible similarity fit with at least 20 inliers. A0 used S2 and S3. A1 used S1.33 and S2. The [A2 metadata rule](../../configs/crop_policy_v1/a2_bank_map.yaml) selected A1 in 05, 06 and 10, A0 in 04, and S3 with S4.5 in 11, subject to the A0 fallback below. A size of S2 means a 2,048-pixel side on the source map. The two crops competed by inlier count, then earlier retrieval rank, then listed order.

A1 was selected using pilot data from 01, 02 and 05. Earlier A0 results helped motivate the regions, the scale ladder and the hypotheses. All five regions are development data. The [historical record](../crop_policy_v1/RESULTS.md) places the protocol lock before the new crop runs. An amendment specifying analysis details followed the start of output generation. The authors reported they had yet to inspect those new outcomes.

## Coverage, precision and risk

Coverage is the percentage of attempts accepted. AC and wrong count accepts within and beyond 100 m of the recorded reference. Risk is wrong accepts per attempt. Precision is AC divided by accepts. The severe column counts accepted errors strictly over 500 m, a subset of wrong accepts. These are the observed operating points with acceptance held fixed.

| Region | Arm | Attempts | AC | Wrong | Rejected | Coverage | Risk | Precision | Severe |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 06 original | A0 | 3,006 | 336 | 122 | 2,548 | 15.24% | 4.06% | 73.36% | 26 |
| 06 original | A1 | 3,006 | 1,321 | 236 | 1,449 | 51.80% | 7.85% | 84.84% | 7 |
| 06 original | A2 | 3,006 | 1,321 | 236 | 1,449 | 51.80% | 7.85% | 84.84% | 7 |
| 06 quarantine | A0 | 2,205 | 330 | 36 | 1,839 | 16.60% | 1.63% | 90.16% | 22 |
| 06 quarantine | A1 | 2,205 | 1,320 | 13 | 872 | 60.45% | 0.59% | 99.02% | 4 |
| 06 quarantine | A2 | 2,205 | 1,320 | 13 | 872 | 60.45% | 0.59% | 99.02% | 4 |
| 10 | A0 | 1,206 | 8 | 4 | 1,194 | 1.00% | 0.33% | 66.67% | 1 |
| 10 | A1 | 1,206 | 53 | 4 | 1,149 | 4.73% | 0.33% | 92.98% | 1 |
| 10 | A2 | 1,206 | 53 | 4 | 1,149 | 4.73% | 0.33% | 92.98% | 1 |
| 11 | A0 | 5,220 | 4,646 | 65 | 509 | 90.25% | 1.25% | 98.62% | 13 |
| 11 | A1 | 5,220 | 3,805 | 54 | 1,361 | 73.93% | 1.03% | 98.60% | 12 |
| 11 | A2 | 5,220 | 4,641 | 77 | 502 | 90.38% | 1.48% | 98.37% | 13 |
| 04 | A0 | 6,552 | 5,804 | 40 | 708 | 89.19% | 0.61% | 99.32% | 9 |
| 04 | A1 | 6,552 | 5,731 | 41 | 780 | 88.10% | 0.63% | 99.29% | 10 |
| 04 | A2 | 6,552 | 5,804 | 40 | 708 | 89.19% | 0.61% | 99.32% | 9 |
| 05 | A0 | 3,141 | 534 | 31 | 2,576 | 17.99% | 0.99% | 94.51% | 11 |
| 05 | A1 | 3,141 | 877 | 56 | 2,208 | 29.70% | 1.78% | 94.00% | 22 |
| 05 | A2 | 3,141 | 877 | 56 | 2,208 | 29.70% | 1.78% | 94.00% | 22 |

In 06, A1 accepted 1,099 additional fixes on the original data. Precision rose, yet it produced 114 more wrong accepts. The 95th percentile among wrong accepts fell from 830.3 to 384.5 m. The opposite frequency and severity trends matter when choosing a loss function. No mission cost or guaranteed reference accuracy makes either 100 m or 500 m a safety limit. We retain the protocol's 100 m benchmark for comparability, use 25 and 50 m to test sensitivity, and count errors over five times the primary tolerance to reveal large misses.

## Which decisions survived replay?

Differences are in percentage points (pp) per attempt. The [replayed tests](operating_replay.json) reproduce the two fixed sequences, both decision tables, block sensitivities and mechanism comparisons. The two families address different questions.

- **Region 06, family P.** A1 minus A0 AC was +32.77 pp (96% interval +19.69 to +45.51, H1). This exceeded the +20 pp point target. The wrong-accept difference was +3.79 pp. Its one-sided 98% upper bound was +8.39 pp, above the +1 pp margin (H2). The upper bound remained above the margin with 500 m blocks (+7.32), 2 km blocks (+10.39), the 1 km grid (+11.25) and the percentile block bootstrap (+8.34). Decision row P1 withheld adoption for this reason. Failure to establish noninferiority does not prove an increase of a specific size. A1 also missed the 95% precision point target. Only 21 of 22 blocks contained an accept. The protocol's minimum of 59 independent zero-error units for a 95% precision lower bound was never established for any policy in any region.
- **Single sizes in 06.** H3 fell outside the sequence after H2 failed. S1.33 minus S2 AC was +32.07 pp (96% interval +18.90 to +44.90). S1.33 alone gave **1,300/3,006 (43.2%)**. The two-size A1 gave **1,321/3,006 (43.9%)**. Dropping S3 from A0 left AC at 336 and reduced wrong accepts from 122 to 106.
- **Regions 11 and 04, family H.** With equal region weights, A2 minus A1 AC was +8.56 pp (99% interval +5.70 to +11.44, H4). The 11 component was +16.02 pp and the 04 component +1.11 pp. Against A0, region 11 was −0.10 pp (99% interval −1.27 to +1.07). The one-sided 99.5% lower bound was −1.27 pp, above the −2 pp noninferiority margin (H5). The 04 component is exactly zero by construction. Row Q1 favours A2 over the constant smaller pair in these two regions. A2 produced five fewer correct accepts and 12 more wrong accepts than A0 in 11.
- **Regions 10 and 05.** A0 in 10 succeeded in one of nine blocks, A1 in four. The descriptive result is row P0, sparse. A1 minus A0 was +3.73 pp (96% interval approximately 0 to +8.33, exact p = 0.25). The lower endpoint is numerical zero. Region 05 was buffered near the pilot frames and contributes to the descriptive size comparison. Its +10.92 pp AC change (95% interval +7.09 to +14.79) came with 25 additional wrong accepts.

## What changed after quarantine?

The [P0 reference audit](../p0/README.md) excluded all of 06/93–184. Three of those 92 photos were already pilots. Removing the remaining 89 photos removes 801 paired attempts. The same predictions, priors and labels remain on the retained keys. Of 236 historical A1 wrong accepts, **223** were on the excluded photos. No reassigned position enters this comparison.

The additional 06 A1 minus A0 estimate is +44.90 pp AC (96% interval +33.21 to +56.72) and −1.04 pp wrong accepts (−2.39 to +0.36). The descriptive one-sided 98% upper bound of +0.36 pp is below the old margin. This subset was defined after the outcomes were known. It cannot reopen H2 or authorize a change. The **25 m** result illustrates the dependence on tolerance. A1 then produced 334 wrong accepts to A0's 139, with a +13.48 pp upper bound on the increase per attempt.

### Retaining the prior after a rejection

For each attempt, an accepted fix replaces the simulated prior. A rescue moves the estimate into tolerance. A loss moves it out. Even an accepted fix within tolerance can worsen error, as 56 of the original 1,321 A1 successes in 06 did. The table reports final success across all attempts. A2 has the same counts as A1 in 06.

| Region 06 | Arm | Final within 25 m | Within 50 m | Within 100 m | Rescues / losses at 100 m | Final median / p95 / p99 (m) | Final over 500 m |
|---|---|---:|---:|---:|---:|---:|---:|
| Original | Prior | 135 | 450 | 1,083 | — | 170.2 / 980.7 / 1,323.3 | 616 |
| Original | A0 | 340 | 697 | 1,281 | 214 / 16 | 137.8 / 961.7 / 1,318.4 | 515 |
| Original | A1 | 1,060 | 1,502 | 1,868 | 808 / 23 | 50.1 / 878.3 / 1,320.3 | 295 |
| Quarantine | Prior | 95 | 328 | 797 | — | 172.1 / 994.6 / 1,326.5 | 465 |
| Quarantine | A0 | 303 | 584 | 1,004 | 209 / 2 | 119.5 / 966.7 / 1,323.3 | 395 |
| Quarantine | A1 | 1,024 | 1,392 | 1,602 | 808 / 3 | 26.8 / 892.0 / 1,326.5 | 217 |

At 100 m the A1 gain after fallback was +19.53 pp originally (96% interval +11.50 to +27.36) and +27.12 pp after quarantine (+19.91 to +34.39). Despite the drop in the median and p95, the p99 remained above 1.3 km. See [every region and tolerance](operating_tables.md), [per-arm errors and coverage](operating.csv) and [paired differences and bounds](operating_pairs.csv). These post hoc calculations use simulated priors without persistent drift or a measured cost of wrong updates.

## What the archived mechanism controls isolate

The control arms and their triggers were planned. Interpretation rules in amendment A3 followed disclosure of point tallies. All mechanism intervals are descriptive. This section concerns the historical pixel solver. The [P2 design](design.md) defines the separate metric and fixed-canvas checks.

### Detail and residual tolerance

In region 06 each of these single sizes used 33,769 candidate crops on the original attempts. Valid tokens are averaged over those crops including repeated evaluations. Mutual matches and inliers are means for the winning fit over 2,933 attempts with a fit, before applying the 20-inlier rule. The metre tolerance is the nominal geometric-mean scale times the pixel threshold. The original pixel circle maps to an ellipse on the ground.

| Arm | Canvas | Tokens possible / valid | Mutual | Inliers | Tolerance (px / m) | AC | Wrong | Precision |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| S2 | 448 | 1,024 / 997.7 | 123.9 | 16.2 | 14 / 17.50 | 336 | 106 | 76.02% |
| S1.33 | 448 | 1,024 / 1,013.0 | 138.2 | 23.1 | 14 / 11.68 | 1,300 | 223 | 85.36% |
| M-GSD | 294 | 441 / 435.7 | 90.7 | 18.0 | 14 / 17.79 | 821 | 107 | 88.47% |
| M-TOL | 448 | 1,024 / 1,013.0 | 139.5 | 32.9 | 20.99 / 17.50 | 1,693 | 681 | 71.31% |

M-GSD retains the 1,366-pixel S1.33 extent and approximates S2 sampling. AC exceeded S2 by +16.13 pp (95% interval +8.57 to +23.58) and fell below S1.33 by 15.93 pp (difference interval −22.03 to −9.76). It changes both image detail and the token budget. M-TOL changes only the fit tolerance from S1.33. It increased wrong accepts by +15.24 pp (+10.69 to +19.65), including 116 errors over 500 m versus zero with S1.33. After quarantine, wrong accepts still rose from 8 to 256 (+11.25 pp, +7.22 to +15.04). In sparse region 10 the corresponding counts were 0 and 147. See [all control diagnostics](operating_diagnostics.csv).

### Enlarged squares in region 11

The planned M-ANISO arm ran in 10 and 11 because the nominal axis ratio reached 1.25. The planned sign check in 11 did not flip. The following **95% intervals were requested after the estimates were seen**. They carry no decision.

| Historical geometry | AC for A0 / A1 / A2 | Wrong for A0 / A1 / A2 | A2 minus A1 AC (pp) | A2 minus A0 AC (pp) |
|---|---|---|---:|---:|
| Raster square | 4,646 / 3,805 / 4,641 | 65 / 54 / 77 | +16.02 [+12.31, +19.76] | −0.10 [−1.00, +0.81] |
| Enlarged ground square | 4,882 / 4,640 / 4,789 | 23 / 27 / 42 | +2.85 [+0.71, +5.01] | −1.78 [−3.40, −0.21] |

At S2, 2,048 rows remained fixed and columns rose from 2,048 to 2,612, increasing area by 27.5%. Nominal sampling rose from 1.201 to 1.356 m per canvas pixel and tolerance from 16.81 to 18.98 m. These coupled changes prevent attribution to shape alone. The −2 pp noninferiority conclusion cannot be transferred to the enlarged geometry. Region 10 has two enlarged single sizes only. S1.33 gave 25 correct accepts and S2 gave zero. The full banks cannot be reconstructed there.

The [archived square comparison](../../experiments/crop_policy_v1/analysis/aniso_desc.py) used fixed regional pairs. Enforcing A2's fallback on the first two photos of 11 changed one accepted raster-square error, no accepted enlarged-square errors and no 100 m classifications. The severity tables use the fallback.

## What the metadata measure

A2 used the frozen regional median of recorded height minus bilinearly sampled SRTM terrain at the supplied position, scaled by nominal map spacing and anchored to region 03. If a photo's raw height differed by **more than** 50 m from the full regional raw median, A2 reverted to A0. This used full-flight summaries and location-dependent terrain. It cannot stand in for an independently verified, timely height feed.

Recomputing all 344 region 06 samples from tile N32E109 reproduced six negatives on 06/93–98. On 06_0096 the recorded altitude was 2.35 m below the interpolated surface, reported as **−2.4 m** after rounding. All six triggered fallback, fell in the disputed sequence and were removed in quarantine. The retained minimum was 256.23 m. The regional median rose from 307.88 to 309.10 m, with the original policy held fixed. This resolves the arithmetic. The physical cause remains unidentified. The [release audit](../p0/README.md) records a later EGM96 height description and conflicting angle conventions. It cannot certify the original exposure association, height datum, terrain at exposure, camera calibration or attitude.

The same single-size winners appeared in both cohorts. Regions 10, 06 and 05 tied at S1.33, 04 chose S2, and 11 chose S3. In 10 the lead over S0.89 was only four attempts. Spearman correlation with the frozen regional metadata proxy was 0.894 for tied rung ranks (two-sided exact **12/120 = 0.10**). Multiplication by region-specific pixel spacing broke the three-way tie, giving 1.000 (**2/120 = 0.0167**). These five regional winners are descriptive. A causal height or camera-footprint claim needs measured intrinsics, attitude, terrain and vertical references plus repeated heights at the same sites.

## Denominators, inference and verification

The archived ladder includes 2,125 photos, each with three simulated offsets at each of 100, 300 and 1,000 m. Of 6,644 original nonpilot photos, 4,405 were in five other regions and 114 were buffered out in 05. The [selection and buffer](../crop_policy_v1/PROTOCOL.md) precede this replay. Across 19,125 original attempts per size, all 253 empty windows remain rejected. Of 2,586 attempts with reference outside the search radius, A0 succeeded on 1,118. The radius limits tile centres. After quarantine there were 2,036 photos, 18,324 attempts, 188 empty windows and 2,485 outside-radius attempts. The 1,118 A0 successes outside the radius remained.

The historical tests paired the same region, filename, variant, radius and offset. The replay checked centre, candidate order, retrieval fields, acceptance and WGS84 distances at recorded precision. The derived A0 matched all 19,125 frozen attempts under the protocol's reproduction criteria. The 06 contingency counts matched [P0](../p0/crops.json) for every bank, single size and control in both cohorts.

The protocol grouped nine perturbations together in 1 km along-track blocks constructed by serial number, with a 500 m break rule and a minimum size of five frames. The order is a blocking convention, without assuming capture chronology. The original block counts for 06, 10, 11, 04 and 05 were 22, 9, 76, 82 and 21. Rebuilding blocks on the retained 06 photos gave 16. Sign-flip inversion used exact enumeration through 20 blocks, otherwise 200,000 draws with seed 20261119. The historical bootstrap sensitivities used 9,999 draws. The 500 m scheme collapsed 11 to a single block. Sign symmetry and independent blocks are assumptions. Along-track dependence can make intervals too narrow. They do not describe uncertainty across new sites.

The parameters and decisions in the [historical replay](operating_replay.json) take precedence. The [additional paired table](operating_pairs.csv) uses x minus y in fractions of attempts. Its two-sided pointwise intervals use 96% in 06 and 10, 99% in 11 and 04, and 95% in 05 and for controls. Wrong-fix upper bounds use the corresponding half-alpha tail. Identical binary outcomes receive a zero difference and an empty interval. Matching outcomes alone cannot establish structural equivalence. Quarantine, new bounds, fallback performance, severity and tied-rank calculations are exploratory. No new significance decision or multiplicity correction was applied.

Run from the project root with the local historical data and P0 files present.

```sh
shasum -a 256 -c reports/p2/operating_inputs.sha256
.venv/bin/python -B -m scripts.p2.operating --check
.venv/bin/python -B -m unittest discover -s tests -p 'test_p2_operating*.py'
```

The [audit](../../scripts/p2/operating.py) and [replay](../../scripts/p2/operating_replay.py) verify the [input hashes](operating_inputs.sha256) before computing. Omitting `--check` regenerates the aggregate CSV, JSON and navigation tables only. This replay uses the saved crop fits. It does not rerun the image matcher or use transfer-site data.
