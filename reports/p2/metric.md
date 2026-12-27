# What changes when ground distances govern matching?

**The apparent benefit of the height rule depends on the comparison.** In region 11, moving to metric imagery and verification reduced A2’s advantage over the smaller A1 bank from 16.02 to 8.81 percentage points. Relative to the original A0 bank, the corresponding changes were −0.10 and +0.65 points. The new calculations are exploratory. The original noninferiority decision stands. No alternative was selected.

## What was compared

The [analysis plan](design.md) restricts the comparison to the mechanism regions in the [historical protocol](../crop_policy_v1/PROTOCOL.md). Use 245 photos after quarantine in 06, 134 in 10 and 580 in 11. Each has nine attempts combining three radii with three simulated prior offsets. The 8,631 attempts include empty searches. All three regions use S1.33 and S2 (1,366 and 2,048 native pixels). Region 11 also uses S3 and S4.5 (3,072 and 4,608). The [original five-region comparison](operating.md) has a different denominator.

All counts use the recorded reference centre. A valid fit needs at least six mutual matches, plausible scale and a projected centre inside the crop. Acceptance requires at least 20 inliers. A correct accept is within 100 m using WGS84 distance rounded to the nearest millimetre. A wrong accept exceeds 100 m. On rejection the final estimate retains the prior. Each bank takes the largest inlier count, breaking ties by retrieval rank and then listed size. A0 uses S2 and S3. A1 uses S1.33 and S2. A2 in 11 uses S3 and S4.5 except for two photos that revert to A0 under the original height rule.

## Map and coordinate checks

