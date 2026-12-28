# Can a map predict whether a UAV will localize successfully?

A logistic forecast based on map texture and search geometry overestimated success at two Swiss surveys. It assigned mean probabilities of 0.660 and 0.670. The frozen DINOv2 localizer accepted 35 of 1,215 attempts. Seven were within 100 m of the projected image centre, all on two photographs. The constant forecast of 0.5 had lower mean Brier loss on every one of the 135 photographs when averaged over its nine priors. The constant also greatly overestimated success.

A separate Chinese comparison produced a different pattern. The model beat the constant in three of five regions with both matchers. The constant had lower loss on average across the five. The [regional analysis](research/regional/README.md) shows how changing the region weights reverses that average even when every region remains represented.

## Does the map help once feedback is available?

The [retrospective feedback analysis](research/feedback/README.md) used 58,995 Chinese and 1,215 Swiss attempts. Updating the map forecast with the latest 20 available decisions reduced Brier loss in six of seven Chinese groups and both Swiss surveys. With a budget of one match per pair, the update left fewer positions within 100 m than the map rule in both datasets.

The [three-region US replay](research/unseen/README.md) gave both forecasts the same history. The map helped in Bellus and Waterbury. The larger loss in Caliterra outweighed those gains. Only one of 180 attempts produced an accepted estimate within 100 m of the camera geotag.

| Equal-region Brier loss, lower is better | Map + feedback | Feedback alone | Chinese mean + feedback |
|---|---:|---:|---:|
| All 180 attempts | 0.149175 | 0.129231 | 0.095852 |
| First five per sequence | 0.249071 | 0.250000 | 0.157888 |
| All 59 attempts before feedback | 0.270597 | 0.250000 | 0.163591 |

Both studies assumed a 60-second delay for their primary comparison. The US [protocol](research/unseen/kit/PROTOCOL.md) required lower loss in every region. Neither the full comparison nor the first five attempts met that rule. Geotags and simulated priors limit what this replay can tell us about flight performance.

## Swiss transfer and error bars

| Survey | Successes / attempts | Model loss | Reduction from 0.25 | Conditional 95% range for reduction |
|---|---:|---:|---:|---:|
| Yverdon | 2 / 225 | 0.452895 | −0.202895 | −0.212319 to −0.192400 |
| Vufflens | 5 / 990 | 0.466717 | −0.216717 | −0.220464 to −0.212652 |
| Total counts with equally weighted surveys | 7 / 1,215 | 0.459806 | −0.209806 | −0.214974 to −0.204211 |

[The primary analysis](reports/p1/evaluation.md) used sealed predictions and outcomes. The [post hoc error bars](research/swiss_sensitivity/README.md) resample whole photographs 10,000 times within each site. They ignore possible dependence between nearby photographs. Two deliberately selected surveys with later aerial maps cannot establish variation across new sites or performance in flight. Neither site remains untouched.

[The label sensitivity calculation](research/README.md) shows that even counting all accepted fixes as correct cannot reverse the comparison. Replacing each forecast with the mean for its site preserves 90.44% of the excess loss. [Independent numerical review](research/independent.md) covers these calculations and [the decision analysis](research/utility.md).

## Changing the matcher in development

[The initial comparison](research/second_matcher/README.md) used 48 Chinese photographs. RootSIFT accepted fixes only in region 11. Omitting region 01 changed its average Brier reduction from −0.101485 to +0.000287. We kept the [500 additional photographs](research/extension500/README.md) separate from that first sample.

Across 4,500 additional attempts in five groups, DINOv2 returned 1,639 correct fixes and RootSIFT returned 349. Region 11 supplied 315 of the 349 RootSIFT fixes. The learned forecast lost to the constant on average with both matchers. Mean Brier reductions were −0.01239 for DINOv2 and −0.02937 for RootSIFT. Three of the five groups favoured the learned forecast with both matchers. Omitting region 01 reversed both averages to +0.01554 and +0.03943, respectively.

