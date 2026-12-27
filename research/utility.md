# When could the texture ranking improve a position update?

**At 100 m, none of the three tested budgets gave texture a consistent win over geometry, largest
radius first and expected random selection.** In this [Chinese development
replay](../reports/p1/dev_navigation.md), consistency means the same wrong-fix
penalty works for all seven groups together and after each single group omission.
The answer depends on what the ranking may choose. If attempts are allocated
separately within each radius and draw, texture has a more favorable comparison
against geometry and expected random selection.

## What one wrong fix costs

Let $\lambda\ge0$ be the extra cost of a wrong accepted fix, in units of
one final position within tolerance. Skips and rejections keep the prior.
A rescue moves into tolerance, a spoil moves out. For $N$ opportunities,
utility relative to always keeping the prior is

$$
U=(\mathrm{rescues}-\mathrm{spoils}-\lambda\,\mathrm{wrong})/N.
$$

A spoil already costs one unit before this extra penalty. An accepted fix
that leaves an out-of-tolerance prior outside tolerance incurs just the extra
penalty. Wrong accepts use the same opportunity denominator as final positions.
An attempt limit does not equalize processing time. No measured mission cost
or safety standard determines $\lambda$ here.

## Fixed count in each geographic group

Each group gets the same weight. For a budget fraction $b$, every ranking
attempts $k=\lfloor bN\rfloor$ opportunities in that group. The table shows
where texture **strictly** beats all three alternatives at once. Parentheses
exclude ties. Brackets include zero. Endpoints are approximate here and exact
in the [complete table](utility.csv).

| Budget | Limit | All groups | Omissions with any winning interval | Same penalty survives every omission and full replay |
|---|---:|---:|---:|---:|
| 25% | 25 m | [0, 0.444) | 5/7 | None |
| 25% | 50 m | None | 1/7 | None |
| 25% | 100 m | None | 4/7 | None |
| 50% | 25 m | [0, 0.418) | 6/7 | None |
| 50% | 50 m | (4.621, 6.682) | 3/7 | None |
| 50% | 100 m | (11.029, 42.499) | 5/7 | None |
| 75% | 25 m | [0, 1.868) | 7/7 | [0, 0.848) |
| 75% | 50 m | (4.703, 7.764) | 5/7 | None |
| 75% | 100 m | None | 4/7 | None |

At 50% and 100 m, texture loses 5.572 percentage points in final positions
within tolerance against radius first, but saves 0.505 points in wrong accepts.
Against geometry it gains 0.441 points while adding 0.0104 points in wrong
accepts. These competing costs set the lower and upper endpoints. If the
operator can also decline every update, the upper endpoint falls to 25.531.
At 75% and 25 m, requiring improvement over keeping the prior reduces the
common upper endpoint from 0.848 to 0.817.

Weighting opportunities equally instead gives common intervals in four of nine
settings. Requiring improvement over keeping the prior leaves three, all at
25 m. The 100 m conclusion survives this change of weights.

## Fixed count within each radius and draw

The separate scenario comparison fixes nine quotas per group, one for each
radius and draw. At half budget this allows 29,484 attempts instead of 29,496.
It also removes the choice to shift effort toward larger search radii. There is
no radius-first arm under these quotas. Against geometry and expected random,
texture wins at zero extra penalty across all nine settings and every omission.
At 50% and 100 m the equal-group advantage holds for every nonnegative penalty.
Also requiring a win over keeping the prior limits the common range to
approximately [0, 18.724). Both the feasible choices and comparator set changed,
so the two designs cannot isolate a causal effect of the quotas.

## Calculation and checks

The [script](utility.py) uses [archived counts](../reports/p1/dev_curves.csv)
from 58,995 opportunities on 6,555 photos. Expected random counts equal
$k/N$ times the always-attempt counts. This follows from equal inclusion
probabilities even under the nine equal-sized strata, where
$k=9\lfloor bN/9\rfloor$. It averages over selection randomness on these
observed opportunities. There is no simulation or new fit.

The other rankings retain the [original tie breaks](../reports/p1/dev_navigation.md)
from seed 20261220. In G2, G6 and G7, geometry assigned every candidate in
each group the same score. Its selections there depend entirely on that
permutation. Only the random comparator averages over possible selections.

For every rival compute differences in net rescues and wrong accepts, averaged
per opportunity within groups and then across groups, or pooled over
opportunities. Intersect $\Delta g-\lambda\Delta w>0$ with $\lambda\ge0$
using exact fractions. In the CSV, `common` intersects the full and seven
omission intervals. `also_beat_prior` adds the separate zero-attempt option.
At 0% or 100% all rankings select the same set, so a strict win is impossible.

```sh
python3 -B research/utility.py | diff -u research/utility.csv -
python3 -B -m unittest research.test_utility
```

Tests recover all 18 [paired final differences](../reports/p1/dev_paired.csv)
and their omissions, plus the nine [random means and standard deviations](../reports/p1/dev_random.csv)
for both weightings under group quotas. This post-hoc analysis uses previously
examined development flights with simulated priors and uncertain references.
The rankings require a batch of candidates. No Swiss outcome, new policy,
population inference or online operating recommendation follows.