The GeoTIFF corners agreed with the supplied coordinates to within 0.00001 m. Agreement between fields from one release cannot certify absolute position. We also repeated [P0's independent Sentinel-2 registration](../p0/registration.md), including rotated controls. [Every date](metric_registration.csv) reproduced. In 06, 32 of 36 positive windows passed. In 11, 21 of 24 passed. All five dates qualified with zero median displacement on a 10 m grid and no rotated passes. In 10 only 7 of 24 passed, one rotated control passed and neither date qualified. Treat region 10 as unresolved. None of these tests provides surveyed Chinese control points or verifies the UAV centres.

For each tile, let \(m_x,m_y\) be adjacent-pixel ground distances on WGS84 at its centre, with east right and south down. For a native side \(s\), set \(L=s\sqrt{m_x m_y}\) and \(g=L/448\). The original raster covers \(s m_x\) by \(s m_y\) metres. The equal-area square uses side \(L\). The enlarged square uses side \(s m_y\). Each requested ground length is converted to a source width and height, rounded to even pixels. All verification images use the same 448 × 448 canvas. The enlarged condition also changes area and ground sampling.

For the metric similarity fit, each canvas axis uses its own realised metres per pixel. We convert the fitted centre back along both axes to longitude and latitude. The residual circle has radius \(14g\) m with scale limits \(0.25g\) to \(4g\) m per query pixel. These bounds use the original rung for all three shapes. The pixel baseline uses a 14-pixel circle and scale limits 0.25 to 4. The [grid table](metric_geometry.csv) gives nominal conversions at 1,024 pixels for reference only. Retrieval uses cosine similarity.

At S2 in 11 the mean native span was 477.0 × 609.8 m. The equal-area side was about 539.5 m and the enlarged side about 609.8 m, increasing area by 27.8%. Across all regions the equal-area rounding error stayed within 0.11%. At nine samples per tile and shape, including corners, the largest local-coordinate discrepancy from the ellipsoidal calculation was 0.06653 m or less. This checks the approximation only.

## Reproduction and changed retrieval

The [execution receipt](metric_audit.json) records 259,551 single-size outcomes across the tested methods. On the original images, all 27,702 archived single-size outcomes matched for fit status, inliers, acceptance and correctness. Every original candidate list matched. All 27,556 patch fits agreed on the winning tile and position within 1 mm. There were 62 empty searches. The [independent review](geometry_review.md) describes what was recomputed from the images and what depends on saved fits.

| Region | Attempts | Empty | Archived size outcomes | Fixed mutual pairs | Changed candidate order or membership | Changed membership |
|---|---:|---:|---:|---:|---:|---:|
| 06 | 2,205 | 8 | 4,410 | 18,491,298 | 1,533 | 696 |
| 10 | 1,206 | 43 | 2,412 | 7,444,454 | 835 | 339 |
| 11 | 5,220 | 11 | 20,880 | 96,792,373 | 3,742 | 1,707 |

The original index used 1,024-pixel native squares. We rebuilt all 2,076 retrieval tiles as equal-area ground squares, re-embedded them with the same DINOv2 model at 224 pixels and repeated ranking and verification. The centres, search windows, radii and tie rules stayed fixed. Of 8,631 attempts, 6,110 had a different ordered candidate list. In 2,742 at least one member changed. These figures describe retrieval. A different list need not yield a different winner.

## Where the bank comparisons change

Each cell gives **correct / wrong accepts** at the same 100 m endpoint. All five rows use the original OpenCV similarity procedure. The first two use identical matches. Rows two through four use common metric limits for each size and the original retrieval lists. The last row changes retrieval as well as verification imagery.

| Fit and image | 06 A1 | 10 A1 | 11 A0 | 11 A1 | 11 A2 | 11 A2 − A0, pp | 11 A2 − A1, pp |
|---|---:|---:|---:|---:|---:|---:|---:|
| Original pixels | 1,320 / 13 | 53 / 4 | 4,646 / 65 | 3,805 / 54 | 4,641 / 77 | −0.10 | +16.02 |
| Metric fit on original raster | 1,359 / 6 | 65 / 0 | 4,848 / 16 | 4,404 / 27 | 4,873 / 12 | +0.48 | +8.98 |
| Equal-area square | 1,376 / 0 | 107 / 0 | 4,860 / 11 | 4,408 / 13 | 4,888 / 12 | +0.54 | +9.20 |
| Enlarged square | 1,197 / 0 | 15 / 0 | 4,838 / 7 | 4,538 / 6 | 4,738 / 7 | −1.92 | +3.83 |
| Equal area including retrieval | 1,379 / 2 | 107 / 0 | 4,840 / 17 | 4,414 / 16 | 4,874 / 14 | +0.65 | +8.81 |

In 11, most of the reduction in the A2 versus A1 difference was already visible when only the fit and residual units changed. The enlarged square reversed the ordering of A2 and A0 relative to the equal-area square. This arm holds the original rung’s metric tolerance and scale limits fixed. The [earlier ground-square arm](operating.md) changed the effective tolerance too, giving +2.85 points for A2 minus A1. Its planned comparison and the additional intervals reported after inspection have separate evidential status.

Changing retrieval alone relative to fixed-list equal-area verification gave 22 correct-accept gains and 19 losses for A1 in 06, with two new wrong accepts, both over 500 m. In 10 there were no gains or losses. For A0 in 11 there were 33 gains and 53 losses, with six more wrong accepts. For A2 the counts were 32 gains and 46 losses, with two more wrong accepts. These paired changes show why the candidate-list comparison alone is insufficient.

In the full metric pass in 11, A2 gained 66 correct accepts and lost 32 relative to A0. The final estimate after fallback was within 100 m on 4,909 attempts with A2 and 4,867 with A0. A2 had one accepted error over 500 m, A0 had none. These outcomes are repeated simulated perturbations of 580 photos. Even a cell with zero observed wrong accepts cannot establish safety.

## Separate the fit from the residual rule

The [paired solver](../../scripts/p2/similarity.cpp) crossed the similarity model and residual circle on 122,728,125 original-image mutual pairs over 1,272,560 rotation sets. Each cell uses the same sequence of two-point samples from a fixed xorshift32 generator seeded with 20260927. Each can stop at a different prefix according to its consensus, with confidence 0.999 and a maximum of 2,000 samples. The winning consensus gives the support before a closed-form least-squares refit. This solver differs from OpenCV. Compare rows within this table to isolate the coordinates and the tolerance.

| Fit | Residual circle | 06 A1 | 10 A1 | 11 A0 | 11 A1 | 11 A2 |
|---|---|---:|---:|---:|---:|---:|
| Pixel | Pixel | 1,302 / 6 | 29 / 5 | 4,641 / 71 | 3,835 / 43 | 4,652 / 91 |
| Pixel | Metre | 1,276 / 2 | 21 / 2 | 4,593 / 38 | 3,831 / 35 | 4,570 / 47 |
| Metre | Pixel | 1,344 / 0 | 51 / 0 | 4,845 / 13 | 4,413 / 33 | 4,865 / 9 |
| Metre | Metre | 1,343 / 0 | 65 / 0 | 4,857 / 15 | 4,416 / 29 | 4,877 / 11 |

In region 11 for A0, switching solvers at the pixel baseline gained 38 correct accepts and lost 43. Within the paired solver, changing only the model to metres gained 208 and lost four. Then changing the residual circle gained 15 and lost three. Changing the circle first, with the pixel model, reduced correct accepts by 48. The result depends on which transform generated the residuals.

## Detail, tolerance and extent

The historical 294-pixel control reduced the potential token count from 1,024 to 441. Here the filtered arm reduces the S1.33 equal-area image from 448 to 294 by area averaging, then returns it to 448 by bilinear interpolation. This keeps the 32 × 32 token grid and original mask. Filtering can mix pixels near a padded edge. Valid map tokens are means per candidate crop. Matches are mean mutual pairs per crop and rotation. The query averages 639.25 valid tokens per rotation. Each row covers 25,599 candidate crops in 06 or 13,227 in 10, counting repeated retrievals. Every one yielded a plausible fit in at least one rotation.

| Region | Equal-area condition | Map tokens | Matches | Plausible fits across rotations | Correct | Wrong | Over 500 m |
|---|---|---:|---:|---:|---:|---:|---:|
| 06 | S1.33 | 1,014.19 | 103.08 | 203,814 | 1,358 | 0 | 0 |
| 06 | S1.33 filtered | 1,014.19 | 97.23 | 204,013 | 1,117 | 2 | 0 |
| 06 | S1.33 with S2 tolerance | 1,014.19 | 103.08 | 204,192 | 1,677 | 257 | 91 |
| 06 | S1.33 with S2 tolerance and scale limits | 1,014.19 | 103.08 | 203,901 | 1,677 | 257 | 91 |
| 06 | S2 | 995.10 | 100.61 | 204,444 | 412 | 0 | 0 |
| 10 | S1.33 | 1,012.08 | 86.45 | 105,625 | 107 | 0 | 0 |
| 10 | S1.33 filtered | 1,012.08 | 84.07 | 105,601 | 65 | 0 | 0 |
| 10 | S1.33 with S2 tolerance | 1,012.08 | 86.45 | 105,691 | 369 | 208 | 37 |
| 10 | S1.33 with S2 tolerance and scale limits | 1,012.08 | 86.45 | 105,567 | 369 | 208 | 37 |
| 10 | S2 | 990.65 | 86.47 | 105,715 | 0 | 0 | 0 |

- **Detail.** Filtering produced 20 gains and 261 losses of correct accepts in 06, and 32 gains and 74 losses in 10. These differences persist with the same token count and acceptance rule.
- **Tolerance.** On unchanged S1.33 correspondences, increasing the radius from about 11.70 to 17.54 m in 06 added 319 correct and 257 wrong accepts. In 10, increasing it from 11.12 to 16.67 m added 262 correct and 208 wrong accepts. Changing the scale bounds next affected the number of plausible fits, with unchanged counts of correct and wrong accepts.
- **Extent.** Under common S2 metre limits the smaller crop gained 1,269 correct accepts and lost four in 06 relative to S2. It gained 369 and lost none in 10. It also produced all 465 wrong accepts in this comparison. At a fixed canvas size the field of view and ground sampling still change together. These results cannot isolate a causal height effect.

## Data behind the comparisons

Each summary includes counts, precision, severe errors, prior fallback, 95th percentile final error, tokens, reciprocal matches, plausible fits and support. The paired tables give first minus second in fractions of attempts. Gains and losses concern correct accepts. The final column uses the prior on rejection.

| Region | Sizes and banks | Paired changes |
|---|---|---|
| 06 | [30 summaries](metric_06.csv) | [37 comparisons](metric_pairs_06.csv) |
| 10 | [30 summaries](metric_10.csv) | [37 comparisons](metric_pairs_10.csv) |
| 11 | [63 summaries](metric_11.csv) | [104 comparisons](metric_pairs_11.csv) |

See [reproduction](reproduce.md#new-geometry-and-detail-controls) and the [height and terrain tests](verification.md#a2-with-terrain-at-each-simulated-prior).
