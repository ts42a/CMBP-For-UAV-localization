# Does the forecast lose with a second matcher?

**In this sample, the same map and search forecast had higher average Brier loss than the fixed probability 0.5 with both matchers.** The average hides a regional exception. In region 05 the forecast had a small advantage over 0.5 with each matcher. These are retrospective development results on 48 photographs from three selected Chinese regions. No Swiss data were used.

We reran image matching with RootSIFT on the same 432 search attempts as the archived DINOv2 comparison. [RootSIFT](https://doi.org/10.1109/CVPR.2012.6248018) uses local image features and a geometric fit. It does its own search within the allowed map tiles and receives no learned candidate rankings. We held the M1 texture and search probabilities fixed across the two outcome sets. Those probabilities came from geographic cross-validation for DINOv2. Applying them unchanged to RootSIFT tests sensitivity to the definition of the target event. A separately trained RootSIFT forecast could behave differently.

The [supplementary comparison](../extension500/README.md) uses a separate set of 500 additional development photographs. The results below cover only the original 48 photographs.

## Results

A correct accept requires a fix within 100 m of the recorded reference. Each region contributes 16 nonpilot photographs with nine priors each. The comparison gives each region equal weight.

| Region | DINOv2 correct / accepted | RootSIFT correct / accepted | DINOv2 Brier reduction | RootSIFT Brier reduction |
|---|---:|---:|---:|---:|
| 01 | 30 / 34 | 0 / 0 | −0.200951 | −0.305031 |
| 05 | 16 / 16 | 0 / 0 | +0.012866 | +0.010645 |
| 11 | 125 / 126 | 36 / 36 | −0.048160 | −0.010070 |
| All three | 171 / 176 | 36 / 36 | −0.078748 | −0.101485 |

The first two columns report counts. Precision is undefined where the matcher never accepted. The Brier reduction is 0.25 minus the forecast's mean squared error across **all attempts**, including rejections. Positive values favour the forecast.

| Quantity | Estimate | 95% interval |
|---|---:|---:|
| DINOv2 correct accepts per attempt | 39.58% | 31.02% to 48.61% |
| RootSIFT correct accepts per attempt | 8.33% | 4.40% to 12.50% |
| RootSIFT minus DINOv2 success rate | −31.25 percentage points | −40.74 to −22.45 points |
| DINOv2 Brier reduction | −0.078748 | −0.114467 to −0.041200 |
| RootSIFT Brier reduction | −0.101485 | −0.131447 to −0.075383 |
| RootSIFT minus DINOv2 reduction | −0.022737 | −0.073548 to +0.018491 |

RootSIFT rejected 396 attempts, including all attempts in regions 01 and 05. Its 36 correct accepts were also correct with DINOv2. DINOv2 alone succeeded on another 135 attempts, and neither succeeded on 261. The very different acceptance rates limit comparisons of accuracy conditional on acceptance. Both the search algorithm and the acceptance rule changed.

The intervals use 10,000 paired photograph bootstrap samples within regions. They condition on the three chosen regions and omit spatial dependence between photographs. A zero-width bootstrap interval in a region with zero observed successes reflects the limits of resampling the observed sample. It does not establish a true rate of zero. The interval for the change in Brier reduction spans zero. These findings do not identify the cause of the Swiss result or establish performance across localizers.

## Reproduction

The [protocol](protocol.md) fixes the regional sample, prior draws, matching rule and intervals. It was written before measuring this additional algorithm. Historical data were already known. The [summary](summary.json) contains aggregate results and checksums of the sealed inputs. The tests run without any source imagery.

Run `python3 -B research/second_matcher/table.py` from the repository root to reconstruct Table 6 as CSV using the Python standard library. The script checks the combined counts and equal-region means before rounding. Mean p is the average probability from the fixed DINOv2 forecast. Δ is the Brier reduction for the indicated matcher. The intervals in the summary require the paired records to recompute.

From the repository root with Python 3.14.8, NumPy 2.4.6, OpenCV Python 4.13.0.92, pyproj 3.8.0 and tifffile 2026.9.20, run

```sh
(cd research/second_matcher && shasum -a 256 -c SHA256SUMS)
python -B research/second_matcher/test_second_matcher.py -v
```

Recomputing the measurements requires an authorised study workspace. The inputs are the UAV-VisLoc images and georeferenced satellite maps for regions 01, 05 and 11, the local manifest and satellite metadata, the original 100% Mac image digest registry, and the frozen quarantine outcomes and v4 forecasts. The original files must match their recorded hashes. Use the controlled stage 8 pilot keys at `results/stage8/pilot_v3/predictions.csv` for exclusions. The publication checkout omits this file. Follow the [data statement](../../DATA_STATEMENT.md) and keep the private work directory out of version control.

```sh
umask 077
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1
python -B research/second_matcher/match.py --private build/second/private
python -B research/second_matcher/score.py --private build/second/private --output build/second/recomputed.json
cmp research/second_matcher/summary.json build/second/recomputed.json
```

Run in a fresh output directory. The matcher verifies the image and map records and writes its private estimates before the scorer reads archived outcomes or forecasts. The scorer verifies the private digests, ordered keys, historical priors, tile counts, group, pilot exclusions, reference labels and distances. Empty windows count as failures. The public JSON omits all image names, positions, descriptor arrays and individual predictions. The JSON comparison is intentionally strict and includes software versions. A different OpenCV build or hardware may change matches. Investigate any difference before claiming a reproduction.
