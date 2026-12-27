# P2 decisions on localization and local calibration

21 December 2026 UTC

**Keep A0 as the operating benchmark. Withhold recommendations for the smaller crop, the height rule and local recalibration.** The measured gains depend on which errors count, which training flights are available and which map geometry is used. The analysis below records what a revision can retain.

The [crop protocol](../crop_policy_v1/PROTOCOL.md) and [calibration protocol](../recal_v1/PROTOCOL.md) govern the historical decisions. These results use previously examined Chinese development data. The [additional controls](design.md) address questions raised after those results were known. Quarantine follows [P0](../p0/README.md). Both [Swiss sites](../p1/README.md) were already evaluated once with zero local labels. P2 makes no additional test of either site.

## Which claims survive?

| Revision item | Evidence and disposition |
|---|---|
| 11. Timing and label cost | [Local labels](local.md) tested the earliest 0, 5, 10, 20 and 50 photos. Only three groups had a later flight. The recorded clock and assumed 60 s delivery support a retrospective simulation. Omit any claim of measured online performance. |
| 12. Shared terrain | [Terrain overlap](terrain.md) checks each pooled group, including cross-region distances and geographic intersections of the actual map windows. Among 2,545 later photos, 155 shared map coverage and 2,340 passed the wider separation screen. True camera footprints remain unknown. Withhold claims about unseen terrain. |
| 13. Calibration benefit | [Matched fits and decisions](local.md) compare identical label budgets, priors, weights, optimizers and fallback rules. At 20 single simulated labels, texture beat geometry on Brier loss with the P1 development sources. Restricting sources to previously recorded flights reversed that result. A fixed-budget ranking was unchanged. The [two additional historical models](secondary.md) use the superseded split. |
| 14. Physical geometry | [Metric controls](metric.md) compare pixel and metre fits, matched residual rules, equal-area and enlarged squares, and a new retrieval and verification pass. The map reference check was inconclusive in 10. All three regions lack surveyed Chinese controls. Keep the experiment as a sensitivity to the coordinate system and image sampling. |
| 15. Image detail and height | [Image controls](metric.md) change detail at fixed dimensions and isolate the residual threshold. [Height checks](operating.md#what-the-metadata-measure) reproduce the −2.4 m estimate. Its physical cause is unresolved. Use “metadata proxy” and omit causal height and camera-footprint claims. |
| 16. Operating comparison | [Operating points](operating.md) and [complete tables](operating_tables.md) compare A0, A1 and A2. The original wrong-fix bound in 06 failed. A2 and A0 are identical in 04. In 11, A2 met the correct-accept noninferiority rule but had five fewer correct accepts and 12 more wrong accepts than A0. |

## How to interpret the decisions

- **Report frequency and severity together.** Of 3,006 original attempts in 06, the smaller A1 bank raised correct accepts from 336 to 1,321 and wrong accepts from 122 to 236. Errors over 500 m fell from 26 to seven. The 98% upper bound for the increase in wrong accepts was 8.39 percentage points, above the allowed one point. Precision was 84.84%, below the 95% goal. The quarantine sensitivity at 100 m improved, but at 25 m A1 still produced 334 wrong accepts against 139 for A0. The frozen decision stands.
- **Count the baseline gain.** A local frequency estimate accounted for 94.75% of the original 20-photo Brier reduction. In every historical 20-photo draw, 1,389 of 3,203 evaluation photos predated a sampled support label. The delayed replay uses a new chronological roster. Its one-label condition represents one simulated observation per photo. The nine-label condition repeats the same underlying image.
- **Compare the same policies under each geometry.** In 11, the A2 advantage over A1 fell from 16.02 percentage points in the archive to 8.98 with a metric fit on the same matches and 8.81 with equal-area retrieval and verification. The new enlarged square gave 3.83 points. The earlier 2.85-point control also changed tolerance. None of these contrasts identifies height as the cause. [Using terrain at the simulated prior](verification.md#a2-with-terrain-at-each-simulated-prior) changed 122 crop choices in 06 and 71 after quarantine.
- **Keep decisions tied to their populations.** The original operating audit has 19,125 attempts per policy across five regions. The metric replay uses 8,631 attempts across three regions. The later-flight forecast has 22,905 opportunities. These populations overlap. The 100 m tolerance is a benchmark and has no established mission safety interpretation. A different threshold or a recommendation for deployment would require separate development and independent evaluation.

## Verification and reproduction

See the [integrated review](integration_review.md) and independent checks of [local labels and spatial overlap](verification_terrain.md), [historical embedding updates](secondary_review.md), [geometry](geometry_review.md) and [operating decisions](verification.md). The [reproduction guide](reproduce.md) distinguishes verification from rerunning the image matcher. [SHA256SUMS](SHA256SUMS) covers the P2 reports, code and tests, both historical protocols and the P1 manifest. Source imagery and individual experimental records stay in the local SSD workspace.