The probabilities in both comparisons were fitted to DINOv2 outcomes with the target group held out. Both the search and the acceptance rules changed. The comparisons cannot isolate the cause of the Swiss failure. No Swiss images or reserve flights were used for these checks.

## What a better score means

In the [post hoc analysis](research/regional/README.md), we replaced the model’s probabilities with their mean in each region. Restoring the individual predictions improved Brier loss in two regions for DINOv2 and none for RootSIFT. In region 10 RootSIFT rejected all 900 attempts. The model beat the constant forecast of 0.5 because it assigned a lower average probability of success there. The regional mean is a diagnostic computed from a complete batch of forecasts.

The [full development analysis](reports/p1/dev_metrics.csv) used seven groups. The logistic texture model beat the constant forecast in four groups but had higher mean loss when all seven groups received equal weight. A boosted model had the lowest mean Brier loss (0.24427) in an exploratory [comparison of 42 outputs](reports/p1/dev_models.csv). [Omitting either G4 or G5](reports/p1/dev_omit_vs_half.csv) removes its advantage over the constant. The Swiss test used the frozen logistic forecast.

## Reproduction

The [frozen replay](research/replay/README.md) passed 45 jobs and 180 comparisons. Twelve comparisons allowed recorded differences in timing, location of files or provenance. The [fresh Mac analysis](research/mac/final_run/README.md) reproduced 59,868 attempts across 6,652 Chinese development photographs. Excluding 97 pilot photographs left 58,995 attempts for scoring. Both predictor refits reproduced the archived prediction and fold metric tables byte for byte. The six earlier checks that require missing pilot and regional GPU files remain unresolved.

Use Python 3.10 or newer and a clean Git checkout. The following checks use the standard library. The tables command rebuilds all eight article tables from public aggregates. The check command verifies the frozen study, including Tables 1–5. The two matcher commands print Tables 6 and 7. The study environment is required for image processing, controlled resampling and rendering.

```sh
python3 -B study.py tables
python3 -B study.py check
python3 -B research/feedback/verify.py
python3 -B research/unseen/verify.py
python3 -B research/swiss_sensitivity/audit.py
python3 -B research/second_matcher/table.py
python3 -B research/extension500/table.py
python3 -B research/mac/final_run/audit.py
python3 -B research/check_distribution.py
```

To work with only the paper analyses, use the optional [review checkout](research/verification.md#review-checkout). See the [verification record](research/verification.md) for the scope of each test, the [Swiss analysis](research/swiss_sensitivity/README.md) for instructions to draw Figure 4 and the [controlled replay](reports/p3/reproduction.md) for the original workflow.

| Stage | Evidence |
|---|---|
| P0 | [Development audit](reports/p0/README.md) and [Swiss reference checks](reports/p0_next/README.md). We excluded 92 disputed photos from flight 06. Flights 14 and 21 remain closed. |
| P1 | [Transfer evaluation](reports/p1/README.md), [frozen procedure](reports/p1/procedure.md) and [development decisions](reports/p1/dev_navigation.md). The historical early-label split included future observations. |
| P2 | [Crop, map and label controls](reports/p2/README.md). Label delivery was simulated. Absolute Chinese survey accuracy and image footprints remain unverified. |
| P3 | [Study record](reports/p3/README.md), [cohorts](reports/p3/cohorts.md), [custody](reports/p3/custody.md) and [numerical review](reports/p3/independent.md). |

## What this repository contains

The public release contains source, protocols and aggregate evidence. Earlier commits retain selected source code and configurations only. Five historical tags point to these filtered revisions. Original commit identifiers inside frozen receipts refer to the controlled archive. Historical instructions and relative links can require restricted records.

Do not merge or push an older clone into this history. Use a fresh clone. The [distribution record](research/distribution.md) and [data statement](DATA_STATEMENT.md) describe the restrictions. Keep the full archive, manuscript drafts, source imagery, individual location records and private evaluation files outside this repository.
