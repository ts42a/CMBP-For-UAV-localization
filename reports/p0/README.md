# P0 validity audit for UAV-VisLoc

**20 December 2026 · Development benchmark only · New-site scoring closed**

Quarantine photographs **06/93–184** in both training and scoring. Retain the original release unchanged. A six-row reassignment is well supported for part of this interval, but its absolute accuracy is unknown. The historical early-flight calibration results are invalid for forecasting. Two geographically separate areas have been reserved without inspecting localizer outcomes. No flight in this study has a verified exposure-to-ground uncertainty bound.

| Requirement | What the evidence establishes | Remaining constraint |
|---|---|---|
| Establish the reference | All 6,774 development photographs reconciled with their original records. The target is the recorded geographic centre of the image. | Absolute position, camera projection, clock synchronization and the paper’s count discrepancy remain unresolved. |
| Correct the association | Quarantine 92 photos. For the sensitivity, move all eight pose and time fields together on 86 and omit six unresolved photos. | No imputation or edit to the original data. No physical safety inference. |
| Rebuild dependent estimates | Rebuilt the changed priors, searches, fixes, outcomes and features, refitted all seven source folds and regenerated the time-based roles. | Results are conditional on the reference definition. Old tests retain their original outcomes and limitations. |
| Prevent time leakage | Enforce actual label availability strictly before each forecast. Restrict historical analysis to explicit archival replay. | No verified record of when labels arrived, so prospective performance is unavailable. |
| Reserve new data | Two new geographic groups from a later release. Freeze a descriptive comparison with zero target labels. | The data require independent validation, a verified adapter and separate evaluation custody. Two sites do not support a broad transfer claim. |

See the [independent review](independent.md), [reproduction instructions](reproduce.md), [aggregated development results](benchmark.json) and [previous study history](../PAPER_HANDOFF.md).

## What the reference means

