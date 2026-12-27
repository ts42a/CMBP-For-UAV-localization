# Vufflens-la-Ville survey reference audit

## Eligibility fixed before the two-flight residual analysis

An exposure qualifies for this **candidate** study only if the source TIFF, pulse event, camera pose and PPK position have the same unique ID, every event lies between reliable (quality code 1) bracketing 10 Hz PPK epochs, the interpolated antenna agrees with its tagged value within 0.15 m in 3D, and the antenna reconstructed from the calibrated lever arm and camera pose closes within 0.30 m. Require a downward image-centre ray within 20° of nadir, at least one supplied observation of a surveyed marker, and every observed marker in that exposure within 2 m horizontally when intersecting its surveyed elevation. Exclude every image bearing marker 1, used to read the orientation convention. Require valid terrain and no more than 2 m horizontal disagreement between the centre intersections with terrain and surface models. Do not fit an offset from the remaining checkpoints. Include all exposures passing these rules, regardless of image content. These engineering thresholds are author choices for a 100 m endpoint. They do not specify a confidence level.

Use the geometric image centre at (2560,1920) in continuous pixel coordinates with origin at the upper left corner. Record the principal point projection separately. The geodetic target is a point on the terrain, not the antenna or aircraft. Validate ray geometry using the independently surveyed markers. Treat positioning plus measured discrepancies and explicit sensitivity to height as a conditional uncertainty assessment. Do not infer a per-photo guarantee from a single non-central marker.

## Which photographs provide a separate check

