# P1 execution record before Swiss outcomes

20 December 2026 UTC. This handoff implements the [Swiss v2 protocol including the grid amendment](../p0_next/protocol.md). The [P0 input seal](../../configs/p0_next_lock.json) is the closed snapshot from before evaluation. Its trusted SHA-256 is `1cf658f72d1dc8e5c25e87f68b666c71c2ff116615f74577803282471aa1f4e7`. This authorization opens only the two Swiss cohorts for one comparison. Version 1, its reserved flights and all other reserves stay closed. Older development results and Swiss survey diagnostics were known before the study.

## Population and target

Use every locked photo at Yverdon (25 from 0045) and Vufflens (110 from IGN6). Retain all three seeded draws at each of 100, 300 and 1,000 m per photo. The expected totals are 225 and 990 attempts. No tuning, replacement, additional sites or exclusions after outcomes. Each site contributes one half of the result. Each contains one survey. Nine perturbations share a photo and do not supply nine independent observations.

Forecast an accepted `patch_20` fix within 100 m of the ground projection of the image centre. Keep the [source-trained models](../p0/transfer.md#frozen-forecasts-and-analysis) unchanged. Use the 0.5 constant and the calibrated logistic model with search geometry and map texture. No target labels, recalibration, flight identity, preceding requests, time, match feedback or query image enter the forecaster. Additional Chinese development comparisons have no role in this decision.

The [reference checks](../p0_next/README.md) use exposure logs, sensor geometry, terrain and surveyed markers. The actual centre of each image was not independently surveyed. Use the 2023 SWISSIMAGE aerial reference, which postdates the flights. Sample the same 20 cm overview onto the amended nominal 10 cm grid everywhere. This changes crop coverage without recovering detail. Keep the frozen CPU DINOv2 pipeline, 1,024-pixel tiles on a 512-pixel stride, 2× and 3× verification crops and original geometric filters. Yverdon is close to the scale cutoff.

## One-way handoff

The evaluator verifies the P0 seal and creates complete map-only texture and embedding arrays in tile order from the checked rasters. Bind their receipt, this procedure, the implementation and both private roster digests in [the execution seal](../../configs/p1_execution.json) before asking for predictions. The custodian retains the joins, private images and reference coordinates. An independent reviewer checks the separation and the forecast receipt before matching.

On this Mac, each model worker runs with a separate macOS sandbox profile, a private scratch directory and no network access. It tests denial of private files before accepting requests. The evaluator selects the map for each process and sends one untagged prior and radius at a time. The feature routine uses the complete texture table, comparing the first query per map to the direct extractor. Only the twelve allowed numbers reach the probability function. Record all 1,215 paired probabilities and their SHA-256 before obtaining any fix.

For matching only, send native untagged RGB bytes and dimensions with each request. Check the pixel digest before dispatch. Use five CPU workers with two threads each, one outstanding request per worker. Keep the verified static map and weights. Clear the index cache before and after every localization. The broker alone attaches opaque attempt keys. Require exact unique coverage in each phase and agreement on search counts. A real rejection, including an empty search, has outcome zero. A software error, missing result or failed integrity check invalidates the pair. Neither started phase can be resumed or replaced.

## Frozen decision

Use WGS84 geodesic distance d in metres. For each photo set u to the larger of 5 m and its geometry sensitivity plus 1 m for map alignment and 0.5 m for coordinates. For an accepted fix assign success if d + u ≤ 100 and failure if d − u > 100. Otherwise keep both possibilities, using the same label for both forecasts. Repeat with 2u. These are engineering sensitivity assumptions without guaranteed coverage.

Compute squared error at 0.5 **minus** squared error for texture. Positive favours texture. Average within photo, then within site, then across the two sites equally. Compute both extremes and suppress a single primary estimate wherever ambiguous. With two sites, each individual site also gives the result after omitting the other. A range containing zero leaves the direction unresolved. No mission margin, equivalence claim, population test, live navigation claim or extrapolation to other localizers is authorized.

## Execution order

From the project root, use the [P0 environment](../p0_next/reproduce.md). These are the original steps for a fresh evaluation. Preserve the existing receipts. To verify a completed run, repeat only the input verifier and final scorer with the independently recorded forecast digest. The scorer compares existing outputs byte for byte.

```sh
export PYTHONPATH="$PWD/build/p0_next/deps"
.venv/bin/python -m scripts.p0_next.seal
.venv/bin/python -m scripts.p1.prepare
.venv/bin/python -m scripts.p1.broker pin
# PIN is the execution SHA-256 recorded at the pin step.
.venv/bin/python -m scripts.p1.broker predict --pin-sha256 "$PIN"
# F is the separately verified forecast SHA-256 recorded before matching.
.venv/bin/python -m scripts.p1.broker match --pin-sha256 "$PIN" --forecasts-sha256 "$F"
.venv/bin/python -m scripts.p1.score --forecasts-sha256 "$F"
```

Keep private ledgers under `build/p1`. Publish only aggregate results, digests and audit records in this project. UTC timestamps come from the local system. Separate processes and separate review agents share a machine. The records provide local integrity checks without independent institutional custody or external timestamping.
