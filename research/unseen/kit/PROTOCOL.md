# Does the map add value beyond exactly the same decisions?

## Registration and independence

This separate field-image test fixes the following rules before any map model, image matching or outcome analysis on these regions. It follows the exposed Chinese and Swiss experiments, including the 20-return and cumulative results. The three US regions are absent from the Chinese training and calibration data and the Swiss tests. Only public documentation, file inventories, sample metadata and map availability have been examined for feasibility. No prior UAV matching outcomes from these regions were consulted. Public pretraining overlap is unknown. This is a local, retrospective lock without third-party timestamping. The separate zero-support reserves stay closed.

## Three fixed regions

Use the first 60 camera files in ascending original path order in the images directory of each public OpenDroneMap repository below. Include each record once. Verify published Git blob digests and recorded EXIF capture times and geotags for the complete selection. Require ordered time and no gap greater than 600 seconds within a prefix. Preserve ties in original name order. The first five are the earliest five recorded opportunities in that prefix. We cannot establish that a publisher included takeoff or every shutter event. No substitution, tuning, removal by result, or recruitment following any results.

- [Bellus](https://github.com/OpenDroneMap/odm_data_bellus/tree/36f80864035e243aa443420b9be867770d7e8118)
- [Caliterra](https://github.com/OpenDroneMap/odm_data_caliterra/tree/bec3dc7296e90aacb3930eb9df8061849fbfe0d0)
- [Waterbury](https://github.com/OpenDroneMap/odm_data_waterbury/tree/0d0da970ae4d7b443cd84a47902ff73c306963e9)

Check that the full map rectangles are separated by more than 5 km and are outside the China and Swiss study areas. The US sites were chosen for accessible geotags, chronological camera series and independent reference coverage. Use [USGS NAIP Plus](https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPPlus/ImageServer) RGB orthoimagery. The WGS84 grid has 16,384 samples per axis and 0.27 m nominal spacing near the centre, close to the original Chinese map spacing. The area centre is the first geotag rounded to 0.001 degrees. Use 16 contiguous 2048-square JPEG exports at twice the output spacing, then bilinear enlargement of the assembled raster. This does not add detail. The service mixes acquisition dates and resolutions. No claim of contemporaneous coverage. Verify the export extent against GeoTIFF metadata, complete margins and hashes. If the specified data cannot be assembled, withhold the three-region finding. Do not zero-fill missing source data.

## One simulated search per photograph

Use one 300 m search per photo, the middle previously tested radius, draw zero. The single stream avoids same-image feedback and ensures exactly one past decision per earlier call. Generate the Gaussian prior using the existing offset_for and shift functions, seed 20260927, lower-case site key, unmodified original basename, radius 300 and draw 0. No replacement for an unusual prior. Require the entire search and largest verification crop to fit inside the map. The evaluator holds file identities and geotags. The fixed seven-group Chinese model receives only the original twelve numeric map and search features, and its geometry comparator only log radius and count. No refitting. Save and hash all map probabilities before matching any of the 180 photographs. Seal the full input and code manifest first. The frozen DINOv2 ViT-S/14 CPU localizer sees untagged RGB, map and simulated prior, never ground truth or earlier results. Keep its original top 20 retrieval, rotations, 2× and 3× crops, verification and patch_20 acceptance. Use a clean query cache for each attempt. Precomputed map descriptors may be reused. Incomplete or failed execution blocks reporting until the identical inputs run successfully. Never convert a software error into a rejection.

Use WGS84 distance from the estimated match to the recorded camera geotag. Y=1 if accepted and within 100 m, else zero. This is agreement with camera geotags. It does not certify the ground projection of the image centre, a corrected aircraft position or flight safety. Count wrong accepts as accepts in history. As an engineering sensitivity, hold inputs and decisions fixed and allow labels to vary on accepts between 75 and 125 m inclusive. Report minimum and maximum possible paired gains, using the same label for each pair of predictions. This is not a measured bound on geotag error.

## Matched histories

All rules attempt all photographs. Reset between regions. For exposure time t, forecast at t minus 1 s. A past bit from time v is eligible if and only if v + 60 s is strictly less than t minus 1 s, using recorded camera seconds and an assumed delay. One shared sequence carries the most recent 20 eligible acceptance bits in capture order. Let n be its length and s its sum. No current decision, past correctness, distance, future result, or other flight can enter. Save the forecasts and digest before scoring. Report the effective n at each stage.

- Primary map plus feedback u = (2p+s)/(2+n), using the archived seven-group model probability p.
- Primary feedback alone h = (1+s)/(2+n), identical two virtual observations centred on 0.5.
- Stronger controls v = (2c+s)/(2+n) with c the unweighted mean of the seven Chinese nonpilot group success rates (0.39735134508050096), and g = (2q+s)/(2+n) with q the frozen geometry-only forecast.
- Show map alone. As sensitivities repeat u, h, v and g with every eligible return on both sides, and with 0 and 5 seconds of assumed delay using up to 20 returns. No sensitivity replaces the primary result.

## Scoring and wins

Brier loss is the mean squared error against Y. Gain is the comparator loss minus map-plus-feedback loss. Weight all photos equally within each region, then each region equally. Report all regions, equal-region means and all leave-one-region-out means. Never pool the three with the previous experiments.

1. The primary comparison is u against h on all 60 calls. A directional win requires a strictly positive gain in **each of the three** regions. A tie fails. A claim of added value beyond both source frequency and search geometry additionally requires u to beat v and g separately in every region. Report losses and mixed signs symmetrically. Report whether the lower sensitivity bounds also clear zero in every region.
2. Repeat those tests independently on calls 1–5. Also compare to calls 6–60. To say the map helps most at the start, require an early win against h AND early gain strictly above later gain at each site. Cold starts test the priors alone. Score the first five calls that have at least one available earlier decision separately with the same directional rule. If there are fewer than five such calls in any region, withhold this last verdict.
3. Report all cold starts and the strata n=1–4, 5–19 and 20. A missing stratum is unavailable. Report the first five calls individually, including the number of available bits. The early comparison is by attempted photograph, never conditioned on success or acceptance. The two matched predictions differ by 2(p−0.5)/(n+2), so their separation naturally shrinks. This algebra alone says nothing about accuracy.
4. These are descriptive replication rules with no safety margin or population significance claim. Report any deviations. Verify inputs and recompute with an independent implementation. Keep images, geotags, forecasts and individual decisions on the private drive. No automatic changes to the prior manuscript or public release.
