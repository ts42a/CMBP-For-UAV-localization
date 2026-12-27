# P0 independent map registration

## Design recorded before comparing the imagery

The development archive alone is in scope. Compare its georeferenced maps against Copernicus Sentinel-2 Collection 1 Level-2A red reflectance (10 m grid) from 2024. No UAV images, poses, frame labels, localization estimates, original study outputs or holdout files enter the check. This tests the map georeferencing as one component of position uncertainty. The 100 m benchmark radius motivates a screen for large translations. The cutoffs below are diagnostic choices without a calibrated false-positive or coverage guarantee.

1. Use the embedded WGS84 pixel-area georeference. Check the corner CSV separately wherever an edge differs by over 1 m. Tile 09 has four contiguous TIFFs and conflicting CSV bounds. Exclude 07 for insufficient north–south extent. Evaluate the remaining ten maps. For each map rank the 50 lowest cloud-cover STAC candidates by the sum of reported cloud, shadow and snow percentages, requiring the footprint to cover the map plus 0.8 km on all sides. Choose the first and the highest-ranked other-platform scene at least 45 days apart if available. Otherwise use another date with that separation. For 06 also take the best available third scene at least 45 days from each of the first two. Select before comparing pixels.
2. In Sentinel's WGS84 UTM grid, centre 12 disjoint square windows in equal map cells (four along the longer axis, three along the shorter). Use odd sides up to 550 m, at most 85% of the smaller cell dimension. Compare signed red-band detail after subtracting a 50 m Gaussian background. Search integer shifts up to ±600 m in both axes with zero-mean normalized cross-correlation and the Sentinel scene mask. A candidate requires at least 90% usable pixels. Count an interior peak of at least 0.30 if it exceeds every competitor 60 m or more away by at least 0.08. Repeat with the local map windows rotated 180° as a negative control.
3. Summarize a date if at least six windows pass in at least three map quadrants and at least 75% of passing windows are within 30 m of their componentwise median. Require at least two such dates and all qualifying medians within 30 m of each other. Flag a gross displacement if all such median lengths reach 100 m, and report small observed offsets if all are at most 50 m. Otherwise report unresolved. Treat coherent negative-control runs as a warning, retain all failures, inspect the full spread and do not apply any corrections.
4. Verify the estimator with known synthetic translations, missing data, periodic texture and synthetic georeferencing. No source is survey control. Shared map and Sentinel biases, local deformations and errors outside the search are not identifiable.

## What the independent reference shows

**Map 06 is consistent with the Sentinel grid at the sampled locations.** All three date medians were zero on the 10 m grid. Of 36 window comparisons, 32 passed the rules, all within 10 m and distributed across all four quadrants on each date. All 12 locations passed on at least one date. Median correlations among passing windows were 0.697, 0.652 and 0.633 in date order. None of the 36 rotated controls passed. This weighs against a uniform map error of 100 m as an explanation for a discrepancy on 06. The check cannot establish absolute accuracy for a UAV, a frame centre or any individual feature.

As a **post hoc sensitivity check**, shifting the Sentinel reference origin by +120 m east and −80 m north, leaving pixel values unchanged, produced exactly that median vector on all three dates (11, 10 and 11 passing windows). This checks that the search could detect a gross translation in the real scene. This perturbation did not enter the decision.

### Other development maps

Each entry in a cell corresponds to one 2024 acquisition in selection order. A, B and C denote Sentinel-2 platforms. Each date has 12 attempted windows. Medians are signed **east, north** displacements in metres from the stated map position to the Sentinel peak. The maximum is the largest passing window displacement across dates. Unqualified dates remain visible.

