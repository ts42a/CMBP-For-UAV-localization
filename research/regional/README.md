# How much does the regional mix matter?

In the [500-photo comparison](../extension500/README.md), changing the weights of two regions reverses the average result for both matchers, even when all five regions remain in the comparison. All probabilities, labels and image selections stay fixed. The original equal-region averages remain the reported results.

## Separating the regional mean from variation between attempts

The model beat a constant probability of 0.5 in regions 05, 08 and 10 with both matchers. A different question is whether varying the probability between attempts improved on assigning each attempt the **mean prediction in its own region**. That helped DINOv2 scores in 01 and 08 and RootSIFT scores in none of the five regions.

| Comparison with equal geographic weights | Gain from regional mean | Extra gain from variation | Total Brier reduction |
|---|---:|---:|---:|
| Full Chinese development analysis, seven groups | −0.01028 | −0.00140 | −0.01169 |
| Additional 500 photos, five regions, DINOv2 | −0.01262 | +0.00023 | −0.01239 |
| Same 500 photos, RootSIFT | −0.01923 | −0.01015 | −0.02937 |
| Swiss transfer, two surveys, DINOv2 | −0.18975 | −0.02005 | −0.20981 |

Positive values mean lower loss. Entries are rounded separately. The five-region comparison uses 4,500 paired attempts drawn from the 58,995 Chinese development attempts. These samples overlap. The original 48-photo comparison is excluded from the 500. The Swiss analysis uses 1,215 attempts and only DINOv2. The [Swiss sensitivity report](../README.md) uses the opposite sign when reporting excess loss.

For a geographic unit, let *p* denote the forecast, *m* its mean, *y* the binary outcome and *r* its mean. A fixed probability *c* incurs average squared error L(*c*) = *r*(1 − *r*) + (*c* − *r*)². Inserting L(*m*) between the two losses gives the following identity.

- The gain from the mean forecast equals L(0.5) − L(*m*) = (0.5 − *r*)² − (*m* − *r*)².
- The gain from variation equals L(*m*) − L(*p*) = 2 Cov(*p*, *y*) − Var(*p*), using the attempt count as the divisor.
- Their sum equals 0.25 − L(*p*). We average these components equally across geographic units within each row.

In region 10, RootSIFT rejected every attempt. The model assigned mean probability 0.3338. The gain of +0.13856 from this lower mean outweighed the −0.01082 contribution of variation. A score can improve without a single successful fix. In contrast, in region 08 the DINOv2 gain of +0.02149 came mostly from variation (+0.01866).

This post hoc identity uses a complete batch of forecasts. It cannot establish that a regional mean would be available before an attempt. The variation term includes the spread of forecasts as well as their association with outcomes. It does not measure ranking alone.

## Minimum change of weights

Let *d* be the equal-weight mean of the regional Brier reductions and let *a* and *b* be their minimum and maximum. Moving an amount *t* of total weight changes the mean by at most *t*(*b* − *a*). Here *t* is half the sum of absolute changes in weights, the total variation distance. Each unit of weight removed costs at least *a* and each unit added contributes at most *b*. Moving weight from the minimum to the maximum attains the bound. When *d* < 0 and the region at the minimum has enough weight, the least move to a tie is −*d*/(*b* − *a*).

| Five-region comparison | Minimum weight moved to tie | Tie weight of 01 if the other four share equally | Reduction after moving 7 percentage points from 01 to 10 |
|---|---:|---:|---:|
| DINOv2 | 4.9703 percentage points | 11.1286% | +0.00506 |
| RootSIFT | 6.7944 percentage points | 11.4615% | +0.00089 |

Region 01 has the smallest reduction and 10 the largest for both matchers. Both start at 20%. The greater of the two thresholds therefore gives the least transfer that makes both reductions nonnegative. A move of seven percentage points leaves weights of 13%, 20%, 20%, 27% and 20% for regions 01, 05, 08, 10 and 11. Both comparisons then favour the model.

The middle column uses a different constraint. If region 01 has share *w* and the other four have equal shares, the reduction equals *wa* + (1 − *w*)*h*, where *h* is the average without 01. The tie occurs at *w* = *h*/(*h* − *a*).

In the full seven-group analysis the least move to a tie transfers 5.3816 percentage points from G1 to G5. G1 includes regions 01 and 02. In Switzerland, both site reductions are negative, so no mixture of those sites can tie.

These are deterministic sensitivity calculations on observed outcomes. We selected the weight changes after seeing the scores. They do not estimate uncertainty across new sites, prescribe deployment weights or account for sampling variation. See the [conditional photograph intervals](../extension500/README.md) for a separate assessment with region weights held fixed.

## Reproduce the calculations

Use Python 3.10 or later from the repository root. No images or individual observations are required. The audit checks four published input digests and computes with rational numbers from all available decimal places. The [result file](results.json) rounds to ten decimal places. The original group scores and Swiss forecast band means were themselves rounded for release.

```sh
python3 -B research/regional/audit.py | cmp - research/regional/results.json
python3 -B research/regional/test_regional.py
(cd research/regional && shasum -a 256 -c SHA256SUMS)
```

A separate controlled calculation scored the individual forecasts and a regional mean directly. It solved the weight problem by linear programming for each comparison and jointly for the two matchers. All 78 numeric checks agreed within 1.3 × 10⁻¹⁰. Individual records remain in controlled storage.
