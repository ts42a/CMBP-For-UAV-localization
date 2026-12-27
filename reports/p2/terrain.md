# Which areas did the support and evaluation images share?

**Different maps can cover the same ground.** In the Chinese later-flight replay, no evaluation used the same texture tile as the first 50 support photos. Yet 155 of 756 G6 evaluation photos used a tile whose geographic footprint intersected a support tile. All other groups with a later flight had zero such intersections. A wider geographic screen retained 2,340 of 2,545 later-flight photos across three groups.

**Actual UAV ground footprints remain unavailable.** The [height audit](../agl_height_audit.md) documents missing camera calibration and an uncertain height datum. The [registration audit](../p0/registration.md) also leaves map 08 unresolved and favours the embedded geometry over conflicting corner coordinates for 09. We can measure texture coverage on those grids. We cannot establish the ground visible in each query, common valid content across distinct rasters, or transfer to unseen terrain.

## Archived split

Of 3,203 evaluation photos, 22 in G6 were within 300 m of a support-pool centre in the other region. A drawn support set contained such a pair in 94 of the 200 original 20-photo draws. These WGS84 checks reproduce the buffer failure in the [historical chronology audit](../p0/chronology.md).

The [group counts](terrain_historical.csv) compare each of 28,827 evaluation attempts with the union of all nine attempts of each sampled support photo. The denominator is 5,765,400 dependent attempt–draw pairs. Each pair counts once if any support tile meets the condition.

| Condition | Pairs | Pooled proportion | Equal-group mean |
|---|---:|---:|---:|
| Identical raster and tile | 4,581,988 | 79.47% | 84.96% |
| Positive-area geographic intersection, including identical tiles | 4,937,483 | 85.64% | 88.97% |

Across the entire eligible pool, 28,419 of 28,827 evaluation attempts had a possible identical match. This establishes reuse of map inputs. It supplies no evidence that evaluation labels entered training. The [original split](../recal_v1/PROTOCOL.md) is reproduced here only to measure exposure.

## Recorded-clock replay

The [replay plan](local_plan.md) excludes pilots, region 07 and disputed photos 93–184 in 06. Every evaluation centre cleared the 300 m WGS84 buffer against the full first 50 photos across its group. The minimum distances were 1,715.06 m for later flights and 300.19 m for pooled continuation. The modes share photos and must be read separately.

The table counts evaluation photos against the full 50-photo pool. Any of the nine simulated attempts can trigger a match. The geographic count includes identical matches. The two rightmost columns partition each row using the wider screen below.

| Mode | Group | Evaluated | Identical tile | Intersecting tiles | Screened apart | Possible overlap |
|---|---|---:|---:|---:|---:|---:|
| Later flight | G1 | 1,061 | 0 | 0 | 1,061 | 0 |
| Later flight | G2 | 728 | 0 | 0 | 728 | 0 |
| Later flight | G6 | 756 | 0 | 155 | 551 | 205 |
| **Later flight** | **All eligible** | **2,545** | **0** | **155** | **2,340** | **205** |
| Continuation | G1 | 1,745 | 683 | 684 | 1,061 | 684 |
| Continuation | G2 | 1,378 | 536 | 555 | 753 | 625 |
| Continuation | G3 | 357 | 357 | 357 | 0 | 357 |
| Continuation | G4 | 152 | 152 | 152 | 0 | 152 |
| Continuation | G5 | 62 | 62 | 62 | 0 | 62 |
| Continuation | G6 | 1,684 | 450 | 628 | 916 | 768 |
| Continuation | G7 | 519 | 469 | 477 | 12 | 507 |
| **Continuation** | **All eligible** | **5,897** | **2,709** | **2,915** | **2,742** | **3,155** |

G3, G4, G5 and G7 lack later flights. A later-flight comparison between strata within the same group is possible only in G6. Continuation has no screened-apart cohort for G3–G5, and only 12 such photos in G7. Differences between pooled strata can reflect the groups that remain. Missing comparisons are unavailable.

The [prefix diagnostics](terrain_replay.csv) give the exact photo and attempt counts against 5, 10, 20 and 50 support photos. For example, at 50, geographic tile intersections affected 669 of 22,905 later-flight attempts and 22,316 of 53,073 continuation attempts. At zero labels there is no selected support exposure. For outcome comparisons the same full-pool strata apply at **every** budget, including zero, and to both support simulations. They describe potential exposure even when only one attempt supplied a label. They assess target support against evaluation, without certifying separation from the source models or earlier development.

## How the two checks work

1. **Texture windows.** Reconstruct each [feature window](../../scripts/predictor/map_features.py) from the prior centre and the authenticated tile grid. Check membership counts against all 59,796 original headline attempts. Include the nearest tile even when the retrieval window is empty. A tile key is specific to the region and raster. Compare pixel-area edges of the 1,024-pixel tiles geographically across all rasters in the group. A shared edge alone does not count. Both intersection spans must exceed 10⁻¹² degrees to avoid roundoff at a shared edge.
2. **Wider screen.** For each photo, take every tile from all nine windows and include the full unclipped 3,072-pixel square centred on it. This encloses both frozen [verification contexts](../../configs/matcher_stage4_frozen.yaml) for every candidate, even those never ranked in the top 20. Include the nearest fallback even for empty searches. Add a rectangle around the recorded centre extending ±1/110° latitude and ±1/81° longitude. It encloses a nominal 1 km disc over these latitudes. This deliberately broad stress test exceeds the largest approximate footprint width cited in the historical protocol. It has no measured coverage guarantee. Compare every combination of context and centre rectangles between the two sides. Even touching blocks separation. Set `disjoint=1` only when all checks clear the complete pool. No decision uses a label, localizer outcome or prediction.

## Reproduction

From the project root with the private Chinese inputs available, run

```sh
.venv/bin/python -B -m scripts.p2.local_plan
.venv/bin/python -B -m scripts.p2.terrain
.venv/bin/python -B -m unittest discover -s tests -p 'test_p2_terrain*.py' -v
```

The [audit](../../scripts/p2/terrain.py) checks the historical split, feature inputs, pose exclusions, roles and tile cache metadata. [Hashes](terrain_hashes.json) include the resulting private frame assignments at `build/p2/terrain/strata.csv`. Rebuilding reproduced both CSV summaries, the assignments and the hash record byte for byte. All five [tests](../../tests/test_p2_terrain.py) passed. A separate calculation rebuilt grids from the raster manifest, exhaustively searched for tile membership and checked rectangles directly. It agreed on all 8,442 assignments across the two modes. That test skips when the private inputs are missing.