| Map | Platform and month-day | Passing windows | Quadrants | Median vectors (m) | Maximum (m) | Evidence |
|---|---|---|---|---|---:|---|
| 01 | A 03-29 / B 11-29 | 6 / 7 | 3 / 3 | (0, 10) / (0, −10) | 22.4 | Small |
| 02 | B 11-06 / A 01-06 | 5 / 3 | 4 / 2 | (0, 0) / (0, −10) | 10 | Unresolved |
| 03 | A 02-12 / C 11-28 | 8 / 8 | 4 / 4 | (0, 0) / (0, 0) | 250.6 | Small median, one outlier |
| 04 | A 02-12 / C 11-28 | 8 / 8 | 3 / 3 | (0, 0) / (0, 0) | 0 | Small |
| 05 | B 02-18 / A 11-16 | 11 / 12 | 4 / 4 | (0, 0) / (0, −10) | 10 | Small |
| 06 | A 02-17 / B 04-12 / A 12-30 | 11 / 10 / 11 | 4 / 4 / 4 | (0, 0) on each | 10 | Small |
| 07 | — | — | — | — | — | About five 10 m rows, excluded |
| 08 | A 01-13 / C 12-08 | 8 / 7 | 2 / 2 | (0, 0) / (0, 0) | 111.8 | Unresolved |
| 09 TIFF | A 01-13 / C 12-08 | 8 / 8 | 3 / 3 | (0, 0) / (0, 0) | 10 | Small |
| 09 CSV | A 01-13 / C 12-08 | 8 / 8 | 3 / 3 | (−5, 20) / (−5, 20) | 44.7 | Larger, spatially varying offsets |
| 10 | A 10-08 / B 11-22 | 5 / 2 | 4 / 1 | (0, 0) / (0, −10) | 10 | Unresolved |
| 11 | A 08-07 / B 05-21 | 11 / 10 | 4 / 4 | (0, 0) / (0, 0) | 10 | Small |

Across the ten evaluated GeoTIFF maps, 167 of 252 windows passed. Three rotated windows passed individually and no rotated date qualified. The two shifts exceeding 100 m, on 03 and 08, both had a zero-grid shift at the corresponding location on the other date. Their peak correlations were 0.306 and 0.315. Treat them as unresolved individual correspondences. Map 08 lacked quadrant coverage, while 02 and 10 failed the window count. Small offsets on passing windows alone do not resolve those maps.

**Map 09 requires an explicit coordinate convention.** The CSV and mosaic corner positions differ by 25.8–60.8 m. Assigning the entire mosaic the CSV extent produced larger displacements in seven of the same eight passing cells and a tie in the eighth on each date. Median displacement length was 25.3 m with the CSV versus 0 m with embedded georeferencing on both dates. Both meet the coarse ≤50 m median rule. The sampled comparisons favour the embedded mosaic geometry over stretching it to the CSV bounds. The −5 m component is the midpoint of two grid values. No label or map was changed.

## Uncertainty and sources

