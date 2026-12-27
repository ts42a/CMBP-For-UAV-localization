# Independent image and log check

**Recommendation. Quarantine flight 06 image serials 93–184 from label-dependent analysis.** Image serials 93–178 likely correspond to log rows six places later. The next six images show a different pass and lack a supported assignment in either indexing scheme. Preserve all raw records. A candidate reassignment should remain a sensitivity analysis until the source flight log or an independently surveyed reference resolves it.

This check used only the raw UAV-VisLoc release, including the JPEGs, flight CSVs and GeoTIFFs. I had the target interval in advance. I did not inspect the study matcher, its predictions, prior analyses or the manuscript. The checks are exploratory. No weights or coordinates from the study entered either image estimator. No labels were changed.

## Flight 06

I attempted every image from 99 through 184, plus the six preceding images and the first image after the interval. I also checked all adjacent pairs in the flight. Serial means the number in the JPEG filename. A lag of +6 compares image i to CSV record i+6, in filename order. The interval crosses two turns, so the difference in metres varies.

| Image serials | Raster matches passing the screen | Median distance to published center | Median distance at +6 | Interpretation |
|---|---:|---:|---:|---|
| 93–98 | 0/6 | — | — | Two groups of nearly stationary low-height log entries conflict with continuous aerial motion. No independent raster fix. |
| 99–135 | 25/37 | 362.5 m | 13.3 m | First pass |
| 136–178 | 27/43 | 363.6 m | 14.2 m | Return pass |
| 179–184 | 6/6 | 231.9 m | 349.2 m | Neither assignment fits the next pass |

Both passes together gave 52 supported matches out of 80. All 52 were closer at +6. The nominal discrepancy had an interquartile range of 354.7–369.7 m and median of 363.1 m. At +6 the range was 8.1–19.4 m with a median of 13.6 m and maximum of 44.5 m. Relaxing the correlation threshold to 0.15 retained 69, tightening it to 0.25 retained 11, and every retained match favored +6 in both checks. The primary screen left 28 of the 86 requested images unresolved by the raster. These include wooded ground, edge clipping and the first turn. Visual inspection of the image pairs showed consistent reservoir bends, rows of houses, terraced roads, ponds and the road along the next shoreline. Several weak peaks on featureless forest or water landed on unrelated scenery.

The six images after the return pass had nominal discrepancies of 152–334 m and +6 discrepancies of 346–368 m. The turn into that pass appears in the photographs six images before the corresponding change in logged heading. Each subsequent photograph overlaps its predecessor through the nominal start of the next pass. That pass contains 43 images and 37 logged positions. Its first logged position is already well along the pass. The evidence is consistent with missing records at the start. It does not support interpolating labels for those six images.

### Motion evidence independent of the map

I estimated image motion from consecutive 1/8-resolution grayscale JPEGs. I kept the best 120 reciprocal ORB correspondences by Hamming distance and fitted a 2D similarity transform about the image center with a 4 px robust residual threshold. A usable estimate required at least 30 inliers and a 35% inlier fraction. No CSV field entered the fit. I compared apparent scene rotation with the opposite of the wrapped change in Phi1. I also compared horizontal and vertical image displacement with changes in Omega and Kappa using Pearson correlation. These empirical relationships check synchronization without an altitude or terrain model.

| Pair ending serials | Usable pairs | Median absolute yaw disagreement, nominal / +6 | Horizontal correlation, nominal / +6 | Vertical correlation, nominal / +6 |
|---|---:|---:|---:|---:|
| 13–92 | 78 | 1.14° / 3.00° | 0.93 / 0.25 | 0.78 / −0.06 |
| 94–135 | 42 | 3.39° / 1.47° | 0.05 / 0.92 | 0.17 / 0.81 |
| 137–178 | 42 | 4.51° / 1.46° | 0.20 / 0.78 | 0.11 / 0.73 |
| 186–221 | 36 | 1.19° / 3.63° | 0.85 / 0.26 | 0.85 / 0.03 |
| 223–332 | 108 | 1.52° / 4.08° | 0.89 / −0.06 | 0.74 / −0.13 |

