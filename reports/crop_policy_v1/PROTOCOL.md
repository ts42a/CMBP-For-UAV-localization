# Verifier crop-extent sensitivity study — PROTOCOL

**v3 — LOCKED 2026-11-18T13:43:31Z; no crop_policy_v1 arm outcomes existed at lock.** The only crop_policy_v1 outputs at lock were the frozen-baseline reproduction runs `results/crop_policy_v1/repro_r1` and `repro_r1a`, produced by unmodified `label_windowed.py` with `configs/matcher_stage4_frozen.yaml`. The reviewer's verdict on v3 was LOCK WITH NOTED MINORS (`.claude-local/agents/review_m1_protocol_v3.md`).

**Change control.** After lock, any change to this protocol is made only as a dated amendment appended to §13. Each amendment states the reason, the sections affected, and the outcomes seen so far. It must be made **before** any outcome it could affect has been produced or inspected. Changes made after the affected outcomes are seen are reported as post hoc and cannot alter the labels in §7. Author: research-lead (claude-opus-5-5), 2026-11-19. Supersedes DRAFT v2 and `.claude-local/agents/lead_protocol_draft.md` (v0). §12 resolves the objections in `.claude-local/agents/review_m1_protocol.md` (v0) and the conditions in `review_m1_protocol_v2.md` (v2).

Tags: **VERIFIED** (file:line or command) · **HYPOTHESIS** · **PROPOSED CRITERION** · **MISSING**. This protocol reports no new outcome. Every effect named here is a hypothesis to be tested.

## 0. Status of the evidence (read first)

