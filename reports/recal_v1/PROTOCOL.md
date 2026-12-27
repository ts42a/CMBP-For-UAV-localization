# Few-frame target recalibration (Idea 3), recal_v1: PROTOCOL

**v1 — LOCKED 2026-11-18T14:09:10Z (2026-11-19 AEDT), pending reviewer check. No recal_v1 outcomes existed at lock.** Neither `results/recal_v1/` nor `experiments/recal_v1/` existed when this was written. Author: research-lead (claude-opus-5-5).

**Change control.** After lock, a change is allowed only as a dated amendment appended to §12. Each amendment states its reason and which outcomes have been seen. It must be made before any outcome it could affect is produced or inspected.

Tags: **VERIFIED** (path or command) · **HYPOTHESIS** · **PROPOSED CRITERION** · **MISSING**. No result is reported here.

## 0. Scope and honesty statement

- **Labels.** Only the frozen original localizer labels are used: AC at 100 m in `results/full/mac_cpu_run_100pct_seed20261014/labels_real/outcomes.csv` (sha256 62d040a5…), carried as `label` in `features_real/features.csv` (sha256 f0ca860e…). No crop_policy_v1 labels are used. Recalibration cannot change localizer AC.
- **Prior exposure.** All seven groups' outcomes, and the paper's per-fold calibration failures, have already been seen. For example, G7's mean calibrated probability was 0.121 while its observed rate was 0.890 (`paper/submission/manuscript_text.txt:222`). In G5, all 8 AC fall in one frame, 10_0142 (VERIFIED). This study is a prespecified evaluation on previously seen data, not a confirmatory test.
- **Design choices were made without recalibration outcomes.** The pool fraction (40%), the gap (6 frames) and the spatial buffer (300 m) were chosen using only CSV positions, which are label-free (§3). I also checked, from known outcomes, that G5's single success frame falls in the evaluation part; that check did not change the rule.

## 1. Question

In a new region with source-only predictions, do labels from a few target frames improve held-out probability quality? And does a map-feature predictor recalibrated with those labels beat simply estimating the target's success frequency from the same labels?

## 2. Models and reconstructibility (artefact constraints; VERIFIED in M0)

| Model | Inputs | Status in recal_v1 |
|---|---|---|
| M0_constant | source prevalence | Primary comparator (it is the B = 0 frequency) |
| **M1_texture** | features.csv texture columns | **Primary.** Regenerable from features.csv (`evaluate_predictors.py:100-101`) |
| M2_dino, M3_dino_distinct | embeddings.npz (MISSING; sha 86c15e4e…) | Secondary. Included only if regenerated `map_features` passes gate R2. Queued after the crop M3 pilot. |
| M4, M5 (flight diagnostics) | frame_agl.csv (MISSING; SRTM download blocked) | Excluded |

The source-only predictions are the paper's fold-g predictions, reproduced exactly:
- M1 is fitted on all rows of the six source groups (`fit_predict`, `evaluate_predictors.py:94-122`);
- the fixed-effects Platt calibrator `fit_fe_platt` (:141-164) is fitted on source OOF predictions from the fold's `inner_folds`.

Let p_src be that calibrated probability and z = logit(p_src), clipped at [1e-6, 1−1e-6].

### Reproduction gates (must pass before any recal outcome is computed)

**R1.** worker-recal's wrapper calls the frozen functions without loading embeddings.npz. Its regenerated M0 and M1 rows (variants raw, cal_v1_registered, cal_v2_fe; all seven folds) must match `paper/results/predictors/metrics_per_fold.csv`:
- `n` must match exactly;
- prevalence, auroc, pr_auc, brier, log_loss and ece must be within |Δ| ≤ 1e-9;
- the calibrator string must match, including fe slope.

In addition:
- features.csv sha256 must equal f0ca860e…;
- `label` must equal (outcome_primary == accepted_correct) row-for-row in outcomes.csv.

If R1 fails, stop and report. No recalibration is run.

**R2** (M2/M3 only). Either regenerated embeddings.npz has sha256 86c15e4e…, or every M2/M3 row matches within 1e-6. If neither holds, M2/M3 are dropped and the reason is stated.

