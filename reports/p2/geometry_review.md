# Independent review of the P2 geometry controls

**All three regional audits passed.** Independent calculations reproduced the original and metric retrieval lists for every attempt and reproduced the scored summaries and paired changes. I checked the numerical tables and discussion in the [geometry report](metric.md) against these results. The checks establish local consistency. Registration in 10 remains unresolved, and no region has a surveyed camera reference.

The [design](design.md) limits this review to retrospective development checks. I read the P2 implementation and the frozen M4 protocol, then wrote [separate checks](../../scripts/p2/review/geometry_review.py) that do not import the P2 execution or scoring modules. The main audit reads completed records and compares recomputed quantities with each output. A separate retrieval audit extracts only global descriptors from eligible development photos. It repeats the retrieval calculation against the two sealed map tables. Neither check runs patch localization or selects a policy.

| Region reviewed | Photos | Attempts | Empty windows | Archived rung outcomes | Saved pairs | Rotation sets | Scored rows | Summaries | Paired comparisons | Saved fits checked |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 06 | 245 | 2,205 | 8 | 4,410 | 18,491,298 | 189,744 | 46,305 | 30 | 37 | 24 |
| 10 | 134 | 1,206 | 43 | 2,412 | 7,444,454 | 88,768 | 25,326 | 30 | 37 | 23 |
| 11 | 580 | 5,220 | 11 | 20,880 | 96,792,373 | 994,048 | 187,920 | 63 | 104 | 48 |
| Total | 959 | 8,631 | 62 | 27,702 | 122,728,125 | 1,272,560 | 259,551 | 123 | 178 | 95 |

Across all 27,556 archived patch fits, the winning tile, rotation, inliers and winning match count agreed and predicted centres differed by at most 1 mm. The remaining 146 historical outcomes came from empty search windows, counted once per tested size. The review checks the [combined receipt](metric_audit.json) against each regional audit and writes counts and SHA-256 digests under `build/p2/geometry_qa/`.

## Independent retrieval replay

The [query extractor](../../scripts/p2/review/geometry_queries.py) read 959 original, checksum-verified development photos and used the pinned DINOv2 ViT-S/14 on one CPU thread. Each photo has four 384-component retrieval vectors at 0°, 90°, 180° and 270°. The [lookup verifier](../../scripts/p2/review/geometry_lookup.py) evaluates the maximum float32 cosine score over rotations within each reconstructed window, sorting by descending score and then ascending tile ID. It checks every ordered list including empty windows, and checks original scores against M4. This audit uses the sealed map embeddings and re-extracts only the queries.

| Region | Attempts per index | Window tiles per index, counted with repetitions | Selected tiles per index | Original list differences | Metric list differences | Largest absolute M4 score difference |
|---|---:|---:|---:|---:|---:|---:|
| 06 | 2,205 | 82,569 | 25,599 | 0 | 0 | 0 |
| 10 | 1,206 | 27,582 | 13,227 | 0 | 0 | 0 |
| 11 | 5,220 | 275,103 | 63,542 | 0 | 0 | 0 |
| Total | 8,631 | 385,254 | 102,368 | 0 | 0 | 0 |

The two indices returned different ordered lists on 6,110 attempts. Membership differed on 2,742 of them. Neither index had tied adjacent scores within or at the top-20 cutoff. Each independently recomputed list matched the corresponding original or metric execution.

Run the checks from the project root with the original local data and sealed build. The extractor verifies existing query caches on reuse. The final step compares both audits with the archived files and the combined receipt.

```sh
.venv/bin/python -B -m scripts.p2.review.geometry_queries 10 06 11
.venv/bin/python -B -m scripts.p2.review.geometry_lookup 06 10 11
.venv/bin/python -B -m scripts.p2.review.geometry_review --integrated 06 10 11
```

## What was checked

