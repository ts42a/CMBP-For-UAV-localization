# Do early labels help on a later flight?

**Keep this as a retrospective diagnostic.** With one simulated observation from each of 20 early photos, the texture forecast scored 0.25429 Brier on three later flights. Geometry scored 0.30223. Restricting source training to groups recorded earlier reversed the comparison to 0.32406 versus 0.30534. A fixed probability of 0.5 scored 0.25000. These results give no reliable basis for adopting local updates.

The [plan](local_plan.md) concerns already examined Chinese development groups only. The event is a frozen DINOv2 acceptance within 100 m of the recorded centre. Rejections and empty windows score zero. Each photo has nine simulated priors. We average losses first within photo, then within group, then equally across contributing groups. Lower Brier is better. The clocks, positions and delivery times have no independent verification. No observed update or prospective test was possible.

## What the historical result measured

The [v1 primary replay](local_archive.json) verified the saved R1 gate and split, reproduced the historical decision code G1 and matched the [group Brier scores](local_v1.csv) within 6 × 10⁻¹⁶. All [53 failed fits](local_v1_failures.csv) out of 11,200 reverted to source probabilities, including 34 intercept and 19 intercept-plus-slope fits.

At 20 frames, Brier was 0.25806 for source texture, 0.14422 for the shrunk target frequency and 0.13791 for updated texture. The frequency control accounted for **94.75%** of that reduction. The updated-minus-frequency contrast was −0.00631 with conditional 95% block interval [−0.00879, −0.00391]. This used the original unequal priors, 200 random draws and 2,000 block replicates. The interval conditions on the groups and support pool.

That decision cannot support early-label claims. In every historical 20-photo draw, 1,389 of 3,203 evaluation photos preceded a sampled label. Another region's pool came within 300 m of 22 photos. The [terrain audit](terrain.md) found identical texture tiles in 79.47% of repeated attempt–draw pairs. The [reviewer's comparison](local_reviewer.csv) also reproduced. Filtering the original pool by capture dates before the earliest evaluation, then drawing 20 random photos 200 times with a common Gaussian prior and Brent solver, gave 0.151839 geometry and 0.144256 texture on 28,827 attempts. It retained the original reference associations, same-flight examples and no delivery delay.

## Which labels could have been available?

A plausible future source would be a completed surveyed flight. For each attempt, compare an accepted fix against a timestamped independent projected centre, establish the reference uncertainty and record when the label reaches the forecaster. Until labels arrive, use the original forecast. The simulation uses the [P0 clock rule](../p0/chronology.md) with one shared local clock, a 60 s delivery delay and forecasts 1 s before capture. The source of labels here is the recorded development outcomes.

Exclude 07, the disputed photos 93–184 of 06 and pilot photos from local support and evaluation. Order by recorded time across each group. Reserve the earliest 50 photos, leave a six-photo gap and require every pool label strictly before every retained forecast. Exclude centres within 300 m of any pool centre across regions. Keep this population at all budgets, including zero. Later flights must start after the first flight ends, including its omitted terminal pilots.

| Group | Flights | Later photos | Same-flight photos | Minimum later delivery margin, s |
|---|---|---:|---:|---:|
| G1 | 01 → 02 | 1,061 | 684 | 81,679 |
| G2 | 03 → 04 | 728 | 650 | 100,082 |
| G3 | 05 | unavailable | 357 | — |
| G4 | 06 | unavailable | 152 | — |
| G5 | 10 | unavailable | 62 | — |
| G6 | 08 → 09 | 756 | 928 | 77,949 |
| G7 | 11 | unavailable | 519 | — |

Only three groups support the later-flight comparison at any budget. All 2,545 later photos still qualify at an hour of delay, only 777 at 24 hours. G2 includes localizer development flight 03. [Coverage and exclusions](local_coverage.csv) and [availability by area and source](local_availability.csv) include the unavailable cases.

In the three groups with a later flight, the first 20 labels would arrive within 97–197 s of the first eligible capture. The [recorded matching cost](local_cost.csv) was 27.4–37.0 s per group for 20 single attempts or 153.5–213.3 s for 180 simulations, summing recorded runtimes and one setup per photo. This excludes survey, annotation, transfer and forecast costs. The delay is hypothetical and assumes enough processing capacity. No measured delivery or monetary cost is available.

## Matched updates

The [P1 source models](../p1/dev_models.md) withheld each target group. They include other groups dated later than every target with a second flight. The [earlier-source check](local_sources.csv) refits the same logistic and fixed-effects calibration procedures using only complete groups whose last capture plus 60 s precedes the first target forecast. It uses two, three and four training groups for G1, G2 and G6. G3 and G5 lack two earlier groups for internal calibration. Changing training population and size also affects performance. Neither check establishes map or model availability at capture time.

Use nested chronological prefixes. One attempt per support photo is fixed by a hash of the frame key, independently of the outcome. The nine-attempt comparison uses 1/9 weight per observation. Every arm gets the same paired labels and [v1 intercept fit](../../experiments/recal_v1/methods.py), with a zero-centred normal prior of 1.5 logits, probabilities clipped to [10⁻⁶, 1−10⁻⁶], L-BFGS-B from zero and bounds [−20, 20]. Single-class supports stay in. Failed fits revert to source. At zero, forecasts are unchanged.

