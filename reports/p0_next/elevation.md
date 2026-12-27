# Swiss terrain and survey checks

**20 December 2026.** Ground-height RMSE against the surveys was **0.042 m
at Vufflens** and **0.078 m at Yverdon**. All 69 distinct survey coordinates
were covered. These residuals describe vertical agreement at those points.
They do not bound the horizontal position of every photograph or landmark.

## Controls

For each point we subtracted surveyed height from the sampled raster height.
The rows count points once, regardless of the number of images in which a
marker appears. There was no offset fitting, outlier exclusion, matching
or use of a UAV image.

| Site | Layer | Points | Mean (m) | Median (m) | RMSE (m) | Min to max (m) |
|---|---|---:|---:|---:|---:|---:|
| Vufflens-la-Ville | Ground | 44 | +0.034 | +0.033 | 0.042 | −0.034 to +0.100 |
| Vufflens-la-Ville | Surface | 44 | +0.063 | +0.067 | 0.066 | +0.008 to +0.100 |
| Yverdon-les-Bains | Ground | 25 | +0.054 | +0.058 | 0.078 | −0.150 to +0.157 |
| Yverdon-les-Bains | Surface | 25 | −0.016 | −0.007 | 0.059 | −0.288 to +0.016 |

- **Vufflens** uses the survey’s geodetic coordinates and ellipsoidal heights.
  The `Camera/Data/GCPs/WGS84.txt` members from [IGN flight 6](https://zenodo.org/records/4705381)
  and [IGN flight 8](https://zenodo.org/records/4476489) passed their ZIP
  CRC checks and were byte-identical. The script pins the member digests.
  It converts degrees, minutes and seconds to decimal degrees, projects to
  LV95 and compares ellipsoidal heights. Local tangent-plane up differs
  from geodetic height away from its origin.
- **Yverdon** uses the 25 points in `gcp/coord_points.csv`. [HEIG-VD’s survey notes](https://huggingface.co/datasets/heig-vd-geo/scop-datasets/blob/790f565a0c3fe2099549206edab87d764ca42e5a/datasets/p4rtk_yverdon_2020/README.md)
  name LV95 for these points and explicitly name LN02 for the derived
  camera positions. Treating point H as LN02 is an assumption. The small
  observed differences are consistent with that choice.

## Source data and extent

© swisstopo. We used the 2019 edition of both [swissALTI3D](https://www.swisstopo.admin.ch/en/height-model-swissalti3d)
at 2 m and [swissSURFACE3D Raster](https://www.swisstopo.admin.ch/en/height-model-swisssurface3d-raster)
at 0.5 m. This was the common edition nearest the 2018 and 2020 flights.
The terrain layer represents ground. The surface layer includes buildings
and vegetation. Seasonal changes, moving objects, disturbances and
interpolation at edges can change the visible surface.

| LV95 extent in metres | East | North | Cells per layer |
|---|---|---|---:|
| Vufflens | 2,530,000–2,532,000 | 1,157,000–1,160,000 | 6 |
| Yverdon | 2,540,000–2,541,000 | 1,181,000–1,182,000 | 1 |

[The fetcher](../../scripts/p0_next/elevation_fetch.py) checks each tile
against the SHA-256 from the Swiss [terrain](https://data.geo.admin.ch/api/stac/v1/collections/ch.swisstopo.swissalti3d)
and [surface](https://data.geo.admin.ch/api/stac/v1/collections/ch.swisstopo.swisssurface3d-raster)
catalogues and pins the [PROJ conversion grid](https://cdn.proj.org/ch_swisstopo_chgeo2004_ETRS89_LN02.tif)
by SHA-256. The 15 source files total 103,106,243 bytes. All 14 tiles
passed header, geometry and missing-data checks. The [sampler](../../scripts/p0_next/elevation.py)
interpolates bilinearly across internal tile edges using pixel centres.
It rejects extrapolation. Its outermost valid points lie 1 m inside the
terrain extent and 0.25 m inside the surface extent. Both layers include
at least a 200 m margin around the supplied flight extents.

## Vertical conversion

The local PROJ operation takes LV95/LN02 (EPSG:2056+5728) to longitude,
latitude and ellipsoidal metres (EPSG:4979). It uses the combined Swiss
HTRANS and CHGeo2004 grid and the Swiss ETRS89 approximation to WGS84.
There is no time-dependent frame correction. Conversion fails on a missing
or changed grid. This matters because omitting the grid loses about 50 m
of vertical offset here.

The [federal REFRAME service](https://www.swisstopo.admin.ch/en/rest-api-geoservices-reframe-web)
requires three operations in sequence, as documented in
[Report 16-03, sections 4.7, 4.9 and 4.2](https://www.swisstopo.admin.ch/dam/en/sd-web/3xmcWvfxgG6X/Report16-03.pdf).
Convert LN02 to LHN95, then to Bessel ellipsoidal height. Only then call
`lv95towgs84`. Feeding LN02 directly to that last operation gives a
0.95–1.39 m error at these sites.

| Test point E, N, LN02 (m) | LHN95 (m) | Bessel (m) | REFRAME ellipsoid (m) | PROJ minus REFRAME (m) |
|---|---:|---:|---:|---:|
| 2531500, 1158000, 450 | 449.974531 | 448.613524 | 499.917478 | +0.000237 |
| 2540600, 1181300, 450 | 449.964978 | 449.045809 | 499.733765 | −0.000996 |

Longitude and latitude differed by less than 3 × 10⁻¹⁰ degrees at these
samples. The computations share Swiss geodetic models. Agreement to 1 mm
here checks implementation. Swisstopo describes the LN02–LHN95 conversion
itself as having decimetre accuracy.

## What the map provider verifies

The federal SWISSIMAGE metadata layer reports 2023 at 10 cm for
[all six Vufflens cells](https://api3.geo.admin.ch/rest/services/api/MapServer/identify?geometry=2530001,1157001,2531999,1159999&geometryType=esriGeometryEnvelope&layers=all:ch.swisstopo.images-swissimage-dop10.metadata&mapExtent=2530000,1157000,2532000,1160000&imageDisplay=800,1200,96&tolerance=0&sr=2056&returnGeometry=false&lang=en)
and [the Yverdon cell](https://api3.geo.admin.ch/rest/services/api/MapServer/identify?geometry=2540600,1181300&geometryType=esriGeometryPoint&layers=all:ch.swisstopo.images-swissimage-dop10.metadata&mapExtent=2540000,1181000,2541000,1182000&imageDisplay=800,800,96&tolerance=0&sr=2056&returnGeometry=false&lang=en)
at the time of inspection. These live links may change with a new edition.

The [2022 product guide, sections 1.6, 3.2 and 3.3](https://www.swisstopo.admin.ch/dam/de/sd-web/WchyQCcLkyd9/Produktinfo_SWISSIMAGE10cm_DE.pdf)
describes ground control measured with GNSS and orthorectification with
swissALTI3D. For native 10 cm imagery the reported horizontal standard
deviation is 0.10 m with 0.5 m terrain or 0.15 m with 2 m terrain. The
queried metadata did not identify which terrain version was used. The
[updated quality-control description](https://www.swisstopo.admin.ch/dam/en/sd-web/Hfgp8rqJNs2f/Produktinfo_SWISSIMAGE_2026_EN.pdf#page=14)
also describes statistical checks and comparisons with reference data.

These are product-level specifications. The queried metadata did not
supply measured horizontal residuals on these tiles. The independent
survey comparison above checks heights only. Terrain inputs can be
shared with orthophoto production, and elevated objects can appear
displaced in conventional orthophotos.

## Relative registration against SWISSIMAGE

A [separate check](../../scripts/p0_next/elevation_registration.py) compares
the 2019 laser survey with the 2023 orthophoto, without UAV images, geographic
query matching, a fitted translation or changes to eligibility. The full
10 cm SWISSIMAGE files for the seven 1 km cells passed the checksums in
[the orthophoto manifest](../../configs/p0_next_ortho.json) and totalled
481,107,277 bytes. We checked LV95 bounds, pixel convention and scale before
averaging 5 × 5 native pixels to 0.5 m.

Two measurements address different features.

- **Raised edges.** Trace the boundary where the 0.5 m surface rises above
  2.5 m over the resampled ground model. Keep edges near relatively flat
  elevated patches. This method can include trees and roof edges. A 2023
  terrain-rectified building can lean away from its ground footprint.
- **Ground intensity.** In each 1 km cell containing a survey target,
  [the LiDAR reader](../../scripts/p0_next/elevation_lidar.py) streams the
  [2019 swissSURFACE3D point cloud](https://www.swisstopo.admin.ch/en/height-model-swisssurface3d).
  It selects unflagged [class 2 ground returns](https://www.swisstopo.admin.ch/dam/de/sd-web/uIK9XXLTAGiI/swissSURFACE3D-ProdInfo-DE.pdf#page=5)
  and averages log intensity on the same grid with Gaussian smoothing.
  Low point density and areas where surface and ground differ by at least
  0.75 m are masked with an extra 1 m margin. The original diagnostic used
  one tile per site. We added two Vufflens cells to cover all target centres
  after inspecting the central tiles, retaining the scoring rules.

Each tile has 64 disjoint 125 m squares. Compare the middle 105 m of the
laser data to the entire square in SWISSIMAGE. Search ±10 m on each axis
in 0.5 m steps. Each edge contributes according to strength and the cosine
of twice the gradient angle difference, so a reversal of contrast is allowed.
Normalise by total laser edge weight. Use a quadratic fit around the peak
on each axis. The sign convention is map position minus laser position,
positive east and north.

The exploratory screen requires at least 128 units of edge weight, an
interior peak of at least 0.03 and a peak at least five standard deviations
above the median of scores 3 m or farther from that peak. Require a margin
over the strongest such alternative of 1.5 standard deviations. A synthetic
repeated pattern passed even after rotation, so before the real-data check
we added a requirement that the peak be at least 1.2 times the peak after
rotating the laser template by 180°. Apply the same rule in reverse when
counting rotated controls. The screen supplies no statistical significance
level. Nearby scores share pixels, and an ambiguous patch can pass by chance.

### Displacements and local support

The four point-cloud archives passed the published SHA-256 checks and
totalled 513,411,471 bytes. The table retains all supported windows,
including large offsets. The median radial displacement is the median
of the individual vector lengths.

| Site and measurement | Windows | Enough edges | Supported | Rotated support | Median east, north (m) | Median radial (m) | Maximum radial (m) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Vufflens, ground | 192 | 168 | 32 | 0 | −0.131, −0.078 | 0.237 | 8.569 |
| Vufflens, raised | 384 | 265 | 93 | 1 | −0.739, +0.747 | 1.472 | 11.191 |
| Yverdon, ground | 64 | 59 | 16 | 1 | +0.035, −0.030 | 0.085 | 8.063 |
| Yverdon, raised | 64 | 58 | 13 | 0 | −0.258, −0.324 | 1.327 | 4.253 |

**Local coverage is sparse.** On the provisional geometry lists, 24/110
Vufflens and 3/25 Yverdon centres fall inside a 125 m square with a
supported ground peak. Just 13/110 and 1/25 lie inside its central
105 m laser template. This is block-level evidence only. A peak can come
entirely from edges far from the target within the same square.

| LV95 tile | Supported ground windows out of 64 | Centres | In supported windows | In supported templates |
|---|---:|---:|---:|---:|
| 2531–1157 | 4 | 1 | 0 | 0 |
| 2531–1158 | 15 | 62 | 5 | 3 |
| 2531–1159 | 13 | 47 | 19 | 10 |
| 2540–1181 | 16 | 25 | 3 | 1 |

The single target in 2531–1157 has no supported ground window. The
three western Vufflens tiles at easting 2530 have no target centres and
were checked for raised edges only. The local coverage file lists the
centres of every unsupported target window. The registration files retain
the rejected peaks, including 60 and 14 ground peaks exceeding 5 m
at Vufflens and Yverdon respectively, and 63 and 13 raised peaks.

### Large supported offsets

All seven supported offsets above 5 m are listed below. The distance is
from the nearest provisional target centre to the **edge of the 125 m
square**, measured in the LV95 plane. The last column counts target-centred
100 m circles intersecting the square. No target centre was inside any
of these squares.

| Site | Measurement | Square centre E, N (m) | Offset length (m) | Nearest target to edge (m) | Intersections |
|---|---|---|---:|---:|---:|
| Vufflens | Ground | 2531312.5, 1157437.5 | 8.57 | 471.3 | 0 |
| Yverdon | Ground | 2540562.5, 1181937.5 | 6.12 | 509.6 | 0 |
| Yverdon | Ground | 2540562.5, 1181812.5 | 8.06 | 385.0 | 0 |
| Vufflens | Raised | 2530062.5, 1159437.5 | 8.56 | 1414.5 | 0 |
| Vufflens | Raised | 2530062.5, 1159312.5 | 11.19 | 1385.6 | 0 |
| Vufflens | Raised | 2531687.5, 1158937.5 | 8.82 | 59.2 | 10 |
| Vufflens | Raised | 2531687.5, 1158812.5 | 5.89 | 105.5 | 0 |

The 8.82 m Vufflens feature moved 7.17 m west and 5.14 m north from the
surface model to the orthophoto. The ground peak in the same block was
ambiguous. Possible explanations include relief displacement, actual change
and incorrect correspondence. This screen cannot distinguish them. The
overlap count only describes proximity. It does not show that any fix
changed or that a wider search avoided these areas.

The two swisstopo products share a reference system and may share
terrain inputs. The ground medians weigh against a large uniform shift
within the sampled areas, but many windows lacked support, rotated
controls occasionally passed and genuine displacements beyond the search
range can be missed. No map correction, absolute error bound or scoring
permission follows from this diagnostic.

## Reproduction

Install the project dependencies and Rasterio (verified with 1.5.2).
The local environment keeps Rasterio in `build/p0_next/deps`. The survey
check uses the IGN 6 ZIP, the IGN 8 verified metadata ranges read by
`navigation_fetch.open_calibration()` and the Yverdon ground-point CSV.
During download the IGN 6 control member can also be read from the
navigation audit’s partial archive. The pinned member checksum applies
in either case. Only the full navigation audit checks the full IGN 6 ZIP.

```sh
.venv/bin/python -m scripts.p0_next.elevation_fetch
PYTHONPATH=build/p0_next/deps .venv/bin/python -m scripts.p0_next.elevation_check
.venv/bin/python -m scripts.p0_next.elevation_lidar --with-orthos
PYTHONPATH=build/p0_next/deps .venv/bin/python -m scripts.p0_next.elevation_registration
.venv/bin/python -m scripts.p0_next.elevation_coverage
.venv/bin/python -m unittest discover -s tests -p 'test_p0_next_elevation*.py' -v
```

[The audit](../../scripts/p0_next/elevation_check.py) writes
`build/p0_next/elevation/checks.json`. The local source inventory is
`datasets/raw/p0_verified/elevation/sources.json`. For either
`Terrain("vufflens")` or `Terrain("yverdon")`, call `ln02(e, n)` for
levelled heights or `height(e, n)` for ellipsoidal heights. Both use bare
ground unless `surface=True`. Call `to_wgs84(e, n, h)` with LN02 height.

The [coverage audit](../../scripts/p0_next/elevation_coverage.py) requires both
final `ledger.csv` files. It uses `eligible=1` for Yverdon and
`strict_holdout=1` for Vufflens. It records the two input digests per site
and writes `target_coverage.json` beside `registration_yverdon.json` and
`registration_vufflens.json` in `build/p0_next/elevation/`. During source
verification, `--provisional` reads `geometry_only.csv` with
`geometry_strict=1` and writes `target_coverage_provisional.json` separately.
