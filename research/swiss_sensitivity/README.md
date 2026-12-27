# Swiss uncertainty within the two observed surveys

**A fixed probability of 0.5 had lower mean Brier loss on each of the 135 photographs.** Each photograph contributes nine paired attempts. Two successes at Yverdon came from one photograph and five at Vufflens from one other photograph. These observations concern the recorded images. The two selected surveys cannot establish uncertainty across new sites.

## Paired results

The [original procedure](../../reports/p1/procedure.md) fixed the population, outcome and comparison. Its [scores](../../reports/p1/evaluation.md) are unchanged. The columns headed 95% show a post hoc sensitivity analysis conditional on these two surveys.

| Survey | Photos | Model Brier loss | 95% range for loss | Reduction | 95% range for reduction |
|---|---:|---:|---:|---:|---:|
| Yverdon | 25 | 0.452895 | 0.442400 to 0.462319 | −0.202895 | −0.212319 to −0.192400 |
| Vufflens | 110 | 0.466717 | 0.462652 to 0.470464 | −0.216717 | −0.220464 to −0.212652 |
| Equal site weights | 135 | 0.459806 | 0.454211 to 0.464974 | −0.209806 | −0.214974 to −0.204211 |

Reduction equals the constant forecast's Brier loss of 0.25 minus the learned forecast's loss. A negative value favours the constant. Both forecasts use the same outcomes. The constant incurs 0.25 for either binary outcome, so subtracting the sampled model losses from 0.25 reverses the order of their percentiles.

The error bars cover the central 95% of 10,000 paired photograph bootstrap replicates. Each replicate resamples 25 Yverdon photographs and 110 Vufflens photographs with replacement within each survey. Each selected photograph keeps all nine priors together. The analysis averages losses over attempts within a photograph, then over photographs in a survey. Each replicate gives the two survey means equal weight. Its overall endpoints come from the paired replicate means. The procedure assumes photographs within each survey are exchangeable and ignores possible spatial dependence. The intervals can understate uncertainty. They do not cover variation across sites, reference errors, model refitting or new prior draws.

The [frozen label checks](../../reports/p1/evaluation.json) vary the distance allowance separately. No binary label changed at 5 or 10 m. The post hoc bootstrap uses only the sealed forecasts and decisions. It leaves the original tests, matching and evaluation sites closed.

## Sensitivity to photograph weights

The minimum nine-attempt loss was 0.377015 at Yverdon and 0.385330 at Vufflens. A weighted average cannot be smaller than its minimum when the weights are nonnegative and sum to one. Even assigning all the weight within each site to its lowest-loss photograph would give equal-site loss 0.381172. Omitting a single photograph at a time gave equal-site losses from 0.459008 to 0.461387. These finite-sample checks require no assumption that neighbouring photographs are independent. They keep the nine attempts in every included photograph intact.

## Public checks

Use Python 3.10 or newer from the repository root. The first two commands need only the standard library. The audit verifies the [aggregate record](summary.json) against the pinned evaluation, checks the score identities, reconstructs the one-photo omission limits and verifies the reported bounds. These checks cannot regenerate the bootstrap distribution without private observations.

```sh
python3 -B research/swiss_sensitivity/audit.py
python3 -B research/swiss_sensitivity/test_swiss.py
(cd research/swiss_sensitivity && shasum -a 256 -c SHA256SUMS)
```

With the [study dependencies](../../requirements-p3.txt), render the manuscript figure from the public aggregate record. Choose a new output path. The original used Matplotlib 3.11.0 and Pillow 12.2.0 with DejaVu Sans. Font rendering may vary by platform.

```sh
python3 -B research/swiss_sensitivity/plot.py swiss.png
```

## Controlled verification

Only a custodian with the original sealed workspace can repeat the numerical calculation. Set `STUDY` to that workspace. Use the study interpreter with NumPy 2.4.6. The command checks the stored digests of the execution record, original input lock, map receipt, procedure, two rosters, forecasts, fixes and adjudication ledger. It checks the attempt keys and labels and compares the entire recomputed summary with the release. It does not read imagery, invoke a matcher, write private rows or report photograph identifiers.

```sh
python3 -B research/swiss_sensitivity/audit.py --controlled "$STUDY"
```

For deterministic replay, photographs enter each site in order of first appearance in the adjudication ledger. A single NumPy `default_rng(20261227)` draws an integer index array of shape (10000, 25) for Yverdon followed by (10000, 110) for Vufflens. The 2.5th and 97.5th percentiles use linear interpolation. All results in the table were rounded directly from the aggregate record.
