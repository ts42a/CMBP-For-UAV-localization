# Historical embedding models after archive recovery

**The restored archive permits the two missing comparisons. It cannot establish that a forecast had access to these labels.** The [v1 protocol](../recal_v1/PROTOCOL.md) made M2 and M3 conditional on recovering their embeddings or reproducing their scores. Both checks succeeded. M1 remains the historical primary analysis. M2 and M3 remain descriptive. Neither model changes the decision in [the chronological replay](local.md).

## Recovery and scope

The [runner](../../scripts/p2/secondary.py) verified the saved two-run R1 gate, outcome and feature files, archived split, calibrated and raw M0 and M1 probabilities, and the [P0 restoration](../p0/README.md). The regenerated embedding archive has the required SHA-256 beginning `86c15e4e`. All 70 comparable fold rows matched the historical metrics exactly. Each model has 60,696 source prediction rows with the same held-out keys and labels. The [receipt](secondary.json) includes the full embedding digest, source-only prior choices and execution times.

M2 uses the nearest-tile and window DINO embeddings with the existing auxiliary features. M3 adds distinctiveness. Both used the fixed-effects source calibration. For empirical Bayes, the [original source-only selection loop](../../experiments/recal_v1/analysis.py) fitted each embedding model in place of the texture model. For each held-out group, it used six pseudo-targets, five training groups per pseudo-target and four training groups for each internal validation fold. Only repeated calls with identical train and test indices within a model shared predictions. The flight diagnostic models remain excluded.

The historical frame order includes the disputed segment of 06 and uses future labels. Of 6,644 nonpilot photos, 2,654 went to the support pool, 60 to gaps, 727 to spatial exclusions and 3,203 to evaluation. Each photo contributes nine simulated attempts. The random comparison samples 200 support sets per positive budget and group. G5 has no positive support. All draws remain in the results. At 20 photos, 1,389 evaluation photos preceded at least one sampled label in every draw.

## Twenty support photos

Brier losses are equally weighted over the seven groups. Lower values are better. SO is the calibrated source forecast. TF estimates the target frequency with shrinkage. RI updates the intercept. RS updates the intercept and a constrained slope.

| Model | Support and weighting | SO | TF | RI | RS |
|---|---|---:|---:|---:|---:|
| M2 | Random, one unit per photo | 0.300439 | 0.144224 | 0.138956 | 0.139842 |
| M2 | First 20 by frame order | 0.300439 | 0.155187 | 0.135929 | 0.140239 |
| M2 | Random, one unit per attempt | 0.300439 | 0.142222 | 0.139946 | 0.141831 |
| M2 | Source-selected priors | 0.300439 | 0.146893 | 0.140110 | 0.140395 |
| M3 | Random, one unit per photo | 0.298666 | 0.144224 | 0.138296 | 0.138913 |
| M3 | First 20 by frame order | 0.298666 | 0.155187 | 0.137672 | 0.141099 |
| M3 | Random, one unit per attempt | 0.298666 | 0.142222 | 0.139647 | 0.141276 |
| M3 | Source-selected priors | 0.298666 | 0.146893 | 0.139471 | 0.139105 |

With random support and one unit per photo, RI minus TF was −0.005268 for M2 and −0.005928 for M3. The conditional 95% block intervals were [−0.008812, −0.001867] and [−0.008725, −0.003283]. They use 2,000 replicates with the original groups and pools held fixed. They do not estimate uncertainty over new geographic sites. The first-20 condition follows serial numbers. The one-unit-per-attempt condition also changes the strength of TF shrinkage relative to the observations.

The frequency control accounts for 96.74% of the source-to-RI reduction for M2 and 96.30% for M3. In G4 it beats both updated forecasts at this budget. The M2 contrast with frequency includes zero with unit attempt weights and in the 50-photo primary comparison. The source-selected intercept width changes only in G4 for both models.

At zero labels, the archived implementation uses pooled source prevalence for TF, consistent with the M0 definition and TF formula. Section 5 also describes all methods as reverting to SO. The code uses SO for both RI and RS. Preserving this distinction matters when reading the zero-label rows.

## Complete tables and failed fits

- [Curves](secondary_curves.csv) give each group, all seven groups, exclusion of G2 and exclusion of G5 at 0, 5, 10, 20 and 50 photos. [Contrasts](secondary_contrasts.csv) provide Brier and log-loss differences, conditional intervals and draw percentiles.
- The [final support ledger](secondary_failures.csv) records 330 nonconverged fits out of 67,312. There were 99 RI and 56 RS failures for M2, and 127 RI and 48 RS failures for M3.
- The [empirical Bayes search ledger](secondary_tuning_failures.csv) records another 215 failures among 50,400 pseudo-target fits. Both loops used the source probability on nonconvergence. The search ledger identifies the held-out group, pseudo-target, draw and prior widths.

See the [independent checks](secondary_review.md) and [reproduction instructions](reproduce.md#secondary-embedding-replay). The historical and delayed runs differ in timing, model inputs, support and eligible groups. They answer different questions.
