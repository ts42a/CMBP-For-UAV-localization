# Two-site transfer protocol, version 1

**Outcome access stays closed.** This internal protocol was written on 20 December 2026 after development analyses and reservation metadata checks. It is a dated project decision, without public preregistration. No new-site performance has been calculated. The [reservation](holdout.md) lists what was inspected. The original hypotheses, failures and timing of amendments remain in [the study handoff](../PAPER_HANDOFF.md). No analysis of rearranged development data turns an old group into a new site.

## Target and stopping rule

Ask whether a forecast using satellite texture and search geometry gives a lower Brier score than the best of three development-selected non-image alternatives for an accepted visual fix within 100 m of the adjudicated ground projection of the image centre. This is a simulation with a corrupted position prior. No UAV image or target outcome is available to the forecaster. The system receives **zero** target support labels.

Use exactly two real geographies, flight 14 (514 images) and flight 21 (300 images), once each. Keep every image and all nine perturbations per image. Exclude flights 18–20 from this test due to missing time or attitude information. Reserve the other flights in these geographies from all training and method selection. Do not recruit another site following either result. If a flight lacks reliable reference positions or map coverage, record the two-site result as unavailable. No substitutions, truncated windows chosen by query location, or post-result exclusions.

## Before evaluating

1. Validate complete reference coverage and reconstruct the native pixel grid from publisher chip offsets. Check the registration and seam behavior on independent controls. Record camera calibration, image preprocessing, projection and datum. Verify synchronized, exposure-linked flight logs or independently surveyed landmark positions, and assess uncertainty per photograph. Document whether the 100 m classification is identifiable at that uncertainty. With missing evidence or ambiguous outcomes, do not issue the primary score.
2. Validate the new-release reader and reconstruction on development flights first. Freeze it, the adjudicated records, the complete anonymous attempt roster, input hashes, and the run environment before a separate evaluator can produce any test outcomes. A different map source or camera transformation limits interpretation to transfer across the two data pipelines.
3. Keep the positional reference, original paths, geotags, flight and frame identifiers, offsets, and unperturbed coordinates with the evaluator. Use opaque join keys. Clear EXIF from forwarded image pixels. The simulator alone forms the prior with the recorded v1 offset generator, before computing any matches. Supply the prior centre, search radius and map to the feature extractor. Pass the twelve numeric features in the fixed allowlist to the probability model. Retain hashes of the forecasts **before** joining any outcomes. The code has no test-site reader. The private file layout alone cannot enforce independent custody.
4. Run the frozen [DINOv2 patch localizer](../../configs/matcher_stage4_frozen.yaml) with context scales 2 and 3 and `patch_20`. Use the [existing prior generator](../../configs/preregistration_v1.yaml), seed 20260927, three draws at each of 100, 300 and 1,000 m. Seed with the publisher flight number and original basename only inside the simulator. Score a rejection including an empty search as 0. An accepted fix scores 1 if its WGS84 error is at most 100 m, otherwise 0. Missing predictions, failed software runs or incomplete observations invalidate the pair. Do not silently turn missing data into rejections.

## Frozen forecasts and analysis

The [analysis code](../../scripts/p0/transfer.py) uses the development set with disputed photos 06/93–184 removed. Choose the lowest equal-group Brier score from a constant 0.5, pooled source prevalence, and logistic regression with log radius and tile count. Break ties in that order. The map model is the same logistic model with five texture features measured at the nearest tile and averaged over the window. Use the existing standardization, logistic settings, inner out-of-group predictions and fixed-effects Platt calibration. Leave each development group out for selection, keeping all its pilot images out of scoring. Fit the final models on all seven development groups. The comparison was chosen with earlier development results already known.

| Candidate | Development mean Brier |
|---|---:|
| **Constant 0.5, selected comparator** | **0.25000** |
| Source prevalence | 0.28205 |
| Search geometry | 0.28033 |
| Map texture and geometry | 0.26169 |

For each site compute mean squared probability error for the comparator and the map forecast. Subtract map loss from comparator loss. Report both site differences and their equal-weight mean. Positive favors the map. This is a descriptive test at these two sites with zero as the directional boundary. No mission-derived minimum improvement is established. Do not use it to claim practical benefit or across-site significance.

The seven development differences have sample SD 0.08247. Under an illustrative independent-site normal approximation, a 95% interval with half-width 0.02 would need about 66 sites, or 262 for 0.01. The calculation rounds up `(1.96 × SD / half-width)²`. Seven heterogeneous groups with overlapping training sets provide weak variance information. Two sites cannot establish that precision. A broader test would require a separate powered design, an operational margin and a new pre-outcome lock.

See [the lock file](../../configs/p0_transfer_lock.json) for code and model hashes. It does not authorize scoring. This study has no validated new-site adapter or reference package yet.
