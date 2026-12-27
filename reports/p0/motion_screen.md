# Consecutive image and pose screen for the original UAV-VisLoc flights

## Screen fixed before the release-wide run

This is a development diagnostic. The earlier controls already identified the flight 06 issue and motivated follow-up on 05 and 08. These criteria were set after that work, before extracting or inspecting the new release-wide motion results. They give exploratory flags, without significance tests or a claim of independent validation.

* Attempt every adjacent filename pair within each of the 11 original flights, including transitions. Serial i denotes the pair from i−1 to i. This tests filename order, which may differ from capture order. Keep failures and missing yaw distinct. Use the existing image-only ORB and similarity fit in `scripts/p0/controls.py` unchanged. Compare apparent rotation against the negative change of Phi1 using absolute wrapped error in degrees. Lag L compares pair i with the log pair ending at filename serial i+L. Never wrap at file boundaries.
* Slide a 32-pair window by one. Require at least 12 usable pairs with nominal yaw in **each** 16-pair half. Rank integer lags −12 through +12 by median error. Every competing lag must cover exactly the same usable pairs as zero. Exclude unavailable lags and record how many compete. A provisional offset needs a unique nonzero winner, a reduction of at least 0.5° and 40% from nominal, and strictly lower errors on at least two thirds of the pairs. For a persistent flag require the same unique winner in both halves. Report overlapping or touching windows of the same flag and lag as one span, with window counts. Spans mark support windows, not inferred correction boundaries.
* As a short-interval warning, scan 12-pair windows with at least ten usable nominal comparisons. Require the same full-window winner and absolute gain rules, at least 50% relative reduction and at least 75% strict wins. These flags alone cannot establish offsets.
* Flag eligible 32-pair windows with nominal median error at least 3°, runs of at least three successive nominal errors above 10°, and individual errors above 30°. Report spans of at least five consecutive failed motion fits and missing yaw. For candidate offsets compare horizontal/vertical motion correlations with Omega/Kappa changes at zero and candidate lag over the flagged span. These empirical correlations are supporting diagnostics only.
* Keep frame-level records local under `build/p0/motion_screen/`. Do not modify labels. No predictions, revised data or held-out flights enter this screen. Overlapping windows are dependent. A flat yaw signal, weak visual overlap, short disruptions, file boundaries and lags beyond ±12 can hide errors. Relative rotation cannot validate absolute location, clock time or constant heading bias.

## Findings

**Flight 06 was the only flight with a persistent offset, at +6.** Outside 06, zero lag uniquely minimized error in 4,880 of 4,925 eligible 32-pair windows. In the remaining 45 windows, the best lag improved the median by less than 0.5°. There is no support here for a further reassignment. The gaps below remain unresolved.

The original folders contained 6,774 JPEGs with corresponding unique CSV filenames. We attempted all 6,763 within-flight pairs. Of 6,043 usable image motions, 6,014 could be compared with yaw. The 29 remaining pairs were all in flight 07, whose log has no yaw. A total of 5,962 scored pairs fell in at least one eligible 32-pair window. Of 5,237 eligible windows, 5,020 had all 25 lags available. Each half-window comparison used the same set of lags as its full window.

| Flight | Pairs | Fits | With yaw | Nominal median (°) | Scored pairs in 32-pair windows | Eligible 32 | Zero wins in 32 | Eligible 12 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 01 | 816 | 637 | 637 | 1.170 | 620 | 329 | 329 | 508 |
| 02 | 1070 | 781 | 781 | 1.054 | 762 | 516 | 516 | 696 |
| 03 | 767 | 762 | 762 | 0.287 | 762 | 736 | 736 | 756 |
| 04 | 737 | 726 | 726 | 0.802 | 726 | 706 | 706 | 726 |
| 05 | 472 | 466 | 466 | 0.787 | 466 | 441 | 441 | 461 |
| 06 | 343 | 335 | 335 | 1.610 | 335 | 312 | 224 | 332 |
| 07 | 29 | 29 | 0 | — | 0 | 0 | 0 | 0 |
| 08 | 1032 | 830 | 830 | 0.530 | 814 | 793 | 755 | 819 |
| 09 | 765 | 761 | 761 | 0.237 | 761 | 734 | 734 | 754 |
| 10 | 143 | 133 | 133 | 1.026 | 133 | 112 | 105 | 124 |
| 11 | 589 | 583 | 583 | 0.416 | 583 | 558 | 558 | 578 |
| Total | 6763 | 6043 | 6014 | — | 5962 | 5237 | 5104 | 5754 |