| Frames | Labels per photo | P1 prevalence | P1 geometry | P1 texture | Earlier prevalence | Earlier geometry | Earlier texture |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 0.31600 | 0.31604 | 0.29511 | 0.32989 | 0.35449 | 0.35675 |
| 5 | 1 | 0.27303 | 0.20497 | 0.23236 | 0.26356 | 0.28480 | 0.30680 |
| 10 | 1 | 0.29249 | 0.29241 | 0.24591 | 0.27848 | 0.29487 | 0.31728 |
| 20 | 1 | 0.30231 | 0.30223 | 0.25429 | 0.29338 | 0.30534 | 0.32406 |
| 50 | 1 | 0.27450 | 0.27451 | 0.25970 | 0.43663 | 0.27569 | 0.29749 |
| 5 | 9 | 0.25636 | 0.34240 | 0.22322 | 0.24541 | 0.26056 | 0.28570 |
| 10 | 9 | 0.27996 | 0.28005 | 0.24185 | 0.42895 | 0.28268 | 0.30734 |
| 20 | 9 | 0.31427 | 0.31435 | 0.26149 | 0.30447 | 0.31612 | 0.33845 |
| 50 | 9 | 0.33693 | 0.27630 | 0.25869 | 0.27537 | 0.29703 | 0.30482 |

Prevalence starts at the source frequency. The [macro table](local_macro.csv) also shows the same update starting at 0.5 under `half`. With 20 single observations that arm scores 0.30012. The [fit ledger](local_fits.csv) records every shift and fallback. Eight of 384 main fits failed across all eligible groups, including P1 geometry at five single labels in G6 and earlier prevalence at 50 in G2. Across all nine single-attempt rotations and the nine-attempt fits there were 19 failures in 1,920 fits. The same fit serves all applicable areas and flight subsets.

## Why the average is fragile

| Group | Single positives / 20 | P1 texture before | P1 texture after | P1 geometry after | Earlier texture after | Earlier geometry after |
|---|---:|---:|---:|---:|---:|---:|
| G1 | 10 | 0.28983 | 0.14340 | 0.25528 | 0.22583 | 0.26172 |
| G2 | 19 | 0.34710 | 0.10339 | 0.10116 | 0.21202 | 0.10127 |
| G6 | 0 | 0.24842 | 0.51607 | 0.55025 | 0.53433 | 0.55304 |

G6 had zero successes in all 180 early trials and 4,224 in 6,804 later trials. The P1 texture update reduced its matcher calls from 2,359 to seven. Removing G2 reverses the earlier-source texture-minus-geometry difference from +0.01872 to −0.02730. Across [nine rotations](local_rotation.csv) of the one-label assignment, this contrast spans −0.06525 to −0.03606 for P1 and +0.00750 to +0.02911 with earlier sources. These dependent rotations assess label choice. [Group influence](local_influence.csv) omits a score at a time without refitting. Three exposed flight pairs cannot establish new-site precision.

The [wider terrain screen](terrain.md) keeps 2,340 later photos. At 20 single labels P1 texture and geometry score 0.27923 and 0.33061 there. Earlier sources give 0.35082 and 0.33388. The 205 photos with possible overlap are all G6, where P1 scores are 0.31494 and 0.32144. True UAV footprints remain unavailable. P1 same-flight texture scores 0.16776 over 3,352 photos, versus 0.16838 on pooled continuation including later flights. These overlapping analyses share outcomes.

## Did a prediction change a decision?

Run the matcher at probability ≥0.5. On a skip or rejection retain the simulated prior. The table sums counts over 22,905 later opportunities and gives each group equal weight for the two rates. The threshold is illustrative. Attempt budgets differ.

| Policy | Attempts | Rescues | Spoiled priors | Wrong accepts | Wrong per opportunity | Final within 100 m |
|---|---:|---:|---:|---:|---:|---:|
| Never | 0 | 0 | 0 | 0 | 0 | 36.06% |
| Always | 22,905 | 6,947 | 29 | 223 | 0.947% | 69.38% |
| P1 texture, zero labels | 9,898 | 2,195 | 8 | 50 | 0.185% | 45.66% |
| P1 texture, 20 singles | 7,394 | 3,658 | 8 | 42 | 0.210% | 54.45% |
| P1 geometry, 20 singles | 16,099 | 4,439 | 21 | 149 | 0.584% | 57.13% |
| Earlier texture, 20 singles | 5,422 | 2,845 | 7 | 31 | 0.158% | 50.50% |

P1 texture changed 14,112 decisions. Despite fewer wrong accepts in total, equal-group risk increased. Only G2 improved final success, from 42.49% to 90.23%. Intercept shifts changed **zero** selections when ranking a fixed half-budget within each group with stable ties. [Every group and subset](local_groups.csv) includes error summaries, log loss, calibration error and ranking, blank if undefined.

## Reproduction

From the project root with the local Chinese inputs and [P1 development outputs](../p1/dev_models.md#reproduction), run

```sh
.venv/bin/python -B -m scripts.p2.local_archive --historical-v1
.venv/bin/python -B -m scripts.p2.local_plan
.venv/bin/python -B -m scripts.p2.terrain
.venv/bin/python -B -m scripts.p2.local_forecast
.venv/bin/python -B -m scripts.p2.local_score
.venv/bin/python -B -m scripts.p2.local_support
.venv/bin/python -B -m unittest discover -s tests -p 'test_p2_local*.py' -v
.venv/bin/python -B -m unittest discover -s tests -p 'test_p2_terrain*.py' -v
```

The [forecast pass](../../scripts/p2/local_forecast.py) reads labels for each allowed source subset and support pool, then selects only the requested attempts per fit. The [scorer](../../scripts/p2/local_score.py) checks the private forecast digests before joining target outcomes. Data reuse across folds precludes blind custody. An [independent reconstruction](verification_terrain.md) of the 24 main later-flight single-label fits at 20 frames, using Brent root solving, matched all checked decisions and Brier scores within 5 × 10⁻⁹. All 648 macro rows agreed with group aggregation.
