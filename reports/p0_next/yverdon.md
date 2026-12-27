# Yverdon-les-Bains survey reference audit

HEIG-VD Geomatics group (2026), [DJI Phantom 4 RTK, Yverdon-les-Bains (PPK)](https://huggingface.co/datasets/heig-vd-geo/scop-datasets/blob/790f565a0c3fe2099549206edab87d764ca42e5a/datasets/p4rtk_yverdon_2020/README.md), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The local copy contains all 97 released JPEGs of flight 0045 and its records, including base-station data. The provider released an extract from 333 events. Flight 0059 has no trigger log here. Mézières helped establish the file format and stays outside the experiment.

The [eligibility plan](yverdon_plan.md) predates the residual computation. It had SHA-256 `e8482892ba301cf35cf68ee53dc872a8785d6a5264c3a7e14305787bac97bf24`. The [reference builder](../../scripts/p0_next/yverdon.py) uses the metadata and surveyed image coordinates. It does not register test photographs against the study map.

## Exposure association

- Match the numeric JPEG suffix to an ordered MRK camera event in GPS week 2087. Convert to UTC by subtracting 18 seconds. The camera recorded local winter time to whole seconds. The largest absolute discrepancy was 1.404 s. The independent check found each EXIF position nearest its own trigger, with the nearest competing position at least 7.72 m away across this extract. The maximum EXIF–event difference was 0.004 m. This is a consistency check on fields that can share an origin.
- Use the 4,397 provider PPK antenna positions and require fixed bracketing solutions at observed epochs. The raw receiver file starts with an anomalous epoch in 1980. Preserve it and skip that first epoch as documented by HEIG-VD. Interpolate at the trigger, then apply the event's north, east and down offsets in metres. The largest discrepancy with the recorded camera event was 0.032 m, rounded up. This verifies timing and lever-arm handling against the supplied trajectory. The receiver solution was not recomputed.
- Convert the processed camera's LV95 location and LN02 height to compare with the event's ellipsoidal coordinates. The largest difference was 0.018 m, rounded up. Use the camera as the ray origin. Keep it separate from both the antenna and the ground projection. All 97 exposures passed the timing and position checks.

## Independent survey measurements

Of 97 exposures, **25** have at least three pinned measurements and pass all checks. The other 72 have fewer than three. The extract contains 173 manual pins in total. On the selected images, 94 observations reference 18 distinct surveyed points. Thirteen photographs have three pins, seven have four, three have five and two have six. Software projections without the pinned flag supply no evidence here.

For each photo use its own raw DJI distortion parameters and optical centre offsets. Interpret DewarpFlag 0 as raw distortion, with focal lengths and centre offsets in pixels followed by radial and tangential coefficients in Brown–Conrady order. Invert distortion for each measured pixel and for the centre (2736, 1824) of the 5472 × 3648 array. Fit only the rotation aligning unit rays to surveyed 3D directions from the fixed camera position. The survey H values are treated as LN02, checked against [independent terrain heights](elevation.md). Intersect the centre ray with the bilinearly sampled bare-earth terrain. Surface intersections and leave-one-point-out solutions are separate sensitivity checks. Neither the adjusted project calibration nor a site-wide correction is used.

| Check | Result |
|---|---:|
| Minimum angular spread after withholding a target | 15.19° |
| Maximum centre tilt | 0.791° |
| Held-out horizontal RMSE at surveyed height | 0.182 m |
| Largest held-out discrepancy | 0.475 m |
| Largest centre change on leaving one point out | 0.142 m |
| Largest horizontal change on substituting surface height | 0.0013 m |
| Largest combined reference sensitivity | 0.614 m |

Each residual uses a point omitted from that orientation fit. All available pinned points contribute to the final orientation. Repeated observations of the same point are dependent. This validates the geometry against a survey independent of the localizer. The residuals are not direct measurements of every image centre.

The per-photo sensitivity adds the maximum withheld error, maximum centre movement, terrain substitution, camera and antenna discrepancies, and the 0.02 m point uncertainty reported in the project. This sum is an engineering sensitivity with correlated components. The [protocol](protocol.md) applies the larger 5 m minimum plus a second analysis at twice the chosen radius. The private audit files are `build/p0_next/yverdon/ledger.csv` and `withheld.csv`.