- **No data are untouched.** Full-run outcomes for all ten eligible regions (`results/full/mac_cpu_run_100pct_seed20261014/labels_real/outcomes.csv`, sha256 62d040a5…) were inspected by the authors and by the 2026-11-18 reviews before this protocol existed. The hypothesis was generated from these outcomes, including those of regions 06 and 10:
  - all AC in 06 and 10 came from context scale 2;
  - the median fitted `patch_sim_scale` among AC rows is about 0.60;
  - scale 3 produced only accepted-incorrect fixes (AI) in 06 and 05; in 10 it produced no accepts at all (10's 4 AI all came from scale 2).

  The extent ladder (§3) is centred on the frozen scale-2 crop. It was chosen after seeing those outcomes.
- k = 1.076 was fitted on 85 AC pilot rows of region 03 (`configs/h1_protocol_v1.yaml:26`). The anchor that maps region 03 to the frozen 2-tile crop reproduces a design choice made on region-03 tune data (`configs/preregistration_v1.yaml:92-104`).
- Every result is therefore a **prespecified re-test on hypothesis-generating data**. The information that is new is the outcome of the not-yet-run crop arms on fixed queries, priors and candidates. The study makes no confirmatory claim, no physical footprint claim and no flight-altitude claim (DECISIONS D0, D2).

## 1. Question and estimand

**Q-policy.** For fixed real queries, prior centres and retrieved candidate lists, does a constant smaller verifier crop bank change accepted-correct (AC) and AI per attempt in region 06, compared with the frozen {2,3}-tile bank? Region 10 is reported descriptively.

**Q-height.** Across regions flown at different estimated heights, does a rule that scales the crop with *metadata height (unvalidated)* do better than one constant smaller bank?

**Q-shape.** Descriptively, does the extent that maximises AC move with estimated height across regions?

**Estimand.** The joint effect of crop extent and effective resolution, at a fixed 448-pixel canvas and a fixed 14-pixel RANSAC tolerance, under the operational acceptance rule (≥20 inliers). Resolution-specific and tolerance-specific effects are separate, conditional mechanism controls (§6).

## 2. Frozen verifier facts (VERIFIED)

**Crop geometry.**
- The crop is a square in raster pixels, centred on the **retrieved tile centre**. Its half-width is round(s·(row1−row0)/2) (`scripts/localization/patch_verify.py:77-80`).
- row1−row0 = 1024 for every tile unless the raster is shorter than one tile (`tile_index.py:63-66`; only region 07, which is excluded).
- Pixels outside the raster are zero-padded. A token is kept if its valid coverage is ≥0.9 (`patch_verify.py:81-91`; `matcher_stage4_frozen.yaml:55`).
- The crop is resized to N = 448 pixels square, giving 32×32 = 1,024 tokens (`patch_verify.py:88-90`).

**Matching and selection.**
- RANSAC fits a similarity transform with a 14-pixel tolerance in canvas pixels, which is one patch (`matcher_stage4_frozen.yaml:50`; `patch_verify.py:118-121`).
- A fit is plausible if its scale is in [0.25, 4] and the mapped query centre lies inside the crop (`patch_verify.py:128`).
- The best fit is the maximum inlier count over top-20 candidates (in retrieval order) × scales (in listed order), with a strict ">" tie-break (`patch_verify.py:140-158`).
- An attempt is accepted if it has a patch-similarity fit with ≥20 inliers (`label_windowed.py:82-94`; `preregistration_v1.yaml:51,57`).
- Query features (448-pixel long edge, 8 rotations) do not depend on the crop (`patch_verify.py:52-74`).

**Attempts and storage.**
- Each frame has nine attempts: radii {100, 300, 1000} m × 3 seeded Gaussian prior offsets (`preregistration_v1.yaml:22-35`).
- An empty window counts as rejected.
- Candidate lists are not stored in outcomes.csv. They are recomputed from the stored prior centres and the rebuilt embedding cache (PM allocation D2/R1).

**Satellite resolution** (VERIFIED in this session by reading GeoTIFF headers; see §3.1):
- Raster pixels are square in degrees, so on the ground they are anisotropic. In metres per pixel (x/y): 06 = 0.252/0.297, 10 = 0.228/0.297, 11 = 0.233/0.297.
- This is a frozen-pipeline property shared by all arms. It means one tile is a ground rectangle, wider north–south than east–west.

## 3. Extent ladder and arms

### 3.1 Units (resolves M1)

All crop extents are defined in **raster pixels** (even integers). They are converted to metres only for reporting and for the height rule.

**How metres per pixel are read (label-free).** For each `satellite*.tif`, read the GeoTIFF header only with tifffile: `ModelPixelScaleTag` (sx, sy in degrees) and `ModelTiepointTag`. Then:
- m_x = sx·111,320·cos(lat_c) and m_y = sy·110,574, using the same constants as `windowed_matcher.py:18-19`, where lat_c is the raster's centre latitude;
- g_r = √(m_x·m_y). **The geometric mean is the single definition used everywhere.** The engine's `raster_m_per_px` (`experiments/crop_policy_v1/crops.py`) currently averages the two axes arithmetically (≈0.3% different). worker-impl must switch it to the geometric mean and log m_x and m_y separately. This affects only reported metres: every arm, including M-TOL, is fixed in pixels.
- The anisotropy ratio a_r = m_y/m_x = 1/cos(lat_c) is logged per region: 04 1.17, 05 1.09, 06 1.18, 10 1.30, 11 1.28 (VERIFIED from the headers; the reviewer reproduced these).

This must agree with `pixel_scale` in `datasets/manifests/satellite_metadata.csv` once worker-data regenerates that file. If it disagrees, stop. Values read in this session (scratchpad `lead/gsd.py`, run with `.venv/bin/python -I`):

| region | 01 | 02 | 03 | 04 | 05 | 06 | 08 | 09 | 10 | 11 |
|---|---|---|---|---|---|---|---|---|---|---|
| g_r (m/px) | .2773 | .2773 | .2736 | .2738 | .2837 | .2735 | .2756 | .2756 | .2598 | .2627 |
| AGL median (m)† | 386.9 | 389.2 | 462.4 | 539.2 | 375.3 | 307.9 | 548.6 | 542.5 | 292.6 | 777.8 |

† From the tracked `reports/agl_height_audit.md` table (commit db32112). These values are label-free but carry the datum caveats in that report (lines 21-24).

### 3.2 Single-scale ladder (the only thing that is run)

Let L = {S0.89, S1.33, S2, S3, S4.5}, where Sx is a single crop of extent x tiles. In pixels these are {910, 1366, 2048, 3072, 4608}, that is, 2·1.5^j tiles for j = −2…2.

- S2 and S3 are bit-identical to the frozen scales: 2·round(s·1024/2).
- Each ladder rung uses N = 448, 14 px tolerance and the frozen plausibility rule. The engine records the winning candidate's rank.

**Bank derivation (resolves B1 de-duplication).** For a bank {x, y}, the outcome is computed from the single-scale results of Sx and Sy:
1. The winner is the result with more inliers.
2. On equal inliers, the winner is the one with the earlier candidate rank.
3. On the same rank, the winner is the scale listed first (x).
4. Acceptance is then applied to the winner (≥20 inliers).

This is exactly the frozen loop order (`patch_verify.py:142-154`). HYPOTHESIS: per-crop matching is call-order independent. This is gated in M3 (§9).

Consequences:
- No arm is computed twice.
- Arms that coincide in a region are identical by definition. Their contrast is reported as "0 by construction" and is never tested.

### 3.3 Arms (all derived from L)

**A0, frozen bank {S2, S3}.** Derived A0 must reproduce the stored outcomes.csv row for **every** evaluated attempt (§9 gate).

**K2, drop-3-keep-2 {S2}.** Isolates the effect of removing scale 3. In 06, scale 3 gave 0 AC and 16 AI (VERIFIED).

**A1, constant smaller bank.**
- A1 is one of {S0.89, S1.33} or {S1.33, S2}. A0 is not a candidate, so A1 is always smaller.
- It is selected on **development frames only**: the 30 pilot frames of regions 01, 02 and 05. Those pilot frames have 38, 30 and 24 AC and 3 AI in the frozen run (VERIFIED).
- Pilot frames of 06 and 10 are **not used**, because they are interleaved with the evaluation frames.
- Selection rule: maximise the equal-region-weight mean AC rate, subject to development AI per attempt ≤ A0 + 0.01. If the two banks are within 0.01, choose the larger bank.
- HYPOTHESIS: the selection will be driven by 01, 02 and 05 (estimated heights 375–389 m), not by 06 and 10.

**A2, metadata-height-informed (unvalidated) bank {S_j, S_j+1}.**
- First compute b_r = 2·(AGL_r/AGL_03)·(g_03/g_r) tiles. This is k·AGL/ρ with ρ anchored so that region 03 maps to 2 tiles; k cancels.
- Then j is the ladder rung nearest to b_r on a log scale. The boundaries are the geometric midpoints: 1.089, 1.633, 2.449 and 3.674.
- Order of operations:
  1. Compute b_r.
  2. Round it to the nearest rung index j ∈ {−2,…,2}.
  3. **Clamp j to {−2, −1, 0, 1}**, so that the bank {S_j, S_j+1} stays on the ladder. When the clamp acts, the bank is the top pair {S3, S4.5}, flagged "clamped".
  4. No other clip is applied. Clamp counts are reported.
- Fallback: if a frame's CSV height differs from its region's median CSV height by more than 50 m, that frame uses A0. The median is taken over **all frames in the region's CSV**, including pilot frames and any frames outside the evaluation set. This affects the 6 region-06 frames whose height is about 500 m (handoff_worker_data §3). The fallback rate is reported.

Resulting A2 banks:

| region | b_r (tiles) | A2 bank | note |
|---|---|---|---|
| 06 | 1.33 | {S1.33, S2} | |
| 10 | 1.33 | {S1.33, S2} | |
| 05 | 1.57 | {S1.33, S2} | |
| 01, 02 | 1.65 | {S2, S3} | 1% (≈4 m of AGL) above the 1.633 boundary, so equals A0. 01 and 02 are neither evaluation nor Q-shape regions; no decision depends on this. |
| 03 | 2.00 | {S2, S3} | equals A0 |
| 04 | 2.33 | {S2, S3} | equals A0 |
| 08, 09 | 2.36 | {S2, S3} | equals A0 |
| 11 | 3.50 | {S3, S4.5} | boundary 3.674 lies within datum uncertainty, see §11 |

**A2-attempt (conditional sensitivity, zero compute).** The same rule and the same clamp, but AGL = CSV height − SRTM sampled at the **attempt's prior centre**.
- It runs only if `datasets/manifests/frame_agl.csv` and the SRTM tiles become available and verified. The SRTM download was approved (D3a) but blocked by the permission system and has not run. If they never become available, this sensitivity is reported as "not performed".
- It is not rounding-invariant in 11. There, terrain p5–p95 is 1.73–1.92 km, so per-attempt b can exceed 3.674; those attempts are clamped to {S3, S4.5}.
- Truth-position AGL is used only as an oracle diagnostic.

**Decision: region-level AGL is primary.** Reasons:
- Within a region, CSV height varies by only 2–3 m in 06 and 10 (handoff_worker_data §3).
- In 06, per-attempt b ranges over about 1.16–1.46 tiles, which rounds to the same rung.
- Per-attempt terrain adds noise of the same order as the datum error (`agl_height_audit.md:21-24`).

**Informative wrong-scale controls.**
- A3 is A2 one rung down; A4 is A2 one rung up.
- In 06 and 10, A3 = {S0.89, S1.33} and A4 = {S2, S3} = A0. This is identical by construction and is stated, not tested.
- In 11, A3 = {S2, S3} = A0, and A4 clamps back to A2. Both are identical by construction, so neither is tested.
- So wrong-scale information is carried by the single-scale ladder (§5 Q-shape), not by A3/A4 contrasts. A3 and A4 are reported descriptively only.

**Hypothesis budget.**
- A0, A1, A2, A3 and A4 have two crops each. K2 has one.
- Tokens per crop are fixed at 1,024.
- Unique-crop counts and runtime are recorded but are not matched.

### 3.4 Derivation contract (C4; owned by worker-impl, must be unit-tested before G-derive)

**Inputs, per attempt key** (region, filename, variant, radius_m, offset_k):
1. The candidate list in rank order, as (raster_id, tile_id) pairs, taken from `candidates.csv`. Rank 0 is the top retrieval score.
2. For each rung in the bank, the single-scale result row:
   - `geo_verify_status` ∈ {empty_window, patch_similarity, tile_center_fallback};
   - `fine_inliers`;
   - the winner's (raster_id, tile_id), plus its pred_lat/lon and patch_* fields;
   - `extent_px`;
   - the retrieval fields n_window_tiles, n_candidates, top_score and score_margin.
3. The ordered bank B, a list of rungs. Order matters for ties.

**Rank.** The winner's rank is its position in input 1, matched on **(raster_id, tile_id)**. tile_id alone is ambiguous in region 09, which has four rasters. A missing or duplicate match is an error. It is recommended that result rows also store `cand_rank` directly; if they do, the stored value must equal the joined value.

**Algorithm.**
1. Assert that the retrieval fields are identical across all rungs in B.
2. If the window is empty (it must be empty in every rung): the derived row is the frozen empty-window row (`windowed_matcher.py:64-71`).
3. Let P be the set of rungs whose status is patch_similarity. If P is empty: the derived row is tile_center_fallback at the rank-0 candidate, with fine_inliers 0 and used_homography 0 (`windowed_matcher.py:105-111`). This row does not depend on B.
4. Otherwise, choose the winner as the lexicographic maximum over P of (fine_inliers, −rank, −position in B). Copy the winner's fields and set patch_context_scale = extent_px/1024, so S2 → 2.0 and S3 → 3.0.
5. Apply acceptance with the frozen `is_accepted('patch_20', row)`, then score with `scoring.score_row`.
6. Runtime of a derived bank is reported only, as the sum of the member rungs' verify_s plus one retrieval_s.

**A2 mapping.** This is offline and uses no truth fields.
- A config table maps each region to (g_r, AGL_r, b_r, j, bank). It records the sha256 of `reports/agl_height_audit.md` and of the GeoTIFF header values.
- Frame-level fallback: if |CSV height − region median CSV height| > 50 m, the frame uses the A0 bank. The median is over all frames in the region's CSV, not over the frames the caller supplies. Exactly 50 m does not fall back. CSV height is read from the region CSV, which is metadata.

**Required unit tests.**
- (t1) Equal inliers, same candidate, at S2 and S3 → S2 wins.
- (t2) Equal inliers, with S3's candidate ranked earlier → S3 wins.
- (t3) One rung has no plausible fit.
- (t4) No rung is plausible → the rank-0 tile centre.
- (t5) Empty window.
- (t6) Region-09 multi-raster join.
- (t7) The 50 m fallback boundary.
- (t8) The derived A0 equals the frozen `PatchVerifier.verify` bank result bitwise, on a synthetic raster with the stub model.
- (t9) The clamp at j = 2.

## 4. Population, outcomes, clustering

**Regions.**
- **06** is primary.
- **10** is descriptive: baseline 8 AC, all in frame 10_0142 (VERIFIED).
- **11** and **04** are the cross-region regions for Q-height.
- **05** is used for Q-shape only. It uses headline frames of 05 excluding ±6 frame numbers around its 10 pilot frames (349 frames), because those pilot frames are A1 selection data (resolves M5).

**Frames and attempts.**
- Headline frames only: pilot frames are excluded (`frame_exclusions.py`; list reconstructed 100/100).
- All nine attempts are kept, including empty windows as rejected.
- Denominators (VERIFIED): 06 = 334 frames / 3,006 attempts; 10 = 134 / 1,206; 11 = 580 / 5,220; 04 = 728 / 6,552.

**Outcomes.**
- Primary: AC at 100 m per attempt.
- Safety: AI per attempt.
- Secondary: rejection rate, AC at 25 and 50 m, and accepted precision (descriptive only, §8). Diagnostics: valid tokens, mutual matches, inliers, overlap fraction, truth-in-crop (offline only), runtime and peak RSS.

**Blocks (resolves M6).** These are prespecified and use no outcomes. Within a region:
1. Order headline frames by `num`.
2. Accumulate along-track distance from CSV lat/lon on a sphere with R = 6,371 km.
3. Start a new block when the cumulative distance would exceed 1,000 m, or when the step to the next frame is more than 500 m.
4. Merge any block with fewer than 5 frames into the preceding block.

Gaps left by pilot exclusions do not break blocks unless the step is more than 500 m. Approximate block counts before merging (VERIFIED by script): 06 = 23, 10 = 9, 11 = 77, 04 = 83, 05 (buffered) = 28. Sensitivities: 500 m and 2,000 m blocks, and 1 km × 1 km spatial grid cells (which handle repeat passes). All nine attempts of a frame stay in its block.

**Statistic.** d_b = AC_arm,b − AC_ref,b, the attempt-weighted rate difference in block b. The estimate is the attempt-weighted mean of d_b, which equals the pooled rate difference.

**Primary inference.**
- A cluster sign-flip randomisation test on the weighted d_b.
- Exact enumeration when there are ≤20 blocks; otherwise 200,000 Monte-Carlo flips with seed 20261119.
- Confidence intervals come from test inversion, at the family's level (§5): 96% for family P and 99% for family H.
- Non-inferiority tests shift d_b by the margin and are one-sided at α_family/2.
- **Pooled 11+04 statistic** (H4, H5): regions get equal weight. T = ½·Σ_{b∈11} (n_b/N_11)·d_b + ½·Σ_{b∈04} (n_b/N_04)·d_b. Signs are flipped jointly over the union of blocks, treating regions as independent.

**Sensitivity inference.** Wild cluster bootstrap-t (Rademacher, null imposed, 9,999 reps) and a percentile block bootstrap. Each report gives the number of blocks and the number of blocks with any AC in each arm.

## 5. Hypotheses: two families, each a fixed sequence (resolves M4 and C1)

Family-wise error is controlled at 0.05 by a Bonferroni split between two logically independent families. Q-height concerns different regions and a different contrast from Q-policy, so a failure in 06 must not block it.

The α split, α_P = 0.04 and α_H = 0.01, is prespecified from known design features rather than evaluation contrasts:
- 06 has about 22 blocks and sparse AC;
- 11+04 have about 159 blocks with high AC, so a 99% interval there is still narrow.

This choice used the known baseline AC levels, which §0 discloses.

Within each family, hypotheses are tested in order. After the first non-rejection, later hypotheses in that family are reported as estimates with family-level CIs, labelled "outside the sequence". Nothing is confirmatory (§0).

**Family P (06; α_P = 0.04, 96% CIs)**
- **H1:** AC(A1) − AC(A0) ≠ 0.
- **H2:** AI(A1) − AI(A0) < +0.01 per attempt. Non-inferiority, one-sided at 0.02.
- **H3:** AC(S1.33) − AC(S2) ≠ 0, single-scale at **equal budget**, one crop each. This replaces v2's A1 − K2, which was positive-leaning by construction because {S1.33, S2} is a superset of {S2}.

**Family H (11 and 04; α_H = 0.01, 99% CIs)**
- **H4:** pooled AC(A2) − AC(A1) ≠ 0 (pooled statistic as defined in §4). In 06 and 10, A2 = A1 by construction. In 04, A2 = A0, so the 04 component is A0 − A1, the effect of not shrinking at 539 m.
- **H5:** AC(A2) − AC(A0) > −0.02 in each of 11 and 04. This is an intersection–union test, one-sided at 0.005. In 04 it holds by construction and is reported as such.

**Descriptive, outside both families:**
- A1 − K2 (labelled "superset contrast") and K2 − A0 in 06;
- every contrast in region 10;
- the 11-only A2 − A1 contrast;
- Q-shape, M-controls and precision.

**Q-shape (descriptive, prespecified).**
- For each region in {06, 10, 05, 04, 11}, take the single-scale AC curve over L.
- E*_r is the rung with the highest AC. Ties go to the rung nearer S2. E*_r is undefined if the maximum AC is below 0.02.
- Report:
  1. the Spearman correlation between AGL_r and E*_r in metres, with an exact permutation p (5 regions or fewer);
  2. whether E*_r equals A2's lower rung or is adjacent to it;
  3. the anisotropy ratio a_r, as a covariate.
- Labels: "height-tracking" if Spearman ≥0.8 and E*_r spans ≥2 rungs; "constant optimum" if E*_r is the same in all defined regions; "mixed" otherwise.
- **Caveat (C5).** With n defined regions, the smallest exact two-sided p is 2/n!. That is 0.083 for n = 4 (likely, since 10 is probably undefined) and 0.017 for n = 5. A "height-tracking" label can therefore arise by chance. Q-shape never upgrades any other result.
- Height, region, camera (05 and 10 use the 3000×2000 camera) and scene are inseparable, so this is descriptive only.

## 6. Mechanism controls (all specifications fixed now)

M-GSD and M-TOL run only if H1 is rejected. Both are run on 06 and 10, single-scale, and compared against S2. M-ANISO has its own label-free trigger, given below.

**M-GSD.** Extent 1,366 px on a 294-pixel canvas (21×21 = 441 tokens). This gives 4.646 raster pixels per canvas pixel, about the baseline S2 value of 4.571, and a tolerance of 14 px, about 17.8 m.

**M-TOL.** Extent 1,366 px on a 448-pixel canvas with a tolerance of 20.99 px. This keeps S2's metric tolerance of about 17.5 m at g = 0.2735.

Interpretation: if S1.33 > S2 and M-GSD > S2, the gain does not require higher resolution. If M-TOL removes the gain, the stricter metric tolerance mattered.

**M-ANISO (C3; ground-square crop).**
- **Crop.** A raster window of extent_px rows × even(extent_px·a_r) columns, centred as frozen, resized to a 448 × 448 canvas. The canvas is then approximately ground-isotropic. Canvas-to-raster mapping uses per-axis px_per_canvas_px. Query, tolerance (14 px) and acceptance are unchanged.
- **Trigger.** The trigger is label-free and uses no evaluation outcomes. M-ANISO runs in every evaluated region with a_r ≥ 1.25 from the GeoTIFF headers, which means **10 and 11**.
- **Rungs.** In 11, the rungs that make up the H4/H5 banks: S1.33, S2, S3 and S4.5. In 10: S1.33 and S2.
- **When and how much.** It runs after the primary M4 ladder, whatever H1–H5 show. If the projected total exceeds 24 h, 11 is run on odd-numbered blocks only.
- **Analysis.** Descriptive. The 11-only A2 − A1 and A2 − A0 contrasts are recomputed with ground-square rungs. If the sign of the 11 A2 − A1 point estimate differs from the square-pixel version, the Q-height label is annotated "anisotropy-sensitive".

## 7. Decision tables (PROPOSED CRITERION; mutually exclusive, applied top-down, first match wins)

### Q-policy (06, A1 vs A0)

**Link to the hypotheses (C2).** Each table uses only its family's CIs. P2 and P3 hold exactly when H1 is rejected; P1's AI condition is the failure of H2. When H2 lies outside the sequence (H1 not rejected), "H2 not rejected" is still evaluated on its 96% one-sided bound and acts as a **conservative harm flag**. It can only withhold adoption; it never supports a claim. Q1 and Q2 hold only when H4 is rejected inside family H. Q3 is evaluated on descriptive, outside-sequence estimates and its label carries "(descriptive)". No label is attached to an unadjusted result.

| # | Condition (96% CIs) | Label |
|---|---|---|
| P0 | A0 has AC in fewer than 5 blocks, **or** A1 has AC in fewer than 5 blocks (each arm checked separately) | Inconclusive (sparse) |
| P1 | H2 not rejected (AI upper bound ≥ +0.01), or AC CI upper bound < 0 | Harm, so do not adopt |
| P2 | H1 rejected, CI lower bound > 0, and point estimate ≥ 0.20 | Policy gain; meets the +20 pp point target |
| P3 | H1 rejected, CI lower bound > 0, and point estimate < 0.20 | Policy gain below target |
| P4 | AC CI within (−0.05, +0.05) | No meaningful effect (informative negative) |
| P5 | Otherwise | Inconclusive |

Mechanism attribution, attached as a label to P2 and P3:
- if H3 is rejected with S1.33 > S2: "smaller extent better at equal budget";
- if H3 is not rejected and the descriptive K2 − A0 point estimate is > 0: "consistent with dropping S3 (descriptive)";
- otherwise: "unattributed".

### Q-height (11 and 04; 99% CIs)

Δ_11 and Δ_04 are the region-specific point estimates of A2 − A1. Δ_04 equals A0 − A1.

| # | Condition | Label |
|---|---|---|
| Q0 | H4 rejected positive, but Δ_11 and Δ_04 do not both exceed 0 | Region-discordant; no general height claim |
| Q1 | H4 rejected positive, Δ_11 > 0 and Δ_04 > 0, and H5 passes | Height-scaled rule preferred over a constant crop (metadata-height-informed, unvalidated; region-confounded) |
| Q2 | H4 rejected positive, Δ_11 > 0 and Δ_04 > 0, and H5 fails | Height rule beats the constant crop but harms relative to frozen; neither is adopted |
| Q3 | H4 not rejected positive, and the 99% lower bound of A1 − A0 is > −0.02 in both 11 and 04 | (descriptive) A constant smaller crop suffices; no support for height scaling |
| Q4 | Otherwise | Inconclusive |

Because Q1 requires concordance, region 04 (where A2 = A0) cannot carry Q1 on its own. Every label may also carry "anisotropy-sensitive" (§6).

**Region 10.** Report the 06 table labels computed on region 10 as descriptive only. With 9 blocks, the smallest exact two-sided p-value is 2/512. The +20 pp target applies as a point estimate in each of 06 and 10. No lower-bound ≥0.20 claim is made anywhere.

## 8. Estimability

**Precision.** A one-sided 95% lower bound of ≥0.95 needs at least 59 independent accepted units with zero AI (0.05^(1/59) = 0.950). There are about 23 blocks in 06 and 9 in 10. Frames are spaced about 60 m apart while a footprint is about 330 m, so neighbouring frames are not independent. Precision of 95% is therefore a **point target only**; safety is judged through H2.

Baseline precision (VERIFIED, headline frames): 06 = 0.7336 (336/458), 10 = 0.6667 (8/12, from 4 frames).

**Headroom (VERIFIED, headline frames).**
- Rejected fits within 100 m: 06 = 1,203, of which 804 have 15–19 inliers; 10 = 430, of which 100 have 15–19 inliers.
- Truth lies inside the window in about 0.86 of attempts, which caps AC.

## 9. M3 bounded pilot (engineering; no efficacy decision)

**Frames.**
1. Pilot frames of 01, 02 and 05: 30 frames, 270 attempts. Run all five ladder rungs plus a directly run A0 bank. These results feed A1 selection.
2. Pilot frames of 06, 10, 04 and 11: 40 frames, 360 attempts. Run the S2 and S3 rungs only. This is enough to derive A0, and A0 outcomes there are already known. Outcomes of other arms on these frames are not computed.

**Gates (all must pass).**
- **G-repro:** derived A0 equals stored rows. Exact for n_window_tiles, n_candidates, predicted_tile_id, geo_verify_status, fine_inliers, patch_context_scale, accepted and outcome; top_score and score_margin within |Δ| ≤ 1e-5; predicted position within 5 m (criteria as in PM R1).
- **G-derive:** derived A0 equals directly run A0 on 100% of the 270 attempts. Unit tests t1–t9 of §3.4 must already pass.
- **G-aniso-bounds:** on 5 pilot frames of 11 (S2 rung only, outcomes not inspected), the M-ANISO crop extents (rows × columns) and the per-axis canvas mapping are checked to round-trip pixel ↔ lon/lat within 1 raster pixel.
- **G-det:** two runs of 10 frames are identical apart from runtime.
- **G-bounds:** crop extents equal the specified pixels and are even; the GSD and tolerance in metres are logged.
- **G-leak:** policy inputs contain no truth fields.
- **G-cost:** measured wall-clock seconds per attempt per rung.

**Budget (HYPOTHESIS).** Frozen cost is 1.09 s wall per attempt for two crops at 6 threads (PM-measured). Assume about 0.55 s per rung-attempt, with larger rungs costing more I/O. The pilot is about 270×(5×0.55 + 1.09) + 360×1.09 ≈ 0.4 h wall, plus determinism runs; under 1 h in total. One job runs at a time (D4).

## 10. M4 size

M4 runs the five-rung ladder on headline frames of 06 (3,006), 10 (1,206), 11 (5,220), 04 (6,552) and buffered 05 (about 3,141): about 19,125 attempts in total.

At an assumed 2.75 s per attempt, that is about 14.6 h wall. Add about 1.3 h for M-GSD/M-TOL if triggered, and about 3.9 h for M-ANISO (11: 4 rungs; 10: 2 rungs), giving about 20 h. This estimate is optimistic and is **replaced by the M3-measured per-rung cost**:
- S4.5 crops read about 5× the pixels of S2;
- the retrieval-embedding cache rebuild for 5 regions is extra.

The envelope is 24 h wall, one job at a time.

**Prespecified reduction if the M3-measured cost projects more than 24 h:**
1. M-ANISO in 11 is run on odd-numbered blocks only.
2. Region 04 is reduced to odd-numbered blocks.
3. Region 05 is dropped.
4. Rung S4.5 is dropped outside region 11.

Derived A0 must reproduce the stored rows on 100% of M4 attempts. If more than 1% disagree, stop and report.

## 11. Known confounds and limits

- Height and region are inseparable.
- Region 11's CSV height looks like height above sea level (terrain about 1.8 km). An undocumented datum shift of tens of metres moves its b_r (3.50) across the 3.674 rung boundary. The Q-shape ladder is robust to this; A2 in 11 is not.
- The two cameras use an assumed k.
- **Ground-pixel anisotropy (C3).** Raster pixels are square in degrees, so a square crop is about a_r times longer north–south than east–west on the ground: 10 1.30, 11 1.28, 06 1.18, 04 1.17, 05 1.09. The query is roughly ground-isotropic, while RANSAC fits an isotropic similarity at 14 canvas px.
  - HYPOTHESIS (reviewer): the misfit grows with canvas radius, so it limits inliers more as the query fills more of the canvas, that is, in smaller crops. It is strongest in 10 and 11.
  - This varies with extent and region, so it confounds Q-shape and the region-11 component of H4.
  - It is handled by logging a_r as a covariate and by the label-free M-ANISO control (§6). It is not corrected in any primary arm, because the frozen pipeline has it.
- The 100 m truth tolerance reflects a CSV-to-map shift of roughly 100 m (`preregistration_v1.yaml:14-20`).
- Success would show an algorithmic sensitivity on these images. It would not show a footprint or flight-height effect.

## 12. Objection resolution

| Objection | Decision | Evidence |
|---|---|---|
| B1: A2 gain confounded with dropping S3; A4 = A0; A3 clipped | **Accept, redesigned.** Added the drop-3-keep-2 arm (K2). In v3, H3 becomes S1.33 − S2 (see v2-C1). A single-scale ladder is run and all banks are derived from it, which makes de-duplication automatic. Clipping is rounding to the nearest log rung, then clamping j to ≤1 (§3.3). A3/A4 are descriptive; wrong-scale information comes from the ladder (Q-shape). | Scale 3 in 06 gave 0 AC and 16 AI; in 05, 12 AI; in 10, 0 accepts (VERIFIED outcomes.csv). Derivation follows the loop order at `patch_verify.py:142-154`; G-derive gates it. |
| M1: units | **Accept.** Extents are in pixels. g_r comes from GeoTIFF headers using a fixed formula and table (§3.1), cross-checked against satellite_metadata.csv. | Header read in this session; anisotropy found (10: 0.228/0.297 m/px). |
| M2: outcome-informed; "confirmatory" | **Accept.** The confirmatory label is removed throughout. §0 states that all regions were seen and that the ladder, k and ρ are outcome- or development-informed. | `h1_protocol_v1.yaml:26`; review §M2. |
| M3: A2 − A0 cannot carry a height claim | **Accept.** H1 = A1 − A0 is primary. H4 = A2 − A1 is the height contrast, in regions where the two differ. Q-shape dose–response is prespecified. The region-11 datum confound is stated. | A2 = A1 in 06 and 10 (§3.3 table); `agl_height_audit.md` row 11. |
| M4: overlapping and gappy branches | **Accept.** Ordered first-match tables; numbered fixed sequence H1–H5. Reviewer's examples: 0.08 with CI [−0.02, 0.18] → P5; 0.04 with CI [0.01, 0.07] → P3. | §5, §7. |
| M5: pilot interleaving and buffer | **Modify.** A1 is selected on pilot frames of 01, 02 and 05 only, so no 06/10 pilot information is used and no buffer is needed there. A ±6-frame buffer applies to 05, which is evaluated for Q-shape. Selection is said to be driven by 01, 02 and 05. | Pilot AC: 01 = 38, 02 = 30, 05 = 24, 06 = 5, 10 = 0 (VERIFIED). |
| M5: "use the frozen AGL table, not new SRTM" | **Modify.** The tracked table (db32112) is primary. Per-attempt SRTM at the prior centre (D3a) is a zero-compute sensitivity analysis. | Rounding is invariant within 06 and 10 (§3.3). |
| M6: bootstrap undercoverage | **Accept.** Primary inference is the cluster sign-flip test with inversion CIs; wild cluster bootstrap-t and percentile bootstrap are sensitivities. Block rule is prespecified and block counts computed. | §4; block counts from the CSV-only script. |
| m1: GSD and tokens | **Accept.** Estimand named "extent + effective resolution jointly". M-GSD and M-TOL specifications fixed now. | §1, §6. |
| m2: per-attempt variation of A2 | **Resolved.** Region-level AGL is primary, so A2 is fixed per region; the per-attempt version is a sensitivity analysis. | §3.3. |
| Minor: s=2 dominance in 03/04/08; low sim_scale in 01/02/05 | **Accept.** The 06/10 signature is "scale 3 gives only AI" plus low sim_scale, which 01/02/05 share at intermediate AGL. This is hypothesis-generating and matcher-derived. | Accepted counts by context scale (VERIFIED). |
| Minor: tiles narrower than 1024 rows | **Accept**; corrects v0. | `tile_index.py:63-66`. |
| Minor: headroom included pilot frames | **Accept.** Headline-only values are used in §8. | Recomputed. |
| v2-C1: H3 positive by construction; the sequence blocks the height test | **Accept.** H3 is now the equal-budget S1.33 − S2 contrast. A1 − K2 is descriptive and labelled "superset". Hypotheses are split into family P (06; α 0.04) and family H (11+04; α 0.01) with Bonferroni across families, so a failure in 06 does not stop Q-height. | {S1.33, S2} ⊃ {S2}, and a max over more crops weakly raises accepts (`patch_verify.py:140-158`). Q-height uses different regions and contrasts. Block counts 22 vs about 159 justify the α split. |
| v2-C2: Q-table linkage, P0, pooled weights, concordance, 04 | **Accept.** Tables use family CIs; Q1/Q2 require H4 rejected; Q3 is labelled descriptive. P0 is checked per arm. Pooled H4 uses equal region weights, with within-region attempt weights and a joint sign-flip. A new row Q0 requires Δ_11 and Δ_04 to agree in sign, so 04 (A2 = A0) cannot carry Q1 alone. | §4, §5, §7. |
| v2-C3: anisotropy | **Accept.** Added to §11. a_r is a Q-shape covariate. M-ANISO is prespecified with a label-free trigger (a_r ≥ 1.25 from the headers → 10 and 11) and runs regardless of outcomes. | Header m_x/m_y (VERIFIED; reviewer reproduced): 10 0.767, 11 0.784, 06 0.850. |
| v2-C4: derivation engine gap | **Specified; implementation is assigned to worker-impl.** §3.4 defines inputs, the (raster_id, tile_id) rank join, tie-break order, fallback and clamp rules, and tests t1–t9, which gate G-derive. | Reviewer check (a); `windowed_matcher.py:64-71,105-111`. |
| v2-C5: SRTM truncation | **Accept.** j is clamped to ≤1, giving {S3, S4.5}, with clamp counts reported. A2-attempt is conditional on frame_agl.csv: the SRTM download was blocked and has not run. | Terrain p5–p95 for 11 (agl_height_audit.md). |
| v2-C5: geometric vs arithmetic mean | **Geometric mean everywhere.** worker-impl switches `raster_m_per_px` and logs both axes. Arms are fixed in pixels, so no arm changes. | `crops.py` currently averages arithmetically. |
| v2-C5: §0 statement on region 10; Spearman minimum p; 01/02 boundary | **Accept.** §0 corrected (10 had no S3 accepts). The 2/n! caveat is added to Q-shape. The 01/02 boundary is noted as decision-irrelevant. | outcomes.csv: 10's accepts were all at S2. |

## 13. Lock record and amendments

- **Lock (2026-11-18T13:43:31Z).** v3 is locked. Reviewer minors 3, 5 and 6 are fixed in the text above.
- **Engine minors.** Minors 1, 2 and 4 are engine work, assigned to worker-impl. None of them changes the science.
  - **Minor 1:** a tested `a2_bank_table()` that computes b_r → j → clamp, plus its provenance record. Without it, the region→bank specification must be hand-entered and checked by the reviewer against the §3.3 table.
  - **Minor 2:** `load_run` must raise on a duplicate (key, raster_id, tile_id), and must cross-check the diagnostics rank against the join.
  - **Minor 4:** M-ANISO rectangular-window crop support in `make_crop`/arms. This is needed only after M4.
  - Minors 1 and 2 must be closed before the M3 G-derive gate.
- **Amendments:** see below.

### Amendment A2 (2026-11-18T19:01:36Z). Fills analysis gaps A01–A13; no locked rule is changed.

**Outcome status at amendment time.** The M4 ladder run was still writing rows to `results/crop_policy_v1/m4/ladder/`. According to the orchestrator, and in my own actions, no M4 outcome had been read, summarised or inspected by anyone. I did not open that directory. The only inputs were the worker-analysis handoff (`.claude-local/agents/handoff_worker_analysis.md`) and the ambiguity list in `experiments/crop_policy_v1/analysis/protocol.py` (AMBIGUITIES). Item numbers follow the worker's IDs.

**A01 (p-values). Accepted, with additions.**
- Two-sided tests:
  - With ≤20 blocks, use exact enumeration including the identity flip, with p = #{|T*| ≥ |T|}/2^B.
  - Otherwise use Monte Carlo with p = (1 + #{|T*| ≥ |T|})/(R + 1) and R = 200,000.
- One-sided non-inferiority tests (H2, H5): flip the margin-shifted block differences and use the matching one-sided count. For H2, p = (1 + #{T* ≤ T})/(R + 1) on d_b − 0.01. For H5, p = (1 + #{T* ≥ T})/(R + 1) on d_b + 0.02. Without the +1 when enumeration is exact.
- Comparisons use a tolerance of 1e-12, so floating-point ties count as "≥".

**A02 (flip generation). Accepted.** `numpy.default_rng(20261119).integers(0, 2, size=(R, n_blocks))`. The same matrix is reused for every contrast and every inversion grid point with that block count, so CIs are deterministic.

**A03 (CI inversion). Accepted.**
- Scan outward from the point estimate in steps of 0.002, using the A02 flips, until the first rejection.
- Bisect to 1e-9 between the last non-rejected value and the first rejected value.
- Endpoints that never reject are reported as clipped at ±1.

**A04 (blocks). Accepted.** This is the literal reading of §4:
- Cumulative distance is measured from the first frame of the current block.
- Steps across pilot gaps are great-circle distances.
- A block with fewer than 5 frames merges into the preceding block, even across a >500 m break.
- A small first block merges into the following block.
- Merged counts are 06 22, 10 9, 11 76, 04 82, 05 21.

**A05 (sensitivity blocks and bootstraps). Accepted.**
- 500 m and 2,000 m schemes reuse the A04 rules.
- 1 km grid cells use an equirectangular projection about the region mean, with no merging.
- The percentile block bootstrap and the wild bootstrap each use 9,999 replicates with seed 20261119.
- Pooled 11+04 resampling is stratified by region.

**A06 (25/50/100 m). Accepted.** These are AC rates per attempt at ≤25, ≤50 and ≤100 m, using the unchanged acceptance rule. Error quartiles among accepted attempts are descriptive.

**A07 (A3/A4). Accepted.** The same >50 m CSV-height fallback to A0 applies. A rung index above j = 1 clamps back to the A2 bank (as already stated in §3.3 for region 11), and the clamp is flagged.

**A08 (M-GSD/M-TOL trigger). Accepted.** The trigger is H1 rejected in either direction, which is the literal text of §6. The trigger is evaluated only after the H1 analysis.

**A09 (Q-shape). Partly changed.**
- **Ties:** a tie goes to S2 if S2 is among the tied rungs. Otherwise it goes to the smaller extent, flagged "tie_equidistant". This accepts the worker's choice; exact ties are improbable.
- **"E*_r spans ≥2 rungs" means the range of rung indices, max(j) − min(j) ≥ 2, across the defined regions.** It does not mean two distinct rungs. Reason: estimated heights from 293 to 778 m imply about 2.4 rung steps, and the A2 rule itself spans j = −1 to 1. A one-step spread is too weak to call "height-tracking". *Code change required.*
- E* in metres = extent_px × g_r. Accepted.

**A10 (descriptive CI levels). Accepted and generalised.**
- Contrasts in 06 and 10: 96%.
- Contrasts in 11 and 04, including Q3 and 11-only: 99%.
- Everything else, including 05 and the M-controls: 95%.
- Q-shape reports point estimates only. *Code change required if 95% is not already the default.*

**A11 (rejection vs CI). Accepted, with a conservative precedence rule.**
- "Rejected" means p ≤ α, with α two-sided for H1, H3 and H4 and one-sided α/2 for H2 and H5.
- Decision rows evaluate both conditions as written. If the p-value and the CI disagree, the row requiring both is **not** matched, so evaluation falls through to later rows. The disagreement is flagged.
- *Code change required if disagreement is only flagged now.*

**A12 (H5; anisotropy). Accepted.**
- "H5 passes" means both regional non-inferiority tests are rejected (intersection–union test). In 04, A2 = A0 on every frame, so that component is recorded as "pass (identical by construction)" and is not computed.
- "Anisotropy-sensitive" is reported as "pending M-ANISO" until the prespecified M-ANISO run (§6) finishes. The final report must then evaluate it.

**A13 (identical by construction). Accepted. It also corrects a sentence in §5.**
- Two arms are identical by construction only if they list the same members on every frame of the region.
- Because A2 falls back to A0 on frames whose CSV height deviates by more than 50 m, §5's "In 06 and 10, A2 = A1 by construction" should read: "A2 = A1 except on fallback frames".
- In 06, A2 − A1 is therefore reported descriptively as "differs only on k fallback frames", untested and outside both families.
- A contrast that is zero on every attempt without being structurally identical is reported as "empirically zero".
- *Code change required:* add the "fallback-only difference" label and k.

### Amendment A3 (2026-11-19T09:12:36Z). Operationalises the §6 interpretation sentences; no locked rule is changed.

**Disclosure.** Before this amendment was written, the orchestrator relayed unreviewed point tallies of the M-GSD/M-TOL run for 06 and 10 to the research lead. The definitions below were therefore fixed **after** those tallies were seen. They are post hoc operationalisations of the prespecified §6 sentences and are descriptive only. They feed no decision row and are outside both hypothesis families.

**Scope.**
- Contrasts: M-GSD − S2, M-TOL − S2, M-GSD − S1.33 and M-TOL − S1.33.
- Regions: 06 and 10, each separately; no pooling across regions.
- Outcomes: AC and AI per attempt; precision is descriptive.
- Inference: 95% CIs (amendment A2, item A10) from sign-flip inversion with the §4 blocks and the A01–A05 rules, with a bootstrap sensitivity. Report the number of blocks with any AC in each arm. If fewer than 5 blocks have any AC, label the contrast "sparse" (expected in region 10).

**Labels.** These are the only interpretive sentences permitted:
- **"Gain does not require higher resolution":** S1.33 − S2 and M-GSD − S2 both have 95% lower bound > 0. Always add the caveat "M-GSD also has fewer tokens (441 vs 1,024) at a fixed 20-inlier threshold; resolution and token count are not separated".
- **"Part of the gain is associated with resolution or token count":** additionally, M-GSD − S1.33 has 95% upper bound < 0.
- **"M-TOL removes the gain" (the stricter metric tolerance mattered):** M-TOL − S2 has 95% upper bound ≤ 0. Otherwise the label is "M-TOL does not remove the gain".
- **AI change under M-TOL** is reported, using M-TOL − S1.33 for AI.
