# Frozen paper replay on 26 December 2026

The [aggregate record](summary.json) covers the completed P0–P3 replay of frozen evidence at revision `3c8995a`. It excludes the separate raw-image remeasurement and any additional matcher. The local audit verified all 45 command receipts and log digests. The recorded suites passed 623 study tests and six scorer tests. The replay compared 180 artifacts with the archive. Of these, 168 were byte-identical. The other twelve matched the original comparison rules for changes in timing, file locations and provenance.

## What the replay recovered

- **Swiss transfer**. With equal site weights, Brier loss was 0.459806 for the learned forecast and 0.250000 for the fixed 0.5 forecast. The [scores](../../reports/p1/evaluation.json) came from the same sealed forecasts and fixes. The loss reduction was −0.202895 in Yverdon and −0.216717 in Vufflens. Two selected sites with nine attempts per photograph do not support a population confidence interval. The site differences describe these surveys only.
- **Development**. The [group estimates](../../reports/p3/cohorts.reliability.csv) cover all 58,995 scored attempts after the exclusions. For the calibrated texture model, pointwise 95% percentile intervals condition on the fitted model and flights. Each of 2,000 bootstrap draws resampled 1 km blocks within regions, keeping all nine attempts from each photo together. In G7 the success rate was 89.00% with a 95% interval of 86.24% to 91.62%. G5 had only one block with successes. Its estimate is especially uncertain. The [method](../../reports/p3/cohorts.md) describes the assumptions.
- **Half-budget policy**. At 100 m the texture policy gained 0.44 percentage points over geometry in final positions within tolerance, averaging the seven groups equally. Omitting one group at a time gave −0.38 to +1.15 points. That range is an influence check. The one-sided 95% Student t upper limit on extra wrong fixes was 0.31 points per attempted opportunity. Shared training sets and seven groups limit this [retrospective screen](../../reports/p1/dev_navigation.md).
- **Crop comparison**. In the original region 06 analysis, A1 minus A0 increased correct accepts by 32.77 percentage points with a 96% interval of 19.69 to 45.51 points. The one-sided 98% upper bound for the increase in wrong accepts was 8.39 points. The later exclusions give a separate sensitivity analysis. The [operating report](../../reports/p2/operating.md) explains the block comparison and its decision rules.

JSON rates and deltas are fractions. Swiss point contrasts subtract the learned loss from the constant loss. Counts sum across sites. The equal-site score averages site means.

## Verify the records

From the repository root, Python 3.10 or newer needs only the standard library.

```sh
python3 -B research/replay/audit.py
python3 -B -m unittest research.replay.test_audit
(cd research/replay && shasum -a 256 -c SHA256SUMS)
```

The new comparison registry differs from the [prior registry](../../reports/p3/reproduction.csv) only in twelve fresh digests. The compact record numbers data rows from one, excluding the header. The verifier reconstructs all 180 rows, checks the new registry digest, checks the aggregate input hashes, extracts the reported intervals and recomputes the policy effect and wrong-fix upper limit from the group scores. It cannot independently rerun the private matching or resampling from these released summaries.

A custodian with the exact completed run can add `--from-run "$RUN"` to the first command to check the job logs and export the same JSON to standard output. The script reads receipts and public summaries. No raw imagery, predictions, positions or private logs are copied into this release. The recorded checksums establish consistency with the recorded artifacts, without third-party custody or an independent field replication.