## 3. Target split: calibration pool vs evaluation (no outcomes used)

For each target group g, applied per region and then combined across the group's regions:

1. **Frames.** Use headline frames only; the 100 pilot frames are excluded from both pool and evaluation (`frame_exclusions.py`). Order by CSV `num`.
2. **Calibration pool.** The first floor(0.4·n_r) frames of each region. This mimics labelling the start of a flight, which gives temporal separation.
3. **Gap.** The next 6 frames are dropped.
4. **Spatial buffer.** Evaluation frames whose CSV centre lies within 300 m of any pool frame are dropped (equirectangular metres at the region's mean latitude). 300 m is about one low-altitude footprint, which handles trajectories that return to the same area.
5. **Fallback.** If step 4 removes more than 50% of a group's evaluation frames, use steps 2–3 only and flag the group "spatially overlapping".

Computed in this session from CSVs only (`.venv/bin/python -I`). Pool / evaluation frames: G1 746/929, G2 594/708, G3 185/219, G4 133/110, G5 53/55, G6 711/845, G7 232/337. Removal fractions are ≤0.44, so no group falls back.

**Evaluation blocks** (for uncertainty). Within each region, use 1 km along-track blocks of evaluation frames, built with the same rule as `reports/crop_policy_v1/PROTOCOL.md` §4. All nine attempts of a frame stay together.

## 4. Support draws

- **Budgets.** B ∈ {0, 5, 10, 20, 50} frames, each contributing all nine attempts. Every group's pool has at least 53 frames, so every budget is feasible.
- **Primary: random draws.** R = 200 draws of B frames without replacement, uniform over the group's pool. The seed for each draw is sha256("recal_v1|20261119|g|B|r") passed to numpy default_rng. The same draws are used for every method (paired).
- **Secondary: operational first-B.** The first B frames of the pool in `num` order, a single deterministic draw. For multi-region groups, frames are split across regions in proportion to pool size, with rounding to the region with the larger pool.
- **Zero-positive draws are retained**, never redrawn. Their frequency is reported for each (g, B).

## 5. Compared methods (hyperparameters fixed now, without target outcomes)

Attempt weight w = 1/9 in every likelihood, so a frame counts as one unit; this reflects strong within-frame dependence. Sensitivity: w = 1.

Let s be the weighted support positives, n the weighted support size in frames, and π_src the fold's source pooled prevalence over all source rows.

1. **SO (source-only).** p_src. This is also every method's value at B = 0.
2. **TF (shrunk target-frequency constant).** p = (s + a·π_src)/(n + a), with a = 5 frames. This is a Beta prior centred on π_src with strength 5. It is the same for all attempts and has AUROC 0.5.
3. **RI (regularised intercept update; primary recalibration).** p = σ(z + δ), with δ the MAP estimate under the prior δ ~ N(0, 1.5²).
4. **RS (regularised intercept + slope).** p = σ(β·z + δ), with δ ~ N(0, 1.5²) and β ~ N(1, 0.5²) truncated to β ≥ 0. The slope cannot invert the ranking.

**Fitting.** RI and RS minimise penalised weighted negative log-likelihood with L-BFGS-B, bounds δ ∈ [−20, 20] and β ∈ [0, 5], starting at (0, 1).

**Fallback.** If the optimiser does not converge, or a support set has zero (or all) positives:
- RI and RS still return the MAP estimate, which exists because of the priors;
- only a non-converged fit falls back to SO, and that fallback is counted.

**Rationale for the prior widths** (decided before any outcome).
- σ = 1.5 logits allows the prevalence odds to change by up to about 20× at 2σ, but limits single-frame swings.
- Slope uncertainty of 0.5 keeps RS near SO at small B.
- a = 5 frames equals the smallest non-zero budget.

**Sensitivity analysis: source-only empirical Bayes.** For each fold, choose a ∈ {1, 5, 20}, σ_δ ∈ {0.5, 1.5, 3} and σ_β ∈ {0.25, 0.5, 1} by pseudo-target simulation on the fold's six source groups. Each source group is left out in turn, the remaining sources are used with the FE-calibrated inner OOF predictions, and the setting with the best mean log loss at B = 20 is chosen. Target data are never used.

## 6. Outcomes and uncertainty

- **Primary metric.** Brier score on evaluation-block attempts, for each group, averaged over the R draws. The macro average gives equal weight to the seven groups.
- **Key secondary.** Log loss (probabilities clipped at [1e-6, 1−1e-6]); macro over groups excluding G2 (localizer-dev contaminated); per-group curves against B; first-B results; and the fraction of draws with zero positives.
- **Descriptive.** AUROC within each group. RI and SO have the same AUROC; RS differs only if β = 0. ECE with 10 bins is also reported.
- **Contrasts**, at each B:
  - ΔBrier(RI − SO) and ΔBrier(RI − TF);
  - the same contrasts for RS;
  - TF − SO.
- **Uncertainty.** Within each group, the evaluation blocks are bootstrapped (2,000 replicates, seed 20261119), and the draw-averaged contrast is recomputed in each replicate. Groups are resampled independently, and the macro 95% percentile CI combines them. Draw variability (10th–90th percentiles across draws) is reported separately. The seven groups are not independent deployment replications (§0), so the CIs are conditional on these groups.
- **G5.** It has 134 headline frames, and its only positives are in frame 10_0142, which is in the evaluation part. Under this split, every support draw in G5 has zero positives. That is structural, not the 85.1% chance computed for uniform sampling over all frames. G5 is reported in the macro averages and also on its own. Any benefit in G5 can only come from shrinking towards a low frequency.

## 7. Hypothesis sequence (fixed; primary budget B = 20; model M1; α = 0.05 two-sided)

- **K1:** macro ΔBrier(RI − SO) < 0.
- **K2:** macro ΔBrier(RI − TF) < 0. This is the "learned map value" contrast.

K2 is tested only if K1 is rejected; otherwise it is reported as an estimate. Everything else is descriptive, including RS, other budgets, M2/M3 and log loss.

## 8. Decision rules (PROPOSED CRITERION; first match wins; follows `07_work_needed.md` §5)

| # | Condition | Label |
|---|---|---|
| N0 | Gate R1 fails, or leakage is detected (§9) | No-go (invalid) |
| N1 | Instability: at B = 5, RI is worse than SO by >0.01 Brier in ≥3 groups | No-go (unstable tiny-sample fitting) |
| G1 | K1 and K2 rejected (upper bounds of both CIs < 0), and macro log-loss point estimates agree in sign | Go: recalibrated map predictor adds value beyond prevalence adaptation |
| P1 | K1 rejected; K2 not rejected | Partial: prevalence adaptation only. No learned-map claim. |
| P2 | K1 not rejected at B = 20, but rejected at B = 50 | Partial: label cost exceeds the "few frames" premise |
| NG | K1 CI lower bound > 0 (RI worse than SO), or the macro ΔBrier CI lies within (−0.005, +0.005) | No-go: no useful improvement |
| I | Otherwise | Inconclusive |

**A learned-map claim requires beating TF.** No result here bears on AC or on within-region ranking.

## 9. Leakage checks

- Target rows never enter M1, FE-Platt or prior selection for their own fold; this is asserted.
- Support frames never appear in evaluation; this is asserted per draw.
- Pilot frames appear in neither.
- The hyperparameters in §5 are fixed in this file.

## 10. Compute and ownership

- worker-recal owns `experiments/recal_v1/`, `results/recal_v1/` and `tests/test_recal_v1_*`. It runs single-threaded and lightly, and must not overlap crop runs (D4).
- M1 fits are cheap: about 7 folds × 7 inner fits. The recalibration grid is 7 groups × 5 budgets × 200 draws × 4 methods, plus the bootstrap. HYPOTHESIS: under 1 h of CPU.

## 11. Limits

- There is one localizer, and its labels were seen before this protocol.
- Groups are few and dissimilar.
- Calibrating on the start of a flight confounds space and time.
- G5 has no support positives by construction.
- The flight-context models (M4/M5) are excluded.

## 12. Amendments

### A1 (2026-11-18T18:12:31Z). Made before any recal_v1 outcome existed.

**Context.** `results/recal_v1/` does not exist. The reason for this amendment is the reviewer verdict LOCK WITH MINORS (`.claude-local/agents/review_recal_protocol.md`). Splits, priors, methods and budgets are unchanged. Wherever this amendment conflicts with §§2–8, the amendment wins.

**A1.1 Estimand: not spatially independent (disclosure).**
- The 6-frame gap (≈360 m) and the 300 m buffer are smaller than high-altitude footprints (≈580 m in 04/08/09, ≈830 m in 11) and smaller than the search windows (radius ≤1 km).
- Pool and evaluation frames therefore share terrain and map tiles. A 1 km buffer would remove 84% of G1 and all of G4/G5 (reviewer computation).
- The estimand is **"same-area continuation after labelling the start of the flight"**, not transfer to an independent area.
- Spatial autocorrelation favours both target-adapted methods (RI and TF) over SO. It matters far less for RI vs TF.
- The block-bootstrap CIs are conditional on the pool and ignore dependence between pool and evaluation.

**A1.2 K1 is nearly guaranteed; K2 is the informative contrast (disclosure).**
- SO with FE-Platt is already known to be badly miscalibrated:
  - G7: Brier 0.338 at prevalence 0.89;
  - G5: Brier 0.126 at prevalence 0.0066;
  - G4: Brier 0.205 at prevalence 0.112.
- Any intercept update with 20 frames is expected to improve macro Brier. Rejecting K1 is therefore expected and carries little information.
- K2 (RI vs TF) is the only informative test. It is not trivial, because M1's within-group AUROCs are 0.47–0.73.

**A1.3 Priors were set with knowledge of the miscalibration (disclosure).**
- a = 5, σ_δ = 1.5 and σ_β = 0.5 were fixed knowing the paper's per-group miscalibration; for example, G7 needs about +4 logits.
- At B = 20, the likelihood (≈30 nats with w = 1/9) dominates the δ penalty (≈3.6 nats at δ = 4), so the prior has little effect there.

**A1.4 G5's gain is predictable (disclosure).**
- The split puts G5's only success frame, 10_0142, in the evaluation part, so every G5 support draw has zero positives.
- With G5's SO Brier at 0.126 against prevalence 0.0066, any zero-positive shrinkage gives RI and TF a large, foreseeable Brier gain in G5.
- Macro results are therefore also reported **excluding G5**, alongside the existing exclusion of G2.

**A1.5 R1 tightened.**
- Runs use 6 threads (OMP/MKL/torch = 6), the same as the frozen environment.
- R1 now also requires the regenerated per-row source-only predictions (raw and FE-Platt) for M0/M1 to be **bit-equal** across two wrapper runs.
- The fold metrics must match the frozen file with `n` and the fe-slope string exact, and other metrics within |Δ| ≤ 1e-9. If that fails only because of floating-point differences, fall back to ≤1e-7 and record the fact; anything beyond 1e-7 is a stop.
- Reason: the wrapper re-implements the frozen fold loop (`evaluate_predictors.py:230-336`, M0/M1 only), because `Data.__init__` requires embeddings.npz.
- Note: the paper's row-level predictions.csv was not retained, so bit-equality against the paper itself is impossible.

**A1.6 Region 07.** `configs/splits_v1.json` lists 07 under G5, but 07 is absent from features.csv (deviation D2). G5 means region 10 only; including 07 would give pool/eval 65/61.

**A1.7 Sidedness and decision table.** These replace §§7–8 where they differ.
- K1 and K2 are **two-sided** tests at α = 0.05 with 95% CIs. A hypothesis counts as "rejected in favour of RI" when the CI upper bound is < 0.
- N1 is evaluated on point estimates averaged over the R draws.
- New row **P0**, placed before P1: K1 rejected and the K2 CI lower bound > 0 → "map predictor worse than the target-frequency constant". No learned-map claim.
- P2 is relabelled **"(descriptive) Partial: benefit only at B = 50"**. The B = 50 contrast is outside the sequence.
- NG uses K1's 95% CI: the lower bound > 0, or the CI lies within (−0.005, +0.005).
- The interpretation of G1 now carries A1.1 and A1.2: "same-area continuation; K2 is the informative result".