[Sentinel-2 Cloud-Optimized GeoTIFFs](https://registry.opendata.aws/sentinel-2-l2a-cogs/) was accessed through Element 84 Earth Search on 2026-12-20. **Contains modified Copernicus Sentinel data 2024.** The [European Commission notice](https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice) permits use and adaptation subject to its conditions. The original [UAV-VisLoc dataset](https://github.com/IntelliSensing/UAV-VisLoc) and supplied satellite maps remain subject to their own rights, as described in [the repository data statement](../../DATA_STATEMENT.md). No UAV-VisLoc pixels or files were sent. Requests used regional 0.1° search cells and byte ranges of public assets.

The reference comes from a separate sensor programme with its own [orthorectification and global reference imagery](https://sentiwiki.copernicus.eu/web/s2-processing). The upstream sources of every development basemap tile are unverified. Shared errors remain possible. The [2024 Sentinel-2 performance report, §5.1.1.7](https://sentiwiki.copernicus.eu/__attachments/1673423/OMPC.CS.APR.005%20-%20S2%20MSI%20Annual%20Performance%20Report%202024%20-%201.1.pdf?inst-v=48f4e5b4-21dc-4a3c-b262-15dde094f6bd) reports mean CE95 of 6.32 m for refined Level-1C S2A and 12.9 m and 16.14 m for unrefined S2A and S2B. Those figures describe other validation sites. Refinement status and absolute errors for these individual Level-2A chips were not established. The S2C observations are early acquisitions after the [November 2024 calibration](https://sentiwiki.copernicus.eu/__attachments/1673423/OMPC.CS.DQR.001.02-2025%20-%20MSI%20L1C%20DQR%20March%202025%20-%20109.0.pdf?inst-v=da1cad73-61c5-4167-a9e1-b198d8216977).

The 10 m sampling grid limits precision. Geometry, relief, shadows, cloud-mask errors, spectral response, land-cover changes, mosaicking and repeated features can affect the peaks. Dates can share Sentinel reference errors. The 21 map-date comparisons use 17 distinct scenes because 03 and 04 share scenes, as do 08 and 09. Reusing locations across dates further limits independence. These descriptive samples do not provide a per-map confidence bound, a per-frame error distribution or evidence about the holdout.

## Implementation and local replay

The code averages 8 × 8 native red pixels, smooths at approximately 6 m Gaussian sigma, then bilinearly samples the map at Sentinel pixel centres. It reads the physical TIFF blocks in logical order. Some files interleave blocks. Map windows measure 550 m per side except 05 (510 m) and 10 (310 m). Windows centred on an axis count toward support and do not establish a quadrant. Sentinel detail uses a mask-normalized Gaussian mean. The [scene classification mask, table 3](https://sentiwiki.copernicus.eu/web/s2-processing) retains classes 4, 5 and 6 with nonzero red digital numbers. The search recalculates the valid overlap and means separately for every displacement.

From the repository root, run the following in the project environment. The first command makes anonymous public requests only on a cache miss. Drop `--fetch` for strictly offline replay from the existing cache.

```sh
.venv/bin/python -m scripts.p0.registration_fetch --fetch
.venv/bin/python -m scripts.p0.registration
.venv/bin/python -m unittest discover -s tests -p test_p0_registration.py -v
```

The download script cached 102,472,257 bytes of catalog responses, headers and image ranges. It validates the embedded grid against the STAC asset. The local cache under `build/p0/registration/` is ignored. Each `NN_items.json` records the selected STAC items, and each `NN_results.json` records every peak, control, date decision and input digest. Live catalog rankings may change. Offline rebuilding from the cached responses reproduced the primary measurements exactly. SHA-256 of the ten concatenated `NN_results.json` files in lexical order, including the secondary injection, was `e3ffa7fcbd01abfbb5bb5d5b3fe17e5523c2a6ba9c1a85cff5337f4fceca1a01`. All seven synthetic tests passed.

### Independent 06 reference chips

The ignored directory contains the three original Sentinel cutouts below. These include the geographic margin and retain their original Sentinel grid, with no fitted translation. A separate check can read the NPZ files alone without using the development map, localizer estimates or any measured offsets.

- `06_S2A_T49SCR_20240217T033854_L2A.npz`
- `06_S2B_T49SCR_20240412T033328_L2A.npz`
- `06_S2A_T49SCR_20241230T032135_L2A.npz`

Each file has `red` (454 × 370 uint16, 10 m), `scl` (227 × 185 uint8, 20 m) and `origin` (the two outer-edge coordinates west and north in WGS84 / UTM zone 49N, EPSG 32649). Zero-based red pixel centres are `E = west + 10 * (column + 0.5)` and `N = north - 10 * (row + 0.5)`. Use the chip origin in the NPZ. The STAC transform describes the full parent tile. The per-chip mask and reflectance can be constructed locally.

```python
import numpy as np

with np.load(chip_path, allow_pickle=False) as chip:
    red, scl = chip["red"], chip["scl"]
    west, north = chip["origin"]
    valid = np.isin(scl, [4, 5, 6]).repeat(2, 0).repeat(2, 1) & (red > 0)
    reflectance = np.where(valid, red.astype(np.float32) * 0.0001 - 0.1, np.nan)
```

No direct UAV-to-Sentinel validation was performed in this map check. Small footprints may contain too few independent 10 m pixels for reliable direct correspondence.
