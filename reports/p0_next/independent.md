# Independent check of the Swiss reference geometry

**20 December 2026.** This review used survey coordinates, camera and navigation metadata, published marker observations, terrain grids and file hashes. It involved no viewing of photographs, feature extraction, study matching, forecasting or outcome scoring. **Study outcomes remain closed.**

## Timing and projection

For **Vufflens** I associated each event independently by searching the raw rover pulse times. Each of the 735 matches was unique within 0.51 microseconds, and consecutive serial-number differences matched the pulse-index differences. Master and rover records bracketed all 295 IGN6 and 440 IGN8 image events at 10 Hz. The IGN6 base coordinates and start time in the prose conflict with the records as detailed in [the navigation audit](navigation.md). I used the processed solution and raw timestamps. I did not recompute a carrier-phase solution or measure shutter latency.

I recomputed camera rays with explicit rotation matrices and OpenCV lens inversion, used direct WGS84 geocentric equations to convert the tangent frame and sampled the Swiss terrain, surface and vertical conversion grids with SciPy. Comparing every exposure with the final ledger gave the same geometry decisions and a maximum three-dimensional centre difference below 0.001 mm. That numerical agreement uses common source observations and horizontal datum transforms. It does not quantify physical accuracy.

IGN6 contributes 110 qualifying photographs and 155 observations on 14 distinct marks. The nearest calibration mark was 14.38 m away. Horizontal residuals at the surveyed elevations had RMSE 0.234 m and maximum 0.683 m. Of these photos, 78 have only one observed mark. IGN8 contributes no test photographs. The full IGN6 ZIP passed the publisher MD5 check. All 295 TIFF members passed their CRC and matched their ledger SHA-256 values. Only the five pinned metadata ranges were needed from IGN8.

For **Yverdon** all 97 candidate timestamps had normal raw observation brackets, fixed 5 Hz PPK brackets and base coverage. Interpolated antenna plus recorded lever offset differed from the trigger position by at most 0.032 m. The file of derived camera positions agreed within 0.018 m. The sources share measurements. I checked XML survey and position references against the separate CSV files, inverted the lens equations by root finding and solved the attitude by a quaternion eigenproblem. All 97 source digests and camera headers passed. Each GPS tag was closest to its own trigger among all 333, with the nearest alternative at least 7.72 m away and a maximum clock difference of 1.404 s. The same lens calibration was recorded throughout. The 25 frames with at least three pins yielded 94 withheld observations on 18 distinct marks. Horizontal RMSE was 0.182 m, maximum 0.475 m, and maximum movement after dropping any one pin was 0.142 m. All inclusion decisions agreed. The largest centre difference from the final Yverdon ledger was below 0.001 mm.

For the selected photographs, recomputing the geometry sensitivity gave maxima of 1.94841 m for Vufflens and 0.61357 m for Yverdon. I independently varied Vufflens camera attitude, terrain height and lens parameters. For Yverdon I recombined the recorded sensitivity terms after independently checking the rotation fit and withheld residuals. With the protocol’s additional 1.5 m allowance every photo therefore uses the 5 m floor. This is an engineering sensitivity. Only 24 of 110 Vufflens centres and 3 of 25 Yverdon centres lie in blocks with a supported ground registration peak, as detailed in [the map audit](elevation.md). Neither the marker residuals nor that sparse check establish a 5 m guarantee.

## Matcher scale before any outcomes

The [fixed verifier](../../configs/matcher_stage4_frozen.yaml) accepts fitted scales from 0.25 to 4. I projected one resized query pixel along each axis, by central differences around the geometric centre, to a horizontal plane passing through the estimated intersection. The two singular values give local metres per pixel. I divided these by the nominal map crop metres per resized pixel, computed as 1,024 times context scale times grid spacing divided by 448.

| Site | Grid spacing | 2× local scale range | 3× local scale range |
|---|---:|---:|---:|
| Vufflens | 20 cm | 0.213–0.327 | 0.142–0.218 |
| Yverdon | 20 cm | 0.126–0.150 | 0.084–0.100 |
| Vufflens | 10 cm | 0.425–0.655 | 0.283–0.436 |
| Yverdon | 10 cm | 0.252–0.300 | 0.168–0.200 |

At 20 cm both axes fall below the lower bound at 2× for 76 of 110 IGN6 photos and all 25 eligible Yverdon photos. At 10 cm both axes clear that bound at 2× throughout, though Yverdon remains below it at 3×. This motivated the [pre-outcome amendment](protocol.md#pre-outcome-amendment-on-grid-spacing). Interpolating the 20 cm overview to 10 cm changes sample spacing without adding source detail. These are local flat-plane calculations. Relief, distortion and spatially varying scale can still affect a fitted transform.

## Staging and coverage

I used the supplied camera positions to reconstruct the terrain intersections, the nominal north-up map grid, all opaque photo and attempt identifiers, and the deterministic offsets from the original basenames. I verified each raw RGB stream by length and SHA-256 against its private record, without decoding or viewing the image. Each of the 135 photographs has one draw at each of the nine radius and repeat combinations. Every draw covers its entire search region plus 1,536 pixels for the largest context crop. The roster contains zero support labels and zero study outcomes.

| Site | Photos | Draws | Smallest additional margin (px) | Largest camera-to-target displacement (m) |
|---|---:|---:|---:|---:|
| Yverdon | 25 | 225 | 9,103.56 | 0.5371 |
| Vufflens | 110 | 990 | 8,939.24 | 38.8691 |

I verified 256 source objects totalling 7,151,351,549 bytes. These include the five IGN8 ranges and 114 orthophoto prefixes. The corresponding checks do not certify unread portions of the remote objects.

## Input lock

**Verified.** The final [local lock](../../configs/p0_next_lock.json) has SHA-256 `1cf658f72d1dc8e5c25e87f68b666c71c2ff116615f74577803282471aa1f4e7`. I independently read and hashed all 158 private files, both complete computational map arrays among them, the 256 source files, every corresponding evidence copy and all 79 files in the software inventory. The independent fingerprints agree with both manifest digests. Both map digests agree with their sampling checks. The twelve recorded package versions, Python version and architecture also agree. The [second implementation review](lock_review.md) tests the staging and evaluation interfaces separately.

## Rechecking this local instance

The local review scripts and summaries are in the ignored directory `build/p0_next/qa/`. The geometric check uses the five pinned IGN8 ranges, the IGN6 archive and the HEIG-VD release inventory. After staging, sealing and creating the evidence copy, rerun the checks from the project root.

```sh
PYTHONPATH=build/p0_next/deps .venv/bin/python -B build/p0_next/qa/recheck.py
PYTHONPATH=build/p0_next/deps .venv/bin/python -B build/p0_next/qa/private.py
PYTHONPATH=build/p0_next/deps .venv/bin/python -B build/p0_next/qa/lockcheck.py
```

Independent recomputation in the same workspace provides no external registration, sealed custody or external timestamp.
