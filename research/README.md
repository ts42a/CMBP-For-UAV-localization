# Could errors in the Swiss reference labels reverse the result?

**The fixed 0.5 forecast still wins even if every accepted fix counts as correct.**
The recorded texture and search forecasts need at least 63 successes at Yverdon
and 298 at Vufflens to tie 0.5 at the respective sites. The localizer accepted
only five and 30 fixes. Changing the distance tolerance alone cannot bridge that gap.

The [separate decision analysis](utility.md) asks when a texture ranking could
help on the Chinese development flights. It uses no Swiss scores.

This post-hoc analysis uses the [P1 scores](../reports/p1/evaluation.json) and
[P3 forecast bands](../reports/p3/calibration.csv). The [frozen study](../reports/p1/procedure.md)
counted accepted fixes within 100 m as successes. Each photo supplied nine
attempts, so attempts have equal weight within a site. The sites have equal
weight in the primary result. Positive Brier reduction favors the learned forecast.

| Site | Observed successes / attempts | Observed reduction | Upper bound with successes capped at acceptances | Successes required for a site tie, at least |
|---|---:|---:|---:|---:|
| Yverdon | 2 / 225 | −0.202895 | −0.186929 | 63 |
| Vufflens | 5 / 990 | −0.216717 | −0.194269 | 298 |

The bounds even allow successes on different attempts, with no more than five
or 30 in total at the respective sites. This gives an equal-site upper bound
of **−0.190599**. A tie remains impossible under any mixture of these two sites
at those caps. The last column gives necessary total counts for each site
separately. Reaching them would not guarantee a tie or imply an operating rule.

## Where did the loss come from?

**90.44% of the excess loss remains if every forecast is replaced by its own
site's mean.** Average predicted success was 65.96% at Yverdon and 67.01% at
Vufflens. Observed success was 0.89% and 0.51%, respectively. Varying forecasts
between attempts added the remaining 9.56% of the excess.

| Site | Excess at site mean | Additional loss from variation | Total excess over 0.5 |
|---|---:|---:|---:|
| Yverdon | 0.182244 | 0.020651 | 0.202895 |
| Vufflens | 0.197261 | 0.019456 | 0.216717 |
| Equal sites | 0.189752 | 0.020054 | 0.209806 |

This table reverses the reduction sign so positive values mean **more loss**.
For mean probability $m$ and observed rate $r$, the first term is
$(m-r)^2-(0.5-r)^2$. Subtract it from the total excess to get the second term,
$\mathrm{Var}(p)-2\mathrm{Cov}(p,y)$, using the attempt count as divisor.
All seven successes fell in bands whose upper limits were below their site's
mean, so covariance was negative at both sites. The shares use the ratio of
equal-site averages before rounding. The [independent calculation](independent.md)
checked sensitivity to rounding. This retrospective comparison needs a complete
batch and cannot identify why the forecasts failed or validate a live correction.

## How the bounds work

**Changing labels.** For forecast $p$ and binary outcome $y$ shared by both
forecasts, the paired reduction is $1/4-p^2+y(2p-1)$. Hold the forecasts and
weights fixed. Let $D$ be observed reduction over $N$ attempts. For each band
write $n,s,l,m,h$ for size, successes, minimum, mean and maximum probability.
The sum of reductions if all labels were zero is at most
$ND-\sum_b s_b(2l_b-1)$. This subtracts a lower bound on the original
successes' contribution.

For exactly $k$ hypothetical successes, assigning them to the $k$ largest
probabilities maximizes reduction because $2p-1$ increases with $p$. Fill bands
from highest to lowest. For $j$ successes in a band, their summed probability
cannot exceed either $jh$ or $nm-(n-j)l$. Add
$2\min\{jh,nm-(n-j)l\}-j$ for that band, then divide the total by $N$.
Scanning all counts gives upper bounds of −0.003003 through 62 successes at
Yverdon and −0.000222 through 297 at Vufflens. Separate inequalities may be
loose when combined.

**Changing the mix of attempts.** Keep the observed labels and relative weights
within each band. The mean squared error in a band is at least its squared mean
error $(m-s/n)^2$. Even the least restrictive band gives a reduction bound
of −0.023733 at Yverdon and −0.030416 at Vufflens. Any nonnegative reweighting
of whole bands with weights summing to one preserves the direction. This is
a separate check. It does not combine arbitrary relabeling and reweighting.

## Did the forecast rank successes better than a constant?

On the recorded attempts, the area under the ROC curve (AUROC) is the fraction
of success–failure pairs in which the success receives a higher score, with
half credit for ties. A constant scores 0.5. Even granting every success a higher
score than every failure in its own band, AUROC stays below 0.5 at both sites.

| Site | Possible wins / success–failure pairs | With one hypothetical extra success in the highest band |
|---|---:|---:|
| Yverdon | 134–222 / 446 | 312–444 / 666 |
| Vufflens | 1,180–2,161 / 4,925 | 1,967–3,145 / 5,904 |

Each success beats all failures in lower bands. For the upper bound, also
count every failure in its own band. Both extremes
are sharp given **only** band counts and strict ordering between bands.
The bounds ignore any further constraints on order from exact scores.

The last column changes one failure per site. Both intervals then include 0.5.
The aggregates do not show whether a wrong accepted fix was in the highest
band. This hypothetical change may require a different acceptance decision.
Neither [recorded uncertainty allowance](../reports/p1/evaluation.md) changed
any labels.

## Reproduce from the repository root

```sh
python3 -B research/robustness.py | diff -u research/results.json -
python3 -B -m unittest research.test_robustness
```

The [script](robustness.py) uses the Python standard library and records both
input digests in [results.json](results.json). It computes with rational numbers,
allows ±10⁻¹⁰ for each published probability summary and site reduction, rejects
overlapping band ranges after this allowance, and rounds reduction bounds
upward to six decimal places. The tests enumerate every binary labeling of a
six-attempt example including tied scores and compare with direct scoring.

These are finite-sample inequalities. Attempts share photos, and two selected
surveys cannot support population inference. No private records, new matches,
model fits or policy choices enter the analysis. Reference errors that change
inputs, forecasts or the roster are outside its scope. The results do not
isolate the role of texture or validate either forecast for navigation.
