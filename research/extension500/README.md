# A second matcher on 500 additional photographs

**The regional mix determined which forecast won.** Across the five regions, the learned forecast had higher average Brier loss than the constant 0.5 under both matchers. Omitting region 01 reversed both comparisons. Regions 05, 08 and 10 favoured the learned forecast for both sets of outcomes. A low forecast can reduce Brier loss when the matcher seldom succeeds. RootSIFT rejected every attempt in region 10 and made 315 of its 349 accepted fixes in region 11.

The [protocol](protocol.md) and [script digests](PREMATCH.sha256) were fixed locally before measuring RootSIFT on this extension. Earlier outcomes were known. We sampled 100 additional nonpilot photographs in each of five Chinese development regions from distinct groups, using deterministic hashes and excluding the [initial 48 photographs](../second_matcher/README.md). The five regions were chosen for convenience. All 4,500 attempts below are from the extension alone.

## Forecast performance

Each row for a region covers 900 attempts. Mean p is the mean forecast from the geographic cross-validation fold trained to predict DINOv2 success. The same probabilities are scored against both sets of outcomes. The two count columns report correct fixes among accepted fixes. A success requires an accepted position within 100 m of the recorded reference. Brier reduction is 0.25 minus the forecast's mean squared error across all attempts, including rejections. A positive reduction favours the model over the fixed probability 0.5.

| Region | Mean p | DINOv2 correct among accepted | RootSIFT correct among accepted | DINOv2 reduction | RootSIFT reduction |
|---|---:|---:|---:|---:|---:|
| 01 | 0.7464 | 317 of 349 | 28 of 28 | −0.124091 | −0.304594 |
| 05 | 0.4903 | 126 of 142 | 3 of 3 | +0.006067 | +0.006667 |
| 08 | 0.4700 | 394 of 400 | 3 of 3 | +0.021489 | +0.023619 |
| 10 | 0.3338 | 8 of 10 | 0 accepted | +0.125131 | +0.127746 |
| 11 | 0.4121 | 794 of 812 | 315 of 315 | −0.090532 | −0.000311 |
| All | 0.4905 | 1639 of 1713 | 349 of 349 | −0.012387 | −0.029375 |

The two matchers both succeeded on 311 attempts. DINOv2 alone succeeded on 1,328 and RootSIFT alone on 38. Neither succeeded on 2,823. The [full summary](summary.json) includes rejection reasons and region-specific intervals.

## Number of photographs with at least one accepted or correct fix

| Region | DINOv2 accepted | DINOv2 correct | RootSIFT accepted | RootSIFT correct |
|---|---:|---:|---:|---:|
| 01 | 51 | 42 | 6 | 6 |
| 05 | 21 | 18 | 2 | 2 |
| 08 | 53 | 51 | 2 | 2 |
| 10 | 3 | 1 | 0 | 0 |
| 11 | 99 | 99 | 70 | 70 |
| All | 227 | 211 | 80 | 80 |

## Paired estimates

Changes subtract DINOv2 from RootSIFT. The means give each region equal weight. We drew 10,000 paired bootstrap samples within regions, preserving each photograph's nine attempts and both sets of outcomes.

| Metric | Estimate | Conditional 95% interval |
|---|---:|---:|
| DINOv2 success | 36.42% | 33.64% to 39.24% |
| RootSIFT success | 7.76% | 6.44% to 9.11% |
| Change in success rate (percentage points) | −28.67 | −31.76 to −25.67 |
| DINOv2 reduction | −0.012387 | −0.022388 to −0.002473 |
| RootSIFT reduction | −0.029375 | −0.036368 to −0.022280 |
| Change in reduction | −0.016988 | −0.028366 to −0.005714 |

Intervals hold the fitted forecast and selected regions fixed. They ignore spatial dependence between photographs. A zero-width interval from an all-failure sample reflects the absence of successes to resample. The results describe a particular forecast subjected to two different matching procedures. Both retrieval and acceptance changed. This experiment cannot establish how a model trained for RootSIFT would perform or explain the Swiss result. No Swiss or reserve images were accessed.

## Sensitivity to region selection

Each row omits the indicated region and averages the other four, holding the predictions fixed.

| Region omitted | DINOv2 reduction | RootSIFT reduction | Change |
|---|---:|---:|---:|
| 01 | +0.015539 | +0.039430 | +0.023891 |
| 05 | −0.017001 | −0.038385 | −0.021384 |
| 08 | −0.020856 | −0.042623 | −0.021767 |
| 10 | −0.046767 | −0.068655 | −0.021888 |
| 11 | +0.007149 | −0.036641 | −0.043790 |

## Reproduction

The first two commands below require only Python 3.10 or newer and a checksum utility. The [table program](table.py) checks the selection exclusion digest, frozen code digests, aggregate totals, contrasts and omission means. It cannot verify individual outcomes or reproduce the interval endpoints without the controlled records.

```sh
(cd research/extension500 && shasum -a 256 -c SHA256SUMS)
python3 -B research/extension500/table.py
```

The synthetic and aggregate tests require no original imagery. The measurement environment used Python 3.14.8, NumPy 2.4.6, OpenCV Python 4.13.0.92, pyproj 3.8.0 and tifffile 2026.9.20.

```sh
python -B research/extension500/test_extension.py -v
```

Recomputing image measurements requires access to the [controlled inputs](../../DATA_STATEMENT.md). These include the UAV-VisLoc photographs and georeferenced rasters for regions 01, 05, 08, 10 and 11, the original manifests and image registry, the custodian's original stage 8 pilot file, and the quarantine DINOv2 outcomes and v4 predictions. A copy of the original stage 8 pilot keys is required at `results/stage8/pilot_v3/predictions.csv` with its recorded digest. Keep the entire controlled workspace out of the publication checkout.

From a controlled project root with the scripts in the same relative layout, choose a fresh private output directory. The first program checks inputs and seals all estimates. The second program verifies those digests before joining the archived probabilities and outcomes. Investigate any byte difference before claiming a reproduction.

```sh
umask 077
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
python -B research/extension500/match.py --private build/extension500/run
python -B research/extension500/score.py --private build/extension500/run --output build/extension500/recomputed.json
cmp research/extension500/summary.json build/extension500/recomputed.json
```
