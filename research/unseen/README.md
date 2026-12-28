# Does a map improve a forecast with the same feedback?

The map reduced Brier loss in Bellus and Waterbury. Caliterra's larger loss outweighed both gains. The [locked test](kit/PROTOCOL.md) required a strictly lower loss in all three regions. The overall comparison and the first five attempts both missed that criterion.

Each sequence contributed its earliest 60 published photographs. Both forecasts used the same last 20 eligible accept or reject decisions, or fewer if unavailable. Decisions reset between regions. A response at the deadline was too late. The main analysis assumed 60 seconds of delay and forecast one second before exposure. An incorrect acceptance still counted as an acceptance in the history.

| Region | Accepted | Within 100 m | Map + feedback | Feedback alone | Gain |
|---|---:|---:|---:|---:|---:|
| Bellus | 17 | 1 | 0.141226 | 0.179608 | +0.038382 |
| Caliterra | 0 | 0 | 0.233245 | 0.130967 | -0.102278 |
| Waterbury | 0 | 0 | 0.073055 | 0.077117 | +0.004062 |
| Total counts and equal-region scores | 17 | 1 | 0.149175 | 0.129231 | -0.019945 |

Gain is the comparator's Brier loss minus the loss with the map, using unrounded values. The strongest of the five forecasts on average started at the seven-group Chinese mean and used the same feedback (0.095852). Only one of 180 attempts succeeded. The scores therefore give little evidence about identifying useful matches. Removing Caliterra changes the mean gain to +0.02122. Shorter delays also reverse the average, although neither passes the three-region test.

## Opening attempts

The first five calls in each sequence had no available feedback. All 15 failed. Their average gain was +0.000929, with a loss in Caliterra. Across **all 59 calls before feedback arrived**, the mean gain was -0.020597. The first five with at least one eligible decision had a mean gain of -0.002923. The timestamps describe the published sequence and do not establish when the drone took off.

- [Scores](scores.csv) cover the three sites, equal-region means and all leave-one-region-out means. The three time windows are all 60 calls, calls 1 to 5 and calls 6 to 60. The primary regime also reports all attempts before feedback. Alternative delays and uncapped history are reported over the full sequence only.
- Only the rounded mean gain is shown for the first five with feedback. Detailed overlapping windows, per-position results and narrower history bands stay private because combinations of summaries could reveal individual decisions.
- In the score table, u adds the map, h starts at 0.5, v starts at the Chinese mean, g starts at the geometry probability and p uses only the map. The history count is n. Allowing either success label for accepted fixes 75 to 125 m from the geotag did not change the primary verdict. The detailed bounds remain in controlled storage because only one accepted fix fell in this band.
- The delayed histories are simulated. The one 300 m search per photo uses a simulated prior. Success requires an accepted estimate within 100 m of a camera geotag. No surveyed image-centre or aircraft-position claim follows. All three sites were new to the forecasting model. Pretraining overlap is unknown.

## Verification

From the repository root, with Python 3.10 or newer and no study data, run

```sh
python3 -B research/unseen/verify.py
(cd research/unseen && shasum -a 256 -c SHA256SUMS)
```

This checks the [method lock](kit/LOCK.json), the [code hashes](code.json), model inputs, [stage receipts](receipts.json), [independent score receipt](crosscheck.json), paired gaps, window sizes, omissions and win criteria. A local timestamp cannot establish independent registration. The public check does not rerun the matcher.

With the original controlled run directory available as `RUN`, the first command below also compares the public CSV byte for byte with a projection of the sealed scores. The second uses pyproj to independently reconstruct all 720 history and forecast combinations and check 4,870 fields. It reads the original records locally. It prints only aggregate verification information.

```sh
python3 -B research/unseen/verify.py --run "$RUN"
python3 -B research/unseen/checks/independent/compare.py --run "$RUN"
```

## Original run code

The [kit](kit/) preserves the original acquisition, inference, matching and scoring code for the controlled project layout. Keep the photographic archive, map exports and event records outside the public tree. For the six synthetic tests only, use a full checkout with the study dependencies installed. Run the following in a shell from the repository root. The disposable directory has the depth required by the original imports.

```sh
(
  set -eu
  umask 077
  mkdir -p build
  run=$(mktemp -d "$PWD/build/test.XXXXXXXX")
  mkdir -p "$run/method/us/unseen"
  cp -R research/unseen/kit "$run/method/us/unseen/"
  python3 -B "$run/method/us/unseen/kit/test_score.py"
)
```

For full replay in the original private environment, the `kit` directory sits beside the private cache, five levels below the project root. Restore the unchanged [zsh launcher](kit/replay.sh) under its original name `replay.command`. The two [model files](model/) correspond to `build/p0/transfer/` in that environment. Running `zsh kit/replay.command verify` checks the existing sealed results. The `fresh` option rematches the original pixels into a separate private folder. Both require the recorded software, verified weights and original local cache. Fetching imagery anew may return different bytes. No source imagery, location records, raw match decisions or manuscripts are distributed here.

The protocol links the three public OpenDroneMap revisions and [USGS NAIP Plus](https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPPlus/ImageServer). Imagery credit from the service is “USGS, USDA, The National Map: Orthoimagery. March 12, 2025.” The credit date does not establish the acquisition dates.
