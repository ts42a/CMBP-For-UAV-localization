# Independent numerical review

A separate review agent recomputed both analyses from the public aggregates
without importing the analysis scripts. The calculations agreed with the
[Swiss results](results.json) and all 648 intervals in the
[development table](utility.csv).

## Swiss forecasts

Under the [P1 procedure](../reports/p1/procedure.md), a rejection cannot be a
success. Even if every accepted fix succeeds, the success rate is at most
5/225 at Yverdon and 30/990 at Vufflens. The [forecast bands](../reports/p3/calibration.csv)
give mean probabilities of about 0.660 and 0.670. Each mean exceeds its
site's maximum success rate by more than 0.5. Squaring that gap gives a lower
bound on mean squared error. This alone bounds the reduction relative to 0.5
by **−0.156259** and **−0.159287**, respectively, rounded upward.

For the tighter check, I bounded the all-failure contrast by removing the
minimum contribution of observed successes from the [site contrasts](../reports/p1/evaluation.json).
With the stated rounding allowance, I started each band at its lower score
bound and concentrated the available probability mass up to the upper bound
one entry at a time. Sorting these extreme scores gives conservative sums for
every possible number of successes. The first counts that could escape a
negative bound were 63 and 298. The equal-site upper bound at the acceptance
caps was **−0.190599**. I also checked each band's squared mean error and
recovered both sets of AUROC limits by placing successes at the lowest and
highest ranks within each band and computing the rank sum statistic.

A second reviewer calculated the loss at each site's mean score from the
two outcome counts. The equal-site excess over 0.25 split into 0.189752471
from the mean and 0.020053537 from variation within sites. Perturbing
each probability mean and reported score contrast independently by up to
10⁻¹⁰ changed the 90.441867% mean component by less than 0.00000011 percentage
points. All seven successes were in bands below their site's mean score.

## Development replay

I reconstructed gains from the [final and prior rates](../reports/p1/dev_curves.csv)
and wrong fixes from acceptance counts and precision. These agreed with the
reported rescues minus spoils and wrong-fix totals. For expected random selection I
mixed the always-attempt and prior-only outcomes using the attempted fraction
in each group, which is also the inclusion probability under equal-sized
radius and draw strata.

I evaluated each policy's final success rate minus the penalty times its
wrong accepts per opportunity. Subtracting the same prior rate from every
policy leaves their order unchanged. Using exact fractions, I checked zero,
all nonnegative pairwise crossings, a midpoint between adjacent crossings
and a point beyond the last crossing. Linear utilities cannot switch order
elsewhere. This gave 13,680 checks across the full replay, each group omission
and their common intervals. For example, at half budget and 100 m with equal
group weights and one quota per group, omitting G3 requires a penalty above
the crossing with radius first (about 12.472) and below the crossing with
geometry (about 6.617). No penalty meets both conditions.

These are post-hoc checks of aggregate arithmetic on the same machine.
They assume the published cohorts and forecasts correspond. I used no
individual observations or reserve data. The checks cannot establish reference
accuracy, performance on new flights or a suitable cost for a wrong fix.
