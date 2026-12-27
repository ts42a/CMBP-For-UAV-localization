# Swiss P1 results

**The constant 0.5 forecast had lower Brier loss at both sites.** With equal weight per site, the frozen texture and search geometry model scored 0.459806 against 0.250000 for the constant. The prespecified difference, constant loss minus model loss, was **−0.209806**. Doubling every reference uncertainty radius left the result unchanged.

## What the localizer returned

The event required both acceptance under `patch_20` and a WGS84 error of at most 100 m from the ground projection of the image centre. All 135 photos contributed three draws at each of 100, 300 and 1,000 m search radius. Every rejection counted as zero. The table gives counts across attempts. The two columns for distance cover accepted fixes only.

| Site | Photos | Attempts | Rejected | Accepted | Within 100 m | Beyond 100 m | Ambiguous at 5 m | Ambiguous at 10 m | Software failures |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Yverdon | 25 | 225 | 220 | 5 | 2 | 3 | 0 | 0 | 0 |
| Vufflens | 110 | 990 | 960 | 30 | 5 | 25 | 0 | 0 | 0 |
| Total | 135 | 1,215 | 1,180 | 35 | 7 | 28 | 0 | 0 | 0 |

All 1,180 rejections had fewer than 20 inliers in the selected patch fit. Neither site produced an empty window or a tile-centre fallback. The 28 accepted fixes beyond 100 m also scored zero. Both output files covered the full locked roster with unique IDs and matching search counts. No attempt was missing or excluded.

## Paired Brier differences

The [protocol](../p0_next/protocol.md) sets the uncertainty radius to the larger of 5 m and the geometry sensitivity plus 1.5 m. This gave 5 m for every photo. For each accepted fix at distance *d* and radius *u*, success required *d* + *u* ≤ 100 m and failure required *d* − *u* > 100 m. Between those limits both labels would be retained, using the same label for the two forecasts. No accepted fix fell in that interval at either radius, so the lower and upper differences coincide.

| Site | Constant Brier | Texture Brier | 5 m lower | 5 m upper | 10 m lower | 10 m upper |
|---|---:|---:|---:|---:|---:|---:|
| Yverdon | 0.250000 | 0.452895 | −0.202895 | −0.202895 | −0.202895 | −0.202895 |
| Vufflens | 0.250000 | 0.466717 | −0.216717 | −0.216717 | −0.216717 | −0.216717 |
| Equal-site mean | 0.250000 | 0.459806 | −0.209806 | −0.209806 | −0.209806 | −0.209806 |

Losses were averaged over the nine attempts per photo, over photos within each site and finally over the two sites equally. Leaving out Yverdon gives −0.216717. Leaving out Vufflens gives −0.202895. Both remain below the zero boundary. With two sites, each omission simply recovers the other site's estimate.

Only seven attempts met the event definition. The comparison shows that this development-trained probability model transferred poorly relative to the fixed comparator on the two surveys with zero target support labels. A forecast of 0.5 still assigned half the probability mass to an event that rarely occurred. Its lower loss provides no evidence of good calibration.

The nine draws share a photo, and each site contributes only one survey. The [reference checks](../p0_next/README.md) used selected photos with visible survey markers and 2023 aerial orthophotos acquired after the flights. The 5 m and 10 m bounds are sensitivity checks with no specified probability coverage. This retrospective result cannot establish population performance, satellite-map transfer or flight safety.

## Execution and audit

The [execution seal](../../configs/p1_execution.json) binds the [procedure](procedure.md), [map receipt](map_receipt.json), code and private rosters. On 20 December 2026 UTC the evaluator sealed [all forecasts](forecast_receipt.json) at 21:09:53. The [independent forecast check](independent.md) finished at 21:10:19. Matching started at 21:12:52 and finished at 22:08:29. Workers ran in separate macOS sandboxes on one machine. These are local records without an external timestamp or independent institutional custody.

The [scorer](../../scripts/p1/score.py) checked the phase order, input and result digests, exact attempt membership and acceptance rule. It computed the bounds using exact arithmetic on the recorded probabilities and checked agreement with the [frozen adjudicator](../../scripts/p0_next/adjudication.py). The [full-precision report](evaluation.json) includes the phase receipts and private ledger digest. Its SHA-256 is `3add7ebe334eceee6e4b0488786fa7832fc79abfdbf36a7d7776df8208a843a8`.
