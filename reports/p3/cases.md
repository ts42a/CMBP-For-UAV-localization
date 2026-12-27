# Two accepted fixes on one development flight

Both cases use A0 and a 1,000 m search in the quarantined development cohort. Among the flight and radius combinations, region 01 at 1,000 m had the largest count of wrong accepts. Within that cell, separately for each class, rank the attempts by prior error, fix error and inlier count. Use average ranks for ties and minimize the sum of squared distances from the three median ranks. Break any remaining tie by attempt key. Forecasts played no part in selection. These examples illustrate the two classes and cannot estimate their frequency.

| Result at 100 m | Class size | Prior east, north (m) | Fix east, north (m) | Error before → after (m) | Inliers | Texture raw → calibrated |
|---|---:|---:|---:|---:|---:|---:|
| Within tolerance | 584 | -341, +389 | +16, +19 | 517 → 25 | 22 | 93% → 81% |
| Beyond tolerance | 196 | -256, +530 | -335, +256 | 588 → 421 | 21 | 65% → 64% |

Offsets resolve the WGS84 geodesic distance and initial bearing from the recorded image centre into east and north components. Distances and offsets are rounded separately. We checked the fit coordinates and the 20-inlier acceptance rule in the saved records. Both fixes reduced recorded error, but only the first met the benchmark. The physical position at exposure remains unverified.

The M1 texture probabilities precede the image and use a source-only fixed-effects calibration fitted with G1 held out. The retrospective examples use previously examined data. Frame keys and unrounded vectors remain in the private reproduction files.
