# P0 decision for the Swiss surveys

**20 December 2026 · Retrospective transfer with zero target labels · Evaluation closed**

The new study has two survey-referenced sites with exposure logs and independent ground observations. Use the ground projection of the array centre as the reference. Keep all Chinese development findings, the flight 06 quarantine and the separate v1 reservation unchanged. The [latest source check](evidence.md) did not recover exposure or survey records capable of settling that flight. This study answers a narrower question about transfer across two aerial survey pipelines.

| Survey | Images inspected for eligibility | Retained | Survey observations checked on retained images | Horizontal RMSE | Maximum | Reserved attempts |
|---|---:|---:|---:|---:|---:|---:|
| [Yverdon, HEIG-VD 0045](yverdon.md) | 97 | 25 | 94 withheld in turn, 18 markers | 0.182 m | 0.475 m | 225 |
| [Vufflens, EPFL and UNIGE IGN6](navigation.md) | 295 | 110 | 155 checks on 14 markers distinct from calibration | 0.234 m | 0.683 m | 990 |

These errors measure horizontal disagreement at the surveyed elevations. At Yverdon each measured point was withheld from the orientation estimate used to check it. At Vufflens the test observations were kept separate from calibration marks. The checks measure different things and should not be pooled. They give evidence about projection accuracy without directly surveying every image centre.

## Decisions on the four critical issues

1. **Ground reference.** Preserve raw trigger and receiver logs, flight-specific camera calibration, source hashes and every inclusion decision. Join by original image identifier and exposure time. Check the camera and antenna trajectories and surveyed point projections. Yverdon required three or more manually pinned measurements. Vufflens required a valid sensor pose and independent marker evidence. Use IGN8 for calibration checks only. Its two discrepant marker IDs were never reassigned. All 440 of its photos stay out of the test.
2. **Alignment.** Transform projected and local tangent-frame coordinates to a common geographic reference. Track the three distinct quantities of receiver location, camera position and ground intersection. Check the vertical datum against 69 points. Use the [terrain and registration audit](elevation.md), including failed and ambiguous windows. Retain both sites without fitting a global correction from test image matches.
3. **Future labels.** A target label cannot enter the input contract. A private simulator constructs one prior at a time. The probability model receives only twelve numeric map and search features. The localization input uses untagged RGB samples, an isolated cache and descriptors generated directly from the verified map. Capture times establish association. They say nothing about when a correctness label became available. Local recalibration remains disabled. See the [earlier timing audit](../p0/chronology.md).
4. **Untouched outcomes.** The two Swiss map boxes are at least 14.9 km apart and more than 6,650 km from all previous study areas. None of the selected raw files matched the digests of the 6,774 original or 1,821 reserved queries. The new images were unique both before and after decoding. Keep 135 images and all nine draws per image. The [protocol](protocol.md) records decisions made after seeing reference diagnostics and before observing any study outcome. Keep the [Norwegian and UK surveys](survey.md) in reserve. Do not substitute a new site after scoring.

## Evidence and verification

The [local input lock](../../configs/p0_next_lock.json) covers the sources, exact priors, opaque sample keys, derived positions, anonymous RGB arrays, reference maps, registration checks, environment versions, frozen models and study code. Its outcome flag is closed. The [SSD source folder](../../build/p0_next/UAV-P0-Swiss-Evidence/) contains 256 verified source copies totaling 7,151,351,549 bytes and a separate digest manifest. It includes location records. Keep this folder with the evaluator.

| Check | Yverdon | Vufflens |
|---|---:|---:|
| Largest horizontal camera-to-ground-centre shift | 0.54 m | 38.87 m |
| Native source tiles | 49 | 72 |
| Output grid width × height | 68,096 × 68,096 | 77,824 × 88,064 |
| Direct pixel interpolation checks | 945 | 1,410 |
| Checks sampling across a source seam | 501 | 759 |
| Smallest extra margin after search and largest crop | 9,103 px | 8,939 px |

The grid checks used direct projection and interpolation of source values. The maximum difference was below two levels per channel on an 8-bit scale. These checks validate the resampling and mosaic joins. External image registration is a separate measurement. Both sites use 20 cm source overviews on a 10 cm computational grid. An independent reviewer identified a footprint mismatch with the matcher’s fixed scale threshold before any outcomes. The [dated amendment](protocol.md#pre-outcome-amendment-on-grid-spacing) records the reason and remaining scale limitations.

The end-to-end input test used only generated data. The frozen matcher recovered the synthetic origin, with 1,024 inliers and an empty cache afterward. The complete test suite passed 543 tests with slow checks enabled. No models ran on either Swiss test set. No prediction, localization performance, safety result or ground-truth label delivery time is inferred from these checks.

## What remains uncertain

- The [HEIG-VD survey](https://huggingface.co/datasets/heig-vd-geo/scop-datasets/blob/main/datasets/p4rtk_yverdon_2020/README.md) and [IGN6](https://zenodo.org/records/4705381) support a physical check independent of the study localizer. Many exposures have sparse survey evidence. In 78 of the 110 Vufflens photos there is only one independent marker. Ignoring attitude entirely leaves the separate 100 m stress check inconclusive for 21 photos. The primary analysis retains its recorded pose and uncertainty assumptions.
- The 2023 [SWISSIMAGE](https://www.swisstopo.admin.ch/en/orthoimage-swissimage-10) maps © swisstopo are conventional terrain-corrected aerial orthophotos acquired after the flights. Ground LiDAR supports a registration peak in the blocks containing 3 of 25 and 24 of 110 centres. The three blocks with supported ground discrepancies above 5 m were at least 385 m from the nearest test centre, measured to the block edge. One elevated-feature discrepancy of 8.82 m occurs in a block intersecting ten 100 m circles. Roof lean and temporal changes can affect such measurements. There is no local alignment guarantee.
- The 5 m and 10 m radii are conditional sensitivity choices. At the 100 m endpoint, an accepted fix whose classification depends on the assumed location must retain both possible labels. Withhold the single score and show paired bounds. The outcomes are still unavailable by design.
- The regions were unused for model development in this project. Their metadata, survey observations and maps were examined for eligibility and integrity. Public pretraining overlap cannot be ruled out. The local lock has neither an external timestamp nor a separate security domain. Two sites with known controls do not establish population reliability, satellite-map performance or flight safety.

See [reproduction and custody](reproduce.md), [independent geometry review](independent.md), [separate implementation review](lock_review.md) and [the v1 decision history](../p0/README.md).
