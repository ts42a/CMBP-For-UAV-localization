# Integrated review of P2

**Pass for a retrospective benchmark audit of items 11–16.** Retain A0 as the operating benchmark. The evidence does not support adopting a new crop policy, making a causal height claim or recommending local recalibration in flight. I checked the [summary](README.md) against both revision checklists, the [crop](../crop_policy_v1/PROTOCOL.md) and [calibration](../recal_v1/PROTOCOL.md) protocols with amendments, the [new controls](design.md) and the [recorded-clock plan](local_plan.md).

| Items | Evidence checked | Scope of the result |
|---|---|---|
| 11–13 | [Local updates](local.md), [terrain](terrain.md) and [historical embeddings](secondary.md) | Three groups supplied 2,545 later photos and 22,905 opportunities. At 20 single observations the texture advantage over geometry reversed with earlier sources. Of these photos, 155 had intersecting map tiles and 2,340 cleared the wider screen. Delivery was simulated and actual camera footprints remain unknown. The recovered embedding comparisons use the superseded split and leave the historical primary decision unchanged. |
| 14–15 | [Metric replay](metric.md) and [height sensitivity](verification.md) | All 959 photos contributed nine attempts, including the 580 photos in 11. In 11, A2 minus A1 fell from +16.02 points to +8.98 with a metric fit and +8.81 with equal-area retrieval and verification. The enlarged control gave +3.83 points. Registration remains unresolved in 10. No surveyed camera reference or controlled height comparison was available. |
| 16 | [Operating audit](operating.md) and [fallback tables](operating_tables.md) | Across the original five regions each policy used 19,125 attempts. In 06 the wrong-accept upper bound of +8.39 points exceeds the +1 point limit despite fewer errors beyond 500 m. The post-quarantine result cannot reopen that test. In 04 A2 equals A0 by construction. In 11 noninferiority on correct accepts leaves superiority unestablished. |

## Verification performed

I reran the read-only operating, prior-height and historical secondary checks in the [reproduction guide](reproduce.md) and [operating review](verification.md), without fitting models. The [local and terrain review](verification_terrain.md) and [embedding review](secondary_review.md) document the independent solver checks. I also compared the published local and secondary Brier tables with their saved aggregates.

I checked the [metric receipt](metric_audit.json) against the [independent geometry review](geometry_review.md) and its regional file digests. From 259,551 scored single-size rows I checked acceptance, classifications and prior fallback, reconstructed banks including both height overrides in 11, and reconciled counts and final-error tails for 123 summaries and all 178 paired comparisons. The original and metric retrieval lists differed on 6,110 of 8,631 attempts, including 2,742 membership changes. This calculation relies on saved fits.

The local full-suite log at `build/p2/tests.log` records 618 passes with no skips, including the real-weights test. I separately reran the six synthetic scoring tests and P2 Ruff checks. All passed. No reserved data were opened. This review precedes the final package checksum check.
