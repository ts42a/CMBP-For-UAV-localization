# P0 external site reservation

**Two new real-flight geographies are reserved for this project. Both primary archives are complete. Neither site is cleared for evaluation.** This is an acquisition and metadata audit dated 20 December 2026. No held-out image was displayed or passed through a predictor or matcher. No localization success, ranking or error was computed. The metadata checks used hashes, file and image headers, flight records, route envelopes, reference chip indexes and published map bounds. No per-frame values are included here.

## What counts as one site

The [development handoff](../PAPER_HANDOFF.md) records previous exposure to all seven original groups. Include flight 07 in the exclusion area. The [older source inventory](../release_provenance.md) mentions a larger Zenodo release by title and records that it was separate. The audit found no prior use of these new flights in the local study inputs, reports or Git history at `6defe7d`. This project-specific check cannot certify other researchers’ or pretrained models’ exposure.

The source is Xu et al., [A sequential UAV image dataset paired with georeferenced satellite tiles for visual geo-localization, v1.1](https://zenodo.org/records/24082148), 9 November 2026. Keep this release separate from the original GitHub data. Flights 01–11 are ineligible by prior exposure. Flights 22–30 are orthoimage-derived, so the real-flight reservation excludes them.

Apply the project’s [5 km grouping distance](../independent_region_groups.csv) to entire map rectangles. Merge transitively when the separation cannot be established above 5 km. Compare each group against all 14 development GeoTIFFs and the bounding boxes of all 11 routes using the 6,774 original records, including any out-of-bounds points. Verify that each acquired query is inside its source map. Bounds use the publisher’s georeferencing parameters. Distances are rounded down from conservative WGS84 lower bounds, taking the larger of the latitude gap and the great-circle longitude component at the more northerly edge.

| Real flights in the group | Minimum proven gap from development | Decision |
|---|---:|---|
| 12–15 | 71,310 m | Reserve the geography. Acquire 14, the smallest archive of the four. Keep 12, 13 and 15 out of development. |
| 16–17 | 0 m | Exclude both. Their maps overlap original terrain in 08/09. |
| 18–21 | 28,225 m | Reserve as one geography. Acquire all four, counting 18–20 only as auxiliary data. |

The two reserved groups are at least 309,871 m apart. Repeated routes or multiple crops do not add sites. These bounds screen spatial proximity under the supplied coordinates. They cannot independently validate georeferencing or statistical independence.

## Complete archives and native map limits

The five complete flight ZIPs total 19,359,165,079 bytes. Each matches its publisher’s size and MD5. The [manifest](../../configs/p0_holdout.json) also pins the local SHA-256 of every complete file. The v1.1 overlay supplies updated metadata and one additional border chip in each of flights 18 and 21. Keep the archives unchanged and apply the overlay when reading. Only flights 14 and 21 have timed records with attitude, accounting for 814 queries in the [two-site protocol](transfer.md). The other 1,007 are auxiliary.


The v1.1 chip indexes list 24,088 reference images across the five reserved flights. A full set of chips still leaves uncovered pixels along the eastern and southern borders of the native rasters. The original large GeoTIFFs are absent. The [publisher’s README](https://zenodo.org/records/24082148/files/README.md) describes the query preprocessing and chip release.

| Flight | Right / bottom gap in regular grid (px) | Native area uncovered after update | Centres dependent on extra edge chip | Centres still uncovered | 1,024 / 3,072 px squares affected |
|---|---:|---:|---:|---:|---:|
| 14 | 24 / 245 | 0.761% | 0 | 0 | 0 / 2 |
| 18 | 57 / 50 | 3.526% | 2 | 0 | 5 / 0 |
| 19 | 39 / 4 | 1.118% | 0 | 0 | 3 / 0 |
| 20 | 32 / 15 | 1.329% | 0 | 0 | 4 / 0 |
| 21 | 448 / 441 | 2.689% | 1 | 0 | 2 / 2 |

The check verifies every regular grid origin and measures the union of the chip footprints, including the two isolated v1.1 additions. Each percentage divides uncovered pixels by nominal native raster area. For the last column, centre a hypothetical square at each recorded point. Count only squares that would fit the nominal raster but extend beyond the chip union. These counts can overlap. They do not predict actual search windows, padding, valid fractions or classification errors. No query was dropped or scored.

All five flights have reference chips over their recorded centres. **Eligibility remains unresolved.** A full-region evaluation requires reconstruction on the native grid, verification of seams and registration, a frozen rule for uncovered pixels, and independent position checks under the [two-site protocol](transfer.md). Keep the score unavailable if complete comparison coverage cannot be established.

## Acquisition history

The first partial audit preceded the final transfer of the two large archives. The following snapshot records the initial selection and should not be used as the current inventory.

| Flight | UAV images | Reference chips staged / listed | Timed records with attitude | Archive |
|---|---:|---:|---:|---|
| 14 | 514 | 544 / 14,720 | 514 | Byte ranges |
| 18 | 305 | 1,977 / 1,977 | 0 | Complete |
| 19 | 352 | 1,140 / 1,140 | 0 | Complete |
| 20 | 350 | 2,442 / 2,442 | 0 | Complete |
| 21 | 300 | 172 / 3,809 | 300 | Byte ranges plus one update chip |

The fetch stages every UAV query, regardless of its recorded location. For the two largest files the map subset covers the central quarter of each source axis, expanded to whole chips. It uses alternate half-overlapping rows and all intersecting columns. Automatic checks of the map geometry and aggregate route extents informed the staging size. No model score, label-based ranking or per-frame exclusion entered the download. The aggregate coverage check uses a 700 m margin for inventory only.

| Flight | Gap-free central rectangle | Minimum dimensions | Recorded centres inside | At least 700 m inside |
|---|---|---|---:|---:|
| 14 | 10,500 × 9,600 px | 2,690 × 2,846 m | 128 | 47 |
| 21 | 10,200 × 9,180 px | 2,564 × 2,722 m | 82 | 23 |

The initial snapshot covers 6,275 chips. Never restrict evaluation to the records inside the initial central rectangles.

The [reservation manifest](../../configs/p0_holdout.json) records publisher MD5 values and local SHA-256 pins. Complete files must match the publisher’s size and checksum. Ranged files use pinned ZIP directory tails and a local SHA-256 over offsets, lengths and payload digests. ZIP CRCs check the staged members. Checking an archive against its published MD5 requires all of its bytes. Use the v1.1 metadata overlay and added reference chips without modifying the original archives. Query filenames join one-to-one after case folding. All 1,821 reserved query images have distinct SHA-256 values, with no exact match to any of the 6,774 development photos. The query headers describe 1,876 × 1,876 RGB images. Byte comparisons cannot detect differently processed copies, which is why the audit checks map separation independently.

## Boundaries on use

- Keep all images, file names, raw coordinates, per-frame annotations and identifiers in the ignored `datasets/raw/p0_holdout/` store. The audit outputs aggregate counts only. The original study readers point to a different data root. This is a workflow boundary, with no encryption or independent custodian.
- Preserve the entire two-site reservation. Neither geography may inform fitting, code tuning, pilot thresholds or model selection. The audit requires `approved_for_evaluation` to remain false. The [two-site protocol](transfer.md) requires a separately validated adapter and a blinded evaluator. Strip paths, image metadata and true coordinates before delivering allowed inputs to a model.
- Flights 18–20 supply calendar dates only and lack roll and pitch. Exclude them from time-aware or pose-sensitive comparisons. Flights 14 and 21 have distinct local capture times and recorded angles. The data do not establish synchronized clocks, measured label delays, camera calibration, validated nadir projection or surveyed position accuracy. No later-flight design has been validated here.
- Resolve those checks before evaluation. The [internal lock](../../configs/p0_transfer_lock.json) permits only a descriptive two-site design. A broader claim needs a predeclared effect size, a precision target and a separately powered sample of independent sites.
- Attribute Xu et al. and the WorldView-3 imagery provider DigitalGlobe, now Maxar. The [Zenodo record](https://zenodo.org/records/24082148) lists CC BY 4.0 and its README retains imagery provider rights and academic-research conditions. No imagery or flight-level annotations are redistributed.

## Reproduce

The download is resumable. The standard command transfers about 2.65 GB on an empty cache. Full coverage requires another 16,795,168,595 bytes of network traffic, plus assembly space. The downloader preserves range files for repeatability. Retaining both ranges and full archives takes about 38 GB. A successful fetch leaves the evaluation gate closed. The audit returns only aggregate data. The completed installation should report `complete` for each archive, 1,821 queries, and 24,088 local reference chips in total.

```sh
.venv/bin/python -m scripts.p0.holdout_fetch
# Rebuild the development reference ledger via scripts.p0.release before the audit.
.venv/bin/python -m scripts.p0.holdout
.venv/bin/python -m unittest discover -s tests -p 'test_p0_holdout.py' -v
# Complete both full ZIPs using existing ranges, then audit again.
.venv/bin/python -m scripts.p0.holdout_fetch --complete
.venv/bin/python -m scripts.p0.holdout
```