The pair crossing the first turn failed the inlier screen. Across the 84 within-pass pairs, +6 gave the smallest median yaw disagreement (1.47°) of all integer lags −12 through +12. The next best was 3.19° and the nominal result was 4.05°. I resampled six nonoverlapping blocks of seven pairs with replacement separately in each pass, maintaining 42 pairs per pass in each of 2,000 replicates. All replicates selected +6. The central 95% of the bootstrap differences in median disagreement (nominal minus +6) spanned 2.22° to 3.56°. This measures internal stability on two selected passes. It cannot estimate label accuracy on unseen flights.

### Raster evidence and limitations

I read WGS84 pixel-area GeoTIFF tiepoints and scales directly, using a local east and south metric grid and each tile's stored offset. I searched the full flight 06 map without query positions, timestamps or per-query angles. Only complete rotated template windows were scored. A coarse search used 4 m pixels, widths 230–371 m, and 5° yaw steps covering −35° through +5° and 145° through 185°, based on the two visible pass directions. I correlated signed, clipped Gaussian high-pass intensities and refined four spatially distinct candidate peaks at 2 m resolution across scale and yaw. The exploratory screen required normalized correlation at least 0.20 and an advantage of at least 0.04 over the next retained peak more than 75 m away. It has no calibrated probability interpretation. Thresholds were chosen after visual pilot checks. Map hypotheses were compared with the CSV only after localization.

The map provides a relative check against the supplied imagery. Terrain, off-nadir pose, scene changes, image-center versus platform position, choice of template and possible georeferencing error all affect the residuals. Adjacent images share ground. A small image-to-map discrepancy does not establish surveyed ground truth. The +6 result concerns row association and cannot settle the exact geodetic position of each exposure.

## Seeded comparison across the release

I drew 16 adjacent-pair end serials without replacement in each flight using Python's random.Random with seed 657311 plus the integer flight number, from sorted available adjacent filename pairs. Flight 06 excluded ends 93–185. The first eight draws in each flight also received the raster check.

| Flight | Usable motion pairs / 16 | Median nominal yaw disagreement | Raster matches passing / 8 |
|---|---:|---:|---:|
| 01 | 12 | 1.43° | 0 |
| 02 | 14 | 1.12° | 4 |
| 03 | 16 | 0.25° | 7 |
| 04 | 16 | 0.57° | 7 |
| 05 | 14 | 0.90° | 0 |
| 06 | 16 | 0.89° | 1 |
| 07 | 16 | unavailable | 0 |
| 08 | 14 | 0.51° | 1 |
| 09 | 16 | 0.17° | 1 |
| 10 | 15 | 1.08° | 0 |
| 11 | 16 | 0.46° | 3 |

Of 176 pairs, 165 yielded usable motion. Of those, 149 also had logged yaw, with median disagreement 0.59°. Nominal yaw beat +6 in 125 of 148 pairs where both comparisons were available. The 24 of 88 control images passing the raster screen all favored nominal over +6, with a nominal median discrepancy of 26.0 m and interquartile range 13.1–34.8 m. No conclusion about absolute accuracy follows for the 64 unsupported controls.

Outside flight 06 the control search used a window up to 1.1 km each side of the logged position, Phi1 ±15° and flight-specific approximate scales informed by motion and typical log spacing. This favors nominal positions and cannot rule out larger or differently oriented errors. Flight 07 had no yaw and only a 50 m tall map. A narrower westbound strip search yielded no supported fixes. Flight 09 used all four GeoTIFF tiepoints. These are diagnostic comparisons, with limited coverage and unequal search conditions across flights.

## Reproduction

Run from the repository root with the existing project environment. Per-image diagnostics, candidate coordinates and visual sheets remain in the ignored directory `build/p0/controls/`. Use the screen in `controls_map.supported` before interpreting any peak. CSVs retain weak and failed hypotheses for auditability. The separate targeted follow-up on flights 05 and 08 does not enter these aggregate estimates.

```sh
.venv/bin/python -B scripts/p0/controls.py
.venv/bin/python -B scripts/p0/controls_map.py
.venv/bin/python -B scripts/p0/controls_summary.py --sheets
.venv/bin/python -B scripts/p0/controls_followup.py
.venv/bin/python -B -m unittest discover -s tests -p 'test_p0_controls.py' -v
```