The [original release](https://github.com/IntelliSensing/UAV-VisLoc) describes latitude and longitude as the image centre in its `README_dataset.txt`. The event evaluated here is acceptance by the frozen localizer with geodesic distance at most 100 m to the assigned reference. That is agreement with an annotation. Calculating an aircraft position or the optical axis intersection with terrain would also require intrinsics, camera mounting and relative sensor positions, timing, pose conventions, terrain and error estimates. No GPS or capture-time EXIF was recovered from these 6,774 development JPEGs. No independent exposure-linked trajectory, surveyed control network or observed label-delivery log was found in the available archives, project, accessible Mac storage or connected cloud sources.

- The [original paper](https://arxiv.org/abs/2405.11936) reports 6,742 images. The verified full archive has 6,801 files, including 6,774 unique JPEG digests and the same number of joined CSV records. There are no duplicate photos, orphan photos, conflicting manifest rows or extra extracted files explaining the 32. [Xu et al., v1.1](https://zenodo.org/records/24082148) has 6,768 files for the same flights, removing only 06/93–98. This still leaves 26 more than the paper. Do not discard rows to force a match.
- Eleven logical maps are stored in fourteen WGS84 pixel-area GeoTIFFs. Four adjoining rasters cover 09. The external CSV extent there differs from the actual corners by up to 60.74 m. Use the per-raster tiepoints and scales already used by the matcher. Switching to the CSV would reduce alignment with the independent imagery. Flight 07 has a 3,000 × 170 pixel strip, about 50 m tall, two centres off-map and 30 malformed capture dates. All 30 photos stay excluded. Flight 06 has another six off-map records, in the disputed interval.
- The [publisher’s newer release](https://zenodo.org/records/24082148) describes height as above EGM96 mean sea level. It calls Omega roll and Kappa pitch, reversing the legacy README’s descriptions. Retain the supplied values and prefer Phi1 for relative heading. No conversion to aircraft location or validated height above ground was made.
- The [independent map check](registration.md) used imagery from a different sensor programme. On 06, 32 of 36 windows passed across three dates with median grid displacement zero each date. This weighs against a map-wide shift of hundreds of metres. Seven maps have small observed medians. Support remains inadequate for 02, 07, 08 and 10. Isolated large residuals on 03 and 08 did not repeat across dates. This check cannot bound individual exposure errors.

## Flight 06

The disputed area was known before this investigation. A [public report](https://github.com/IntelliSensing/UAV-VisLoc/issues/5) had already raised the broader offset issue. The image reviewers did not use the study localizer’s outputs to decide how to assign positions. The 100 m outcome and crop comparisons were examined separately.

1. The [full motion screen](motion_screen.md) examined all 6,763 adjacent filename pairs. Only 06 had a persistent nonzero lag. Short warnings on 04, 08 and 10 and areas of weak visual coverage do not justify another shift. In 06 the first 92 photos and later runs support nominal pairing. At 93–178 the median yaw discrepancy over 84 usable pairs drops from 4.05° to 1.47° at +6. A separate SIFT and affine check also favors +6.
2. In the [blinded image check](controls.md), 52 of 80 photos at 99–178 supported a unique map peak under an exploratory screen. For those 52 the median residual falls from 363.1 m to 13.6 m, with the middle half at 8.1–19.4 m. All 52 favor +6. The same-map check cannot establish absolute accuracy. A further 28 in that segment and all six at 93–98 have pass-level evidence only. In the seeded controls 24 of 88 yielded a supported map peak, all favoring nominal positions.
3. A [separate assessor matched photo strips directly to Sentinel-2](direct.md), without the supplied maps. The assessor froze candidate locations before reading the log. Three of nine eligible disputed strips passed, covering 32 of 92 photos. A subsequent exploratory scan of 25 integer offsets favored +6 for all three strips, reducing the median residual from 351.0 m to 21.0 m. All seven accepted control strips favored zero. The target result persisted across all 27 combinations of accepted dates. No accepted strip covers 93–98 or 173–184. With a hypothetical 50 m perturbation, offsets +4 to +7 cannot be distinguished by this screen alone.
4. The [publisher update comparison](../../scripts/p0/identity.py) found identical same-name coordinates on all 6,768 retained development records. All 338 retained 06 photos agreed better with their same-name originals than with a photo six places away after applying the newer image preprocessing. Median image correlation was 0.986. The update therefore leaves this association problem in place. The original camera-name sequence in the newer metadata is consistent with a gap at DSC_0093–0098. This metadata does not independently establish exposure timing.

The private table at `build/p0/reference_v1/ledger.csv` keeps original and proposed fields, displacement, source row, image digest, map inclusion and verification status. Join `evidence.csv` by filename for control coverage, discrepancies, inclusion flags and unknown absolute error. The [audit code](../../scripts/p0/release.py) refuses a changed release. Of 6,774 rows, 6,652 remain original and unverified, 86 are sensitivity-only reassignments, six have no supported pose and 30 are excluded for coverage.

**Decision rule.** Use no disputed photo in primary development. For the alternative only, pair photograph i at 93–178 with record i+6 at 99–184. Move date, centre, height and four pose angles as a unit. Keep the JPEG, filename, pilot membership, group and perturbation seeds fixed. The median movement is 359.915 m. The six photos at 179–184 conflict with both nominal and +6 positions, so their candidate fields are empty. Do not interpolate them. The proposed mapping leaves the released files and identifiers intact.

## Effect on development results

The [rebuild](../../scripts/p0/rebuild.py) first recovered the missing historic embedding archive byte for byte from the frozen map caches. All 70 common historical model, variant and fold rows were checked against the original metrics. For the association sensitivity the localizer ran again on all 86 changed photos, including pilot photos, with three offsets per radius at 100, 300 and 1,000 m. Unchanged rows retain their historical outcome, feature and embedding values. All models were refitted, including in groups where only the training data changed.

| Reference | Attempts before pilot exclusion | Scored frames | Scored attempts | Source prevalence | Texture + geometry | DINOv2 | DINOv2 + distinctiveness |
|---|---:|---:|---:|---:|---:|---:|---:|
| Released coordinates | 60,696 | 6,644 | 59,796 | 0.28092 | 0.26010 | 0.29832 | 0.29712 |
| **Quarantine** | **59,868** | **6,555** | **58,995** | **0.28205** | **0.26169** | **0.30156** | **0.30038** |
| Reassigned sensitivity | 60,642 | 6,638 | 59,742 | 0.28113 | 0.26116 | 0.30031 | 0.29888 |

Lower Brier scores indicate better forecasts. Each development group has equal weight. The table uses the common v4 models, M0 raw and fixed-effects calibration for M1–M3. The fixed 0.5 forecast scores 0.25000 in all three cases. The scored populations differ. The 59,742 in the reassignment row excludes 179–184, whereas the old quality sensitivity excluded a different set of six photos. Pilot exclusions affect scoring only. Group G2 contains 03, used in localizer development.

On the **same 774 attempts** including pilots, A0 changed from 6 to 108 accepted within tolerance, 60 to 27 accepted outside tolerance and 708 to 639 rejected. These paired counts show material sensitivity to reference association. They do not adjudicate which reference is physically correct. The aggregate Brier results still do not establish a forecast advantage over a constant 0.5.

The [separate v5 replay](diagnostics.md) recovered both missing per-frame metadata files to their original digests and reproduced all 336 historical metric rows. The height estimate samples terrain at the reference location. Quality screening also uses neighbouring observations. These variables remain offline diagnostics and cannot enter the new-site forecaster.

### Why the reference changes the crop conclusion

The [crop replay](../../scripts/p0/crop_replay.py) regenerated the five single-size arms and two mechanism controls for the 83 reassigned nonpilot photographs. It used the original arm definitions, nine new searches per photograph and the same candidates for all arms within each attempt. The derived original bank A0 had to agree with the independent direct rerun on all 747 attempts, including the predicted position, candidate count, inliers, acceptance, classification and error. A1 uses the fixed smaller pair of crops selected on 01, 02 and 05. A2 uses the historical height rule and gave the same totals as A1 here. See [all arm counts](crops.json) and the [comparison code](../../scripts/p0/crop_compare.py).

| Flight 06, pilots excluded | Attempts | A0 within 100 m | A0 wrong | A1 within 100 m | A1 wrong | A1 minus A0 wrong per attempt |
|---|---:|---:|---:|---:|---:|---:|
| Released | 3,006 | 336 | 122 | 1,321 | 236 | +3.79 pp |
| **Quarantine** | **2,205** | **330** | **36** | **1,320** | **13** | **−1.04 pp** |
| Reassigned sensitivity | 2,952 | 430 | 63 | 1,737 | 20 | −1.46 pp |

The counts are accepted fixes. Differences use all attempts as the denominator and are in percentage points. On the **same 747 reassigned attempts**, A1 went from 1 accepted within tolerance and 189 wrong to 417 within tolerance and 7 wrong. Six further unresolved photos account for 34 historical A1 wrong accepts and are omitted from the sensitivity. The direction of the apparent penalty reverses under both reference changes. These are post hoc estimates on development data. The historical noninferiority test remains failed, and the comparison does not authorize a crop change for flight.

## Decision history

The [historical chronology](../../README.md#provenance-and-chronology) records that numerical H2/H3 decision criteria were set on 14 October 2026 after full labelling began. Both support criteria failed. The prior serialization repair on 17 October concerned rounding in simulated search centres. That repair cannot resolve a misassigned photograph. The [November crop study](../crop_policy_v1/PROTOCOL.md) locked its intervention before producing crop outcomes on previously examined development data. It failed to establish the 06 wrong-accept margin. The [November recalibration results](../recal_v1/RESULTS.md) remain historical. The 20 December audit, quarantine, reassignment, revised timing rules and comparator choice were developed after those analyses. They supply no new confirmatory test on the seven groups.

## Timing and new sites

The [chronology audit](chronology.md) found future support captures in all 200 historical 20-frame draws for 1,389 of 3,203 evaluation photographs. In G6, 22 evaluation centres were within 300 m of another region’s support pool. The replacement uses the earlier flight’s chronological prefix, explicit clock offsets, strict availability checks and a WGS84 buffer across the whole group. The [live interface](../../experiments/recal_v1/prospective.py) takes no query identity, query position or outcome. At zero support it reads no labels. With simulated timing only, three groups have 2,545 later-flight evaluations. No accuracy estimate is claimed from those simulations. Historical scheduling and calibration runs do not establish operational performance.

All original groups are development-exposed. The [reservation](holdout.md) excludes overlapping sites and preserves five flights in two additional areas. The inventory comprises 1,821 distinct UAV images and 24,088 satellite chips from [Xu et al., UAV-VisLoc v1.1](https://zenodo.org/records/24082148). Only 14 and 21 have the metadata required for the [two-site protocol](transfer.md), giving 814 primary images. Flights 18–20 stay reserved as auxiliary data. The two primary chip grids miss 0.761% and 2.689% of the nominal map area at the edges. Although every recorded centre falls on a chip, some search windows can intersect those gaps. No photo was dropped to improve coverage.

The local [lock](../../configs/p0_transfer_lock.json) pins the comparison, code, inputs and fitted parameters after development analysis and before any reserved outcome. It has no public timestamp or independent custodian. Header, hash and aggregate metadata checks were performed. No held-out score was computed. An operational margin was not supplied, so the protocol permits only a descriptive difference. Retain the original failed criteria, including the wrong-fix noninferiority test in 06.

The [complete inventory](reservation.json) matched two separate integrity runs. Five full flight archives passed the provider's size and checksum checks. The [private data store](../../datasets/raw/p0_holdout/) also retains resumable chunks, taking about 38 GB in all. Only aggregate diagnostics and integrity pins are included in the repository. Neither external exposure by other users nor overlap with pretraining can be ruled out.

To clear a physical evaluation, obtain independent, time-linked exposure positions or independently surveyed landmarks sufficient to reconstruct the image centre and bound its uncertainty. Establish the camera and clock references. Verify the new map reconstruction and freeze a blinded input adapter. If local updates are claimed, document actual label origin, cost and receipt times. Until then report agreement with benchmark coordinates only.
