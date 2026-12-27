# Independent review of local labels and terrain

**Items 11–13 pass the retrospective calculation checks.** The evidence supports a diagnostic on the Chinese benchmark. Recorded dates do not establish when real labels would arrive. The geographic screen cannot certify actual UAV footprints. I would omit any operational recommendation or claim of transfer to new terrain.

I compared the [P2 plan](local_plan.md) and [replay](local.md) with the [original protocol](../recal_v1/PROTOCOL.md), [P0 timing rules](../p0/chronology.md) and [P1 development procedure](../p1/dev_models.md). The [review script](../../scripts/p2/review/check_terrain.py) imports no study code. It uses the Chinese manifests, historical records, quarantined outcomes, and saved probabilities. No image matcher, source learner or calibration pipeline was rerun for this review. No reserved data were opened.

## Historical checks

- Rebuilding the 40% per-region pools, six-frame gaps and original within-region buffers recovered the archived roles. All 112 group scores at positive budgets agreed with the saved primary curves. The replay retained all 53 failed fits. The shrunk local frequency explained 94.7481% of the source-to-intercept Brier reduction at 20 frames.
- Reconstructing the 200 draws per group from their specified seeds found 1,389 of 3,203 evaluation photos earlier than a label in every draw. A 300 m cross-region check flagged 22 G6 photos and 94 draws.
- I regenerated the map grids from raster metadata and checked window counts for 59,796 attempts by exhaustive distance comparison, including the nearest tile when a window was empty. Counting which draws touched each tile reproduced 4,581,988 exact matches and 4,937,483 positive-area intersections in 5,765,400 dependent pairs. Shared imagery alone does not show that evaluation labels entered training.

## Recorded-clock checks

- Excluding 07 leaves 6,744 photos. The 92 disputed photos in 06 include three of the 100 pilot photos. Quarantine leaves 6,652 for the source roster. Omitting the remaining 97 pilots from target roles leaves 6,555. The check uses the original dates and positions throughout.
- I reconstructed flight boundaries and earlier-source eligibility before filtering. The first 50 eligible captures, six-frame gap, 60 s delay, one-second forecast lead and pooled WGS84 distances reproduced both sets of roles and the longer-delay counts. Later flights contribute 2,545 photos from G1, G2 and G6. Continuation includes those photos among 5,897.
- Direct rectangle comparisons reproduced every [prefix count](terrain_replay.csv) and all 8,442 mode-specific terrain assignments. Of the later-flight photos, 2,340 passed the wider screen and 205 had possible overlap, all in G6. No later-flight photo shared a tile key, yet 155 had geographic tile intersections. The screen describes potential reuse across the complete support pool.
- The check recovered the paired support choices and their weights across all 1,920 intercept updates. The maximum absolute derivative of the penalized loss at the 1,901 successful solutions was 1.68 × 10⁻⁷ or less. All 19 failures reverted to their source forecast, including eight in the 384 main fits. One observation per photo remains simulated.
- Using Brent's method on the saved support logits and selected outcomes, I independently solved the 24 later-flight intercepts for 20 single observations. Every decision at 0.5 agreed. The largest absolute group Brier difference was 4.99 × 10⁻⁹. The saved forecasts reproduced the 2,736 group rows and all 648 macro rows, including fallback, wrong accepts, rescues, spoiled priors and fixed-budget rank stability.

The result is sensitive to source chronology. With 20 single observations the texture and geometry Brier scores were 0.25429 and 0.30223 using P1 sources. With earlier sources they were 0.32406 and 0.30534. Both texture estimates exceed the fixed 0.5 forecast's score of 0.25000. Only three previously examined groups contribute. Neither the dates nor the scored references have independent physical validation.

## Reproduction

Use the private Chinese inputs and the saved development outputs described in [local.md](local.md#reproduction). The review needs the source probabilities for the 50 support photos per group. The [support export](../../scripts/p2/local_support.py) checks the regenerated zero-label evaluation forecasts against the saved arrays. If the export is missing, prepare it with `.venv/bin/python -B -m scripts.p2.local_support` before running the following read-only check from the project root.

```sh
.venv/bin/python -B -m scripts.p2.review.check_terrain
```

File hashes and numerical comparisons check consistency with this local execution. They cannot establish prospective custody, clock accuracy or surveyed position accuracy.