- **Inputs and retrieval.** Compare the original CSV, M4 pilot exclusions, P0 ledger, photo checksums, run receipts, map products, completion records, JSON and NPZ files. Read the GeoTIFF tie point, WGS84 pixel-area metadata and native grid. Reconstruct the seeded priors and radius windows. Verify every original candidate in rank order and require both lists to be unique, within the same window and of the prescribed length. The separate retrieval replay above independently checks rankings.
- **Geometry.** Check local east and south spacing against WGS84 curvature radii. Independently derive the nearest-even crop dimensions, token coverage, area ratios and metre tolerances. Compare projected offsets to ellipsoidal distances at the centre, edge midpoints and corners. Across the 2,076 tiles, the largest discrepancy on this nine-point grid was 0.06653 m or less. Rounding the equal-area verification dimensions changed area by less than 0.09%. The 1,024-pixel retrieval rows in [metric_geometry.csv](metric_geometry.csv) give a nominal 448-canvas tolerance only. Retrieval uses cosine scores.
- **Matches and fits.** Reconstruct each rotated query grid and verify that each saved set uses distinct in-range query and valid satellite tokens. Check every original-crop match total and winning match count. Refit only the first recorded winner per method, rung and acceptance state for the six original-crop methods, checking support, scale, bounds and centre. No new winner was chosen. The four compiled cells agreed with a separate complex-number solver and least-squares refit on 12 synthetic inputs, including anisotropy and outliers. Four synthetic matrices checked mutual-nearest ties and dimensions against NumPy. The NPZ stores original-crop pairs. The archived records omit alternative-crop pairs and the losing models. I checked the code and aggregate counts for those cases.
- **Scoring.** Recompute acceptance at 20 inliers and correctness at an inclusive 100 m after millimetre rounding against the recorded centre. Compare archived statuses, inliers, labels and patch outputs, allowing 1 mm position difference. Rebuild banks by support, earlier retrieval rank and then smaller listed rung. Check every scored row, aggregate and paired change in correct, wrong and fallback outcomes against the saved tables. The fallback distance uses the simulated prior on every rejection, including an empty search.
- **Map controls.** Check the stored Sentinel scene array digests and recompute pass counts and qualification from saved positive and rotated peaks. The registration check assesses map consistency at the sampled windows. It cannot establish surveyed accuracy or camera position.

## Interpretation

The coordinate fit and residual rule are distinct. For east and south spacing per canvas pixel \(d_x,d_y\), put \(g=\sqrt{d_xd_y}\). The crossed solver uses unit axes or \((d_x/g,d_y/g)\) for the fit, then expresses residuals in the selected circle's units. Thus the metre circle has radius \(14g\) and its scale interval is \([0.25g,4g]\) metres per query pixel. The two-by-two cells consume prefixes of one deterministic hypothesis stream. Their adaptive stopping times can differ. Support comes from the winning consensus before refitting. A solver effect remains possible when comparing these cells with OpenCV.

The equal-area and enlarged variants use the original rung's metre tolerance and scale bounds, even when the source dimensions change. At S1.33 the filtered control retains the 448 canvas and original mask. The wider tolerance and wider scale controls reuse the same equal-area correspondences in the implementation. Comparing S1.33 with S2 under common metre limits still changes the sampling distance and field of view together.

**Region 06.** Three dates qualified for a small registration shift. There were 11, 10 and 11 passing windows of 12 respectively, with no rotated passes. Among 2,205 attempts the equal-area S1.33 fit produced 1,358 correct and zero wrong accepts. Filtering produced 1,117 correct and two wrong accepts, with 20 gains and 261 losses in correct accepts. The wider tolerance gave 1,677 correct and 257 wrong accepts, including 91 errors beyond 500 m. Changing the scale limits preserved these counts. Retrieval on the equal-area index changed 1,533 ordered lists, including 696 membership changes. Correct accepts at S1.33 increased by three on balance, from 23 gains and 20 losses. One wrong accept beyond 500 m appeared.

**Region 10.** Registration remains unresolved. Only 5 of 12 and 2 of 12 windows passed on the two dates, with one rotated pass on the first date. The equal-area S1.33 fit had 107 correct and zero wrong accepts. Filtering reduced correct accepts to 65, with 32 gains and 74 losses on paired attempts. The wider tolerance alone produced 369 correct and 208 wrong accepts, including 37 errors over 500 m. The subsequent scale-bound change preserved these counts. The 835 changes in ordered candidate lists included 339 changes of membership, yet equal-area retrieval gave zero gains or losses in correct S1.33 accepts against fixed-list equal-area verification. These are repeated attempts on 134 photos with unverified reference centres. They do not measure physical footprint, altitude effects or deployment safety.

**Region 11.** Both dates qualified for a small shift, with 21 of 24 windows passing and no rotated passes. Retrieval on the equal-area index changed 3,742 ordered lists including 1,707 changes of membership. A2 used S3 and S4.5 except for two photos outside the ±50 m band around the regional median metadata height. Their 18 attempts reverted to A0. The following differences are in percentage points of correct accepts over all 5,220 attempts, with the same override applied throughout.

| Geometry and retrieval | A2 minus A1 | A2 minus A0 | A2 correct | A2 wrong |
|---|---:|---:|---:|---:|
| Original pixel fit | +16.02 | −0.10 | 4,641 | 77 |
| Metric fit on original raster | +8.98 | +0.48 | 4,873 | 12 |
| Equal-area verification | +9.20 | +0.54 | 4,888 | 12 |
| Enlarged verification | +3.83 | −1.92 | 4,738 | 7 |
| Equal-area retrieval and verification | +8.81 | +0.65 | 4,874 | 14 |

With equal-area retrieval and verification, A2 gained 66 correct accepts and lost 32 relative to A0. A2 had three fewer wrong accepts in total. One A2 accepted error exceeded 500 m and no A0 accepted error did. The direction of the A2 versus A0 comparison changed with geometry. The height rule remains a metadata proxy on these development photos.