### Offset flags and short warnings

The table pools distinct scored pairs within each union of flagged windows. Thresholds apply to individual windows. A pooled median can differ from all the window medians, as in flight 04. The two correlation columns give Pearson r for displacement against change in the indicated log field. Each arrow goes from nominal to candidate lag.

| Flight | Pair ends | Flag | Lag | Windows | Scored pairs | Median (°) | Horizontal / Omega | Vertical / Kappa |
|---|---|---|---:|---:|---:|---|---|---|
| 06 | 87–189 | Persistent | +6 | 46 | 100 | 3.787 → 1.507 | 0.096 → 0.750 | 0.151 → 0.527 |
| 06 | 109–191 | Provisional only | +6 | 28 | 82 | 4.200 → 1.679 | 0.072 → 0.673 | 0.143 → 0.577 |
| 04 | 266–280 | Short | −11 | 4 | 13 | 1.897 → 1.549 | 0.946 → 0.279 | 0.937 → 0.086 |
| 08 | 315–326 | Short | +9 | 1 | 12 | 1.053 → 0.484 | 0.906 → −0.019 | 0.491 → −0.130 |
| 08 | 607–618 | Short | −11 | 1 | 11 | 1.675 → 0.540 | 0.628 → 0.299 | 0.897 → 0.277 |
| 10 | 42–53 | Short | +9 | 1 | 12 | 1.576 → 0.547 | 0.754 → 0.255 | 0.370 → 0.785 |

On 04 and 08, both displacement correlations favored the original association. On 10 the two axes disagreed. These short warnings are weak, given the many candidate lags and overlapping windows. On 06, 53 short windows favored +6 across ends 90–130 and 134–185. Eleven others favored inconsistent alternatives over overlapping spans, including −12 at 131–142 (one window), −9 at 132–144 (two) and 160–175 (four), +2 at 137–150 (three) and +8 at 141–152 (one). Full span diagnostics are in the local summary.

Only 06 crossed the 3° nominal median threshold, with 61 windows spanning ends 89–191. Ends 142, 179 and 185 on 06 were the only individual disagreements above 30°. No flight had three consecutive errors above 10°. The broad +6 spans include neighboring pairs by construction. They do not extend or refine the image-level interval in [the earlier controls](controls.md).

### Missing coverage

Of 720 failed motion estimates, 520 had fewer than 30 reciprocal matches. The following flights had runs of at least five failed fits, listed by pair end. All 16 usable pairs through end 211 on flight 08 were outside eligible 32-pair windows. The first part of 08 therefore lacks a sustained alignment check.

| Flight | Runs | Pair ends |
|---|---:|---|
| 01 | 16 | 32–40, 120–127, 193–201, 203–207, 257–265, 275–287, 354–371, 438–443, 445–453, 517–534, 553–557, 608–617, 684–697, 734–739, 768–772, 775–779 |
| 02 | 15 | 40–49, 57–65, 139–152, 158–164, 248–274, 346–356, 358–372, 458–476, 481–485, 557–584, 672–701, 768–773, 776–800, 891–920, 999–1025 |
| 08 | 3 | 2–116, 132–146, 148–211 |

## Reproduction

From the repository root, run the following with the original development release present. The extractor uses two workers and one OpenCV thread per worker. It creates separate per-flight motion CSVs, `windows.csv` for eligible windows, and `summary.json` for input log hashes, motion hashes, software versions, coverage and flags. It does not write to the earlier controls directory.

```sh
OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python -B scripts/p0/motion_screen.py
.venv/bin/python -B -m unittest discover -s tests -p 'test_p0_motion_screen.py' -v
```

The SHA-256 of this file up to and including the line ending after the last screening rule, excluding the following blank line, was `2f82619c60093d9dee5006674508cb75d67ddfdb4e7e5878b39db8aa27d3ab1b`. An independent calculation using the same extracted motions, original yaw records and Python standard-library medians reproduced all 10,991 eligible windows and classifications.

A second full extraction with OpenCV 4.13.0 and NumPy 2.4.6 reproduced all 11 motion files, the window table and summary byte for byte. The SHA-256 was `17182bda703fc002bee6ba95096596bdbf94ca8f8fd5a4954776b92fac5b66a6` for `windows.csv` and `9ee2fa725b92c14c1b075d6f515899bdda6fe4d9b1bdd192fca2e6dd73ce7209` for `summary.json` with this script version.