Jan Skaloud, Davide Antonio Cucci and Kenneth Joseph Paul released [IGN6XL](https://zenodo.org/records/4705381) and [IGN8](https://zenodo.org/records/4476489) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Both flights cover Vufflens-la-Ville, Switzerland. Count them as **one site**. The [authors’ methods and calibration tables](https://doi.org/10.5194/isprs-annals-V-1-2021-105-2021) describe differential GNSS surveys of targets tied to AGNES, hardware mid-exposure pulses, navigation processing, attitude calibration and measurements of targets in the photographs. The publisher used approximate projections and template matching to aid target measurement, then inspected the results. The surveyed positions are independent of the study matcher. Marker visibility and identification may still depend on upstream processing.

The eligibility paragraph above was recorded locally before the residual analysis. The two paragraphs and heading at the beginning of this file had SHA-256 `797ed5640540a6ef612d3b827dc10a202314d19f65d156b4d6c26a6e9b7a577f`, without a trusted timestamp. The following **stricter subset was added after** examining the geometry and verifying calibration provenance. No test image was visually examined and no study localizer was run in this audit.

Both published intrinsic tables match the IGN8 calibration in Table 3. The authors also discuss IGN8 for boresight calibration. Keep IGN8 as calibration evidence. On IGN6 require *all* markers observed in the photograph to be absent from the IGN8 marker list and more than 2 m from any listed IGN8 surveyed location or any terrain projection of an IGN8 marker observation, including those with large residuals. The closest such distance in the resulting subset is 14.38 m. This avoids reuse of the listed calibration marks. It cannot establish which measurements entered every historical processing step.

| Stage | IGN6XL | IGN8 |
|---|---:|---:|
| TIFF entries, pulse events indexed to photos and camera poses | 295 | 440 |
| With at least one marker observation | 223 | 252 |
| Geometric checks pass | 222 | 213 |
| Photographs eligible under the strict rule | 110 | 0 |

One marked IGN6 photograph fails the tilt check. The single IGN6 quality-code failure also lacks a marker. In IGN8, exclude five marked photographs used to interpret camera angles, two other marked photographs with excessive tilt, and 32 with inconsistent controls. All 18 observations labelled 19 miss by 552.74–560.17 m. All 16 labelled 20 miss by 7.85–8.66 m. Two photos have both failures. Keep the original assignments and residuals. There was no relabelling. Do not treat these two IDs as a known uniform navigation error. Every other marker observation in the two releases was within 0.69 m on its surveyed plane.

## Identity and timing

Join by integer TIFF stem, never by row index. The event file header and values put GPS time of week before the image number, the opposite of the prose table. The RINEX navigation files supply the 18 s GPS to UTC offset. In the rover observation files, the external XA events have flag 5. Align by serial-number differences, ending on the final pulse. Every assigned pulse agrees within 0.51 microseconds of event-file rounding. This checks file association, without measuring hardware latency.

- IGN6 has 6,394 pulses. The 6,084 initial events reported as false in the flight note all precede the photographs, despite 34 local reversals within that initial segment. Of the last 310 pulses, 15 correspond to the absent serial numbers 4035–4049. Preserve that gap. The paper analysed 290 images, while the archive supplies 295. No image was dropped to force agreement.
- IGN8 has 454 pulses, including 14 before the first image event. All 440 subsequent pulses agree in order.
- On IGN6, the base station in `GPS/README.md` differs by 392.404 m in three dimensions from the approximate ECEF position in `Master/tr2b0621a.18o`. The processed PPK base differs from that approximate value by 2.558 m. A RINEX approximate coordinate is insufficient to validate either solution. `FLIGHT.md` gives base start 373773.8 s, later than 256 exposures. The actual master and PPK records both start at 372773.7 s, before all 295. Neither base coordinate from the prose nor its start time enters the reconstruction. No raw carrier-phase solution was recomputed.
- Across the two flights, the interpolated GNSS antenna trajectory and the event-indexed antenna positions differ by at most 0.011 m. The camera poses plus the calibrated camera-frame lever arm (0.462, −0.001, −0.065) m agree with the event-indexed antenna within 0.148 m. These are internal consistency checks on related solutions.

## Projection and measured errors

The released navigation poses have the boresight and lever arm already applied. Decode the WGS84 tangent plane at 46.55° N, 6.55° E, 0 m using a full three-dimensional topocentric transform. The tangent up ordinate and ellipsoidal height differ with distance. The two supplied forms of the 44 survey points agree in three dimensions to within 0.001 m. Transform planimetry into LV95 (EPSG 2056) and convert the independent Swiss elevations from LN02 using the [elevation reader](../../scripts/p0_next/elevation.py).

Apply the [Agisoft frame model](https://www.agisoft.com/pdf/metashape_1_7_en.pdf#page=89), including affinity, skew and tangential distortion. Marker 1’s five views distinguish the positive-angle XYZ order from the tested sign and ordering alternatives. For camera vectors with right, down and forward axes, rotation into east, north and up is `Rx(roll) Ry(pitch) Rz(yaw) diag(1,−1,−1)`. Invert lens distortion at the geometric centre, trace that ray in 0.25 m vertical increments and bisect the first sampled terrain crossing. Retain grid heading from image up on the local tangent plane. The principal ray lands 1.03–1.59 m away from the geometric-centre projection in the strict sample.

There are 155 observations of 14 distinct survey marks in 110 strict images. The camera sits 94.26–146.62 m above the terrain point. The following horizontal errors are across observations. Shared marks and overlapping photographs are correlated.

| Ray and reference | Median m | 95th percentile m | Maximum m |
|---|---:|---:|---:|
| Published calibration, marker's own elevation | 0.186 | 0.412 | 0.683 |
| Published calibration, 2019 swissALTI3D | 0.188 | 0.413 | 0.684 |
| Separate urban ignCal2 calibration, marker's own elevation | 0.200 | 0.427 | 0.696 |

No matching against the study map enters any of these numbers. No marker-based translation or rotation correction was applied. The table measures **marker errors**. A marker away from the centre is an indirect test of the central ray. The 110 images overrepresent areas with visible survey marks.

## Conditional uncertainty

The private field `uncertainty_m` is a sensitivity calculation. For each view, combine these terms by addition.

1. On a local horizontal plane, take the largest movement from the eight combinations of reported Euler angles shifted by ±3 reported standard deviations and both vertical shifts of ±(1 m + 3 reported vertical standard deviations). Add 3 times the Euclidean norm of the two reported horizontal standard deviations.
2. Add the movements when exchanging the published and ignCal2 lens parameters and when exchanging terrain for 2019 swissSURFACE3D. These contributed at most 0.019 and 0.940 m respectively.
3. Add the GNSS interpolation and lever closure discrepancies, then the largest marker residual on either the survey plane or the terrain.

Across strict exposures this sum has median 0.771 m, 95th percentile 1.113 m and maximum 1.9485 m rounded upwards. These terms share sources and may double count errors. The perturbations need not cover all systematic effects, time offsets or changes between the 2018 flights and 2019 topography. A confidence level and guaranteed absolute accuracy are unavailable.

### Separate stress test without relying on the measured attitude

In 78 of 110 images only one independent marker is available. As a secondary diagnostic assume camera position within 1 m in three dimensions, marker position within 0.10 m, marker-to-centre angular separation error at most 0.25° and true centre elevation within 5 m of its estimate. These are hypothetical limits. For a marker at nominal range *d*, the possible centre rays lie in a cone around its nominal bearing. The half-angle is the measured angular separation plus 0.25° plus arcsin(1.10 m / *d*). At unit vertical drop the cone cuts an ellipse. For bearing tilt *a* and half-angle *b*, the disc bounded by the two extrema tan(*a* − *b*) and tan(*a* + *b*) along its major axis contains that ellipse. Scale the disc by each extreme plausible drop, add the horizontal camera allowance and take the larger distance bound. Convexity in the drop covers the intervening heights. Use the smallest bound across markers.

Under these assumptions, the upper radius is below 100 m for 89 photographs. For the remaining 21 the calculation is inconclusive. This check neither changes selection nor demonstrates errors above 100 m. It shows how much the tighter estimates depend on the actual navigation attitude. See the [secondary calculation](../../scripts/p0_next/navigation_check.py).

## Other navigation datasets screened

- [OrthoLoC](https://deepscenario.github.io/OrthoLoC/) covers many sites and has [CC BY-NC-SA 4.0 files](https://webshare.cvg.cit.tum.de/g/papers/Dhaouadi/OrthoLoC/LICENSE.txt). The [paper’s ground-truth pipeline](https://papers.neurips.cc/paper_files/paper/2025/file/2f6a83edafb6b37a80487ce0a6a47e96-Paper-Datasets_and_Benchmarks_Track.pdf) jointly estimates geometry and poses. The [public training directory](https://webshare.cvg.cit.tum.de/g/papers/Dhaouadi/OrthoLoC/unpacked/train/) did not establish a separate exposure-pulse and surveyed verification path.
- [MUN-FRL](https://mun-frl-vil-dataset.readthedocs.io/en/latest/) offers synchronized nadir, lidar and PPK records under CC BY 4.0. The publishers list 3D position as ground truth, provide [calibration values](https://mun-frl-vil-dataset.readthedocs.io/en/latest/Calibration.html) and distinguish the raw helicopter calibration collection from the unavailable drone calibration collection. Independent surveyed pixel controls were not established.
- [AnyVisLoc](https://github.com/UAV-AVL/Benchmark/blob/main/docs/GROUND_TRUTH.md) uses scene-relative geometry and registers the satellite layer to the aerial reconstruction. [Oxford Osprey](https://dynamic.robots.ox.ac.uk/datasets/oxford-osprey/) has terrestrial survey maps and calibrated cameras but no observed reference trajectories. [AerialVL](https://github.com/hmf21/AerialVL/blob/master/README.md) describes single-point GNSS receiver accuracy. These properties alone do not validate a physical ground point at the geometric centre of a photograph.

## Reproduction

From the repository root, with the Swiss raster dependencies available, run the following. Run the acquisition commands only if needed.

```sh
.venv/bin/python -m scripts.p0_next.elevation_fetch
.venv/bin/python -m scripts.p0_next.navigation_fetch
PYTHONPATH=build/p0_next/deps .venv/bin/python -m scripts.p0_next.navigation
.venv/bin/python -m scripts.p0_next.navigation_check
.venv/bin/python -m unittest tests.test_p0_next_navigation
```

The [fetcher](../../scripts/p0_next/navigation_fetch.py) uses the size and MD5 of the complete IGN6 ZIP and SHA-256 pins on five IGN8 metadata ranges. The GCP and final event-to-directory ranges matched over two separate requests. The ZIP reader checks the CRC of each metadata member read. IGN8 remains a metadata-only source, with no whole-file integrity claim. The [audit](../../scripts/p0_next/navigation.py) writes private `ledger.csv`, `strict.csv`, `checkpoints.csv` and `digest.json` in `build/p0_next/navigation/`. The nine outcome attempts per photograph, if conducted, must be generated separately. These routines never access UAV-VisLoc reservations, compute forecasts or score a localizer.

## Verified input receipt

The full IGN6XL archive matched the provider's **4,085,920,667 bytes** and MD5 `415b93d587cad450b8178e5b124ef77e`. All 295 TIFFs passed their member CRC and layout checks, with 295 distinct SHA-256 digests. Each contains a single 5120 × 3840 uncompressed 8-bit grayscale array in standard orientation. The 12-bit sensor specification does not describe the stored TIFF values. Use the 8-bit values directly and repeat the channel if RGB input is required. The IGN8 camera note lists 2840 rows. The 3840-row model follows the paper, the observed marker coordinates and an IGN8 sample header. No IGN8 image is eligible.

Every geometry field in the final 735-row ledger matched the preliminary metadata calculation. All 219 IGN6 images hashed in a staged partial pass matched the completed archive. The selected 110 rows contain 155 control observations. The [independent review](independent.md) checks the event alignment and coordinate arithmetic separately.

| Artifact | SHA-256 |
|---|---|
| IGN6XL archive | `41be6bac7ac0c39aae7f7c7747ccb3ebd255b089cd5a79ebbe2da9f8ecaf362c` |
| Complete ledger | `0d6e7d8974d7635ee6be1d3095bcd8939c15f3cdc8c357b7f5253762270fd1d7` |
| Strict ledger | `a9a0a52d3bf6a923507f62a87d4309d0b6f18779d0a00f568c406fe522191b22` |
| Marker checks | `27fae97a5ed8e18bf810b10975b6e8bf8dd1906fca16b77e1290429cf1cb2c51` |
