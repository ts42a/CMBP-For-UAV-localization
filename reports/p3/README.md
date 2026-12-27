# P3 study record

**Forecasting UAV visual localization success before seeing the query image**  
21 December 2026 · Local research revision · [Article source](../../paper/p3/article.txt) · [Rebuild guide](reproduce.md)

The frozen transfer test produced seven accepted fixes within 100 m in 1,215 attempts. The map and search forecast had higher Brier loss than a fixed probability of 0.5 at both surveys. The equal-site losses were 0.459806 and 0.250000. The two sites do not identify the cause of failure. Neither probability is suitable as a validated estimate for flight. Retain A0 as the historical benchmark and withhold this forecast for scheduling.

## Revision checklist

| Item | Evidence and scope |
|---|---|
| 17. Contribution | [Six comparisons](comparison.csv) distinguish pre-query inputs, reference quality, geographic separation, local labels and endpoints. [Source notes](literature.md) explain why a supplied true tile or an observed query would change the task. The study tests a frozen forecast against a constant in Switzerland. Only development data support a matched texture and geometry comparison. |
| 18. Denominators | The [cohort audit](cohorts.md) traces all 6,774 local photos, pilot exclusions, quarantine, overlapping adaptation and crop subsets. The [radius](cohorts.radius.csv) and [crop](cohorts.coverage.csv) tables keep all 8,014 original outside-radius attempts and 2,347 successes. For flight 06 the single 1.33 size scored 1,300/3,006 (43.2%) and the two-size A1 policy 1,321/3,006 (43.9%). |
| 19. Article | Five [editable tables](tables.json), six figures and six equations separate the two Swiss sites from the seven development groups. The [examples](cases.md) compare a correct and a wrong accepted fix. In G7 the window embedding terms contributed −2.860 of the mean −3.445 raw log odds in the historical model. See the [decomposition](cohorts.g7.csv) and [conditional intervals](cohorts.reliability.csv). |
| 20. Reconstruction | In a fresh environment, [45 commands](reproduction.json) recovered missing inputs and predictions, refit development models and rescored the sealed Swiss ledgers. Of [180 comparisons](reproduction.csv), 168 matched byte for byte. The remaining 12 involved timings, paths, run metadata or their propagated hashes. The [clean replay](reproduction.md) explains the checks. The [custody record](custody.md) separates detailed evidence from the aggregate supplement. |

## Scope and review

The [Swiss input decision](../p0_next/protocol.md) includes the pre-outcome grid amendment. The [one-use procedure](../p1/procedure.md), [execution seal](../../configs/p1_execution.json) and [evaluation](../p1/evaluation.json) remain authoritative. P3 reopened no site, called no Swiss inference worker, and used no Swiss labels to change a model. Its reliability plots summarize completed forecasts after scoring. The [development audit](../p0/README.md) and [P2 diagnostics](../p2/README.md) retain their original limitations. No new threshold or mission claim was adopted.

The project-wide test run passed 631 tests including eight additional publication tests. Six independent scorer tests also passed. The earlier clean replay ran 623 tests before the publication tests were added. These totals overlap. The [independent reviewer](independent.md) checked the corrected article and rebuilt the navigation and crop counts separately. Code and review agents worked on the same computer. None of these checks supplies independent survey truth or human verification.

The author confirmed the contact details. The [declaration record](../../paper/p3/declarations.json) distinguishes documented direction of the project from verification of the analyses. Funding, competing interests, further human contributions and final author approval are still pending. The author must review the final text and supporting evidence before submission. The supplement includes the named manuscript source and is unsuitable for anonymous review.

## Access

[Source attribution](literature.md) and the [data statement](../../DATA_STATEMENT.md) govern reuse. Original code and documentation are under the project [MIT licence](../../LICENSE). Swiss survey sources are credited under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The project transformed their coordinates and used them for reference checks. Credit © swisstopo for SWISSIMAGE, swissALTI3D and swissSURFACE3D Raster. Source imagery, model weights, coordinates of individual captures, row-level prediction and failure ledgers and private Swiss evaluation identifiers remain outside this supplement. Some historical code and split files contain Chinese development filenames. Aggregate counts, relative examples, code, configurations, seeds, manifests, split rules and acquisition instructions are included.

The archive is local. It has no public deposit identifier or external timestamp. Apply the [rebuild instructions](reproduce.md) to the extracted supplement. Verify checksums before using it. Machine-specific commands, private input paths and the original study launchers are unnecessary for the article rebuild.
