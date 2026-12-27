# Independent review of the operating comparison

**Retain the historical A0 benchmark.** I reproduced the decisions in the [operating audit](operating.md) from the Chinese attempt files. The smaller A1 bank in 06 missed the wrong-fix limit and the point target for precision. The metadata rule A2 in 11 met the historical correct-accept noninferiority test without demonstrating superiority over A0. A2 and A0 coincide by construction in 04.

This review covers the archived controls in item 15 and the operating comparison in item 16. The [separate local and terrain review](verification_terrain.md) covers items 11–13. All checks here concern recorded coordinates in development regions. The review used no transfer-site records, new image matches, fitted source models or revised acceptance cutoffs.

## What reproduced

- I checked the 74 [input hashes](operating_inputs.sha256), reconstructed the three-region A1 pilot selection, then rebuilt the test roster from the pilot keys, original CSVs, region 05 buffer and [P0 exclusions](../p0/README.md). There were 2,125 photos × nine attempts originally and 2,036 × nine after quarantine. All 253 original empty windows and all 188 retained empty windows remained rejections.
- The [independent reconstruction](../../scripts/p2/review/archive.py) obtained ranks from the candidate lists and selected the winner by inliers, rank and listed order. It checked centre coordinates, retrieval fields, WGS84 errors at stored precision and the 20-inlier rule. The derived A0 matched the full-run reference on all 19,125 attempts. The 06 and 11 height overrides covered six and two photos respectively.
- The [table checks](../../scripts/p2/review/check_operating.py) reproduced every cell in 42 diagnostic, 189 operating and 99 paired rows at 25, 50 and 100 m as applicable. These include token and match counts, wrong accepts, severe errors, prior rescues and losses, final error quantiles, coverage, precision and paired bounds. A1 in 06 raised wrong accepts from 122 to 236 while reducing accepted errors over 500 m from 26 to seven. Its 100 m precision was 84.84%. The extra [quarantine calculation](operating.md#what-changed-after-quarantine) removed 223 A1 wrong accepts. P0 defined the quarantine after the original policy results were known, so the failed risk criterion remains in force.
- Both cohorts reproduced the same five winning single sizes. Three regions tie at S1.33. Ranking by rung gives a two-sided permutation probability of 12/120, while converting the widths to metres breaks the ties and gives 2/120. These comparisons leave height confounded with geography and camera. The historical 294-pixel control also reduces possible tokens from 1,024 to 441.

## Decision checks and a numerical detail

I rebuilt the track blocks and inverted the [sign tests](../../scripts/p2/review/intervals.py) by sorting subset means. For each flip, the two subsets are the blocks whose signs changed and those whose signs stayed fixed. A two-sided test below the observed estimate counts a flip when either weighted subset mean falls at or below the proposed value. The upper endpoint uses the reverse inequality. This yielded the historical limits to within 0.000000002 in fractions of attempts.

[Amendment A02](../crop_policy_v1/PROTOCOL.md) gives a NumPy call with no integer type. The [historical implementation](../../experiments/crop_policy_v1/analysis/signflip.py) specifies `int8`. The same seed produces different simulated sign patterns. I checked both with 200,000 draws and seed 20261119. Limits below are percentage points. Historical decisions use the original implementation.

| Test | Historical limits | Default integer limits | Interpretation |
|---|---:|---:|---|
| H1, 06 A1 minus A0 correct accepts, 96% | +19.69 to +45.51 | +19.68 to +45.53 | Positive difference |
| H2, 06 increase in wrong accepts, 98% upper | +8.39 | +8.37 | Both exceed +1 |
| H3, 06 S1.33 minus S2 correct accepts, 96% | +18.90 to +44.90 | +18.90 to +44.95 | Outside the sequence after H2 |
| H4, 11 and 04 A2 minus A1 correct accepts, 99% | +5.70 to +11.44 | +5.71 to +11.43 | Both regional differences positive |
| H5, 11 A2 minus A0 correct accepts, 99.5% lower | −1.27 | −1.27 | Both above −2 |

The 06 risk result also survived checks with 500 m blocks, 2 km blocks, 1 km grid cells and a 9,999-replicate percentile block bootstrap. The upper bounds were +7.32, +10.39, +11.25 and +8.34 points. No historical decision changed. Region 10 remained sparse. The historical ground-square sign check in 11 retained its direction. Additional square intervals requested after the point estimates remain descriptive. These intervals assume independent blocks and sign symmetry, and do not quantify uncertainty across new sites.

## A2 with terrain at each simulated prior

Section 3.3 of the [crop protocol](../crop_policy_v1/PROTOCOL.md) made this sensitivity conditional on verified terrain. [P0 restored the archived terrain inputs](../p0/diagnostics.md), enabling a retrospective calculation. I verified the five compressed grid digests, the historical frame table digest and bilinear samples for the five study regions and anchor 03. The negative estimate at 06_0096 reproduces as −2.35 m at file precision. This confirms the arithmetic only. The exposure association, attitude and vertical datum remain uncertain.

I used recorded photo height minus SRTM elevation at each prior centre, with the frozen 03 anchor and nominal geometric-mean map spacing. I selected the closest lower bank member on the log scale, clamped the top choice to the last pair and used A0 when raw height differed by more than 50 m from the full regional median. The historical regional rule stayed fixed for comparison. Terrain covered all 19,125 original and 18,324 retained attempts. Each arrow shows regional A2 followed by the per-attempt rule at 100 m. Rows for 04, 05, 10 and 11 are shared by both cohorts.

| Region | Attempts | Changed bank | Correct accepts | Wrong accepts | Final within 100 m |
|---|---:|---:|---:|---:|---:|
| 04 | 6,552 | 0 | 5,804 → 5,804 | 40 → 40 | 5,912 → 5,912 |
| 05 | 3,141 | 1,132 | 877 → 789 | 56 → 43 | 1,686 → 1,629 |
| 06 original | 3,006 | 122 | 1,321 → 1,320 | 236 → 239 | 1,868 → 1,868 |
| 06 quarantine | 2,205 | 71 | 1,320 → 1,320 | 13 → 13 | 1,602 → 1,602 |
| 10 | 1,206 | 0 | 53 → 53 | 4 → 4 | 460 → 460 |
| 11 | 5,220 | 5 | 4,641 → 4,641 | 77 → 77 | 4,721 → 4,721 |

**The protocol's expectation of invariant rounding in 06 failed.** Changes occurred on 11, 23 and 88 attempts at radii of 100, 300 and 1,000 m. In 11 the upper clamp applied on 1,175 attempts. In 05 the rule yielded 13 fewer wrong accepts and 57 fewer final positions within 100 m. These results depend on the simulated priors and the original full-flight summaries. They have no role in the historical decisions.

The [complete table](prior_height.csv) includes all three tolerances, chosen banks, severe errors, rescues and losses. An [independent integration test](../../tests/test_p2_height.py) rebuilt all 18 rows using separate interpolation and bank-selection code.

## Reproduction

Run from the project root with the original Chinese data, pilot files, archived crop runs, P0 ledger and P0 terrain files. The checks below read the saved outputs. To regenerate just the conditional sensitivity, append `--write` to the prior-height command.

```sh
shasum -a 256 -c reports/p2/operating_inputs.sha256
.venv/bin/python -B -m scripts.p2.review.check_operating
.venv/bin/python -B -m scripts.p2.review.prior_height
.venv/bin/python -B -m unittest discover -s tests -p 'test_p2_height.py' -v
```
