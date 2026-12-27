# Independent verification of P1

**Passed.** The independent calculation reproduced every aggregate in the [Swiss evaluation](evaluation.json) and found no discrepancy in the [reported results](evaluation.md). The reviewer worked in a separate agent context on the same SSD. The timestamps are local UTC records. They provide no third-party proof of custody.

## Before matching

The [preflight](../../scripts/p1/review/preflight.py) checked the P0 pin, all 79 frozen file hashes, Python, architecture, 12 package versions, the canonical 256-entry source inventory, DINOv2 weights and 157 DINOv2 Python files. Across both sites and the four actual worker roles, macOS denied all 90 forbidden file opens and allowed all 22 intended ones. The reviewer used no study pixels. The evaluator performed the large-file integrity checks.

The [custodial checker](../../scripts/p1/review/check_gate.py) verified the execution pin, code and procedure hashes, descriptor digests, two roster digests, unique keys and all nine draws for each of the 135 photos. It independently rebuilt each search window on the 512-pixel lattice and reduced the pinned texture table. The [arithmetic subprocess](../../scripts/p1/review/scalar.py) received only 12 numeric values per request. It checked the coefficient and selection files, summed standardized terms, clipped in log-odds space and applied the calibration using the hyperbolic tangent identity. Its file profile denied access to the rosters and forecasts. This checks the arithmetic given the descriptor tables. It does not regenerate map pixels or descriptors.

All 225 Yverdon and 990 Vufflens rows matched the [forecast receipt](forecast_receipt.json). Window counts and the 0.5 comparator agreed exactly. The maximum absolute probability difference was 7.78 × 10⁻¹⁶ rounded up, below the 10⁻¹¹ check tolerance. Both locks specified zero support labels. At the beginning and end of this check the run directory contained only the three forecast files and no adjudication was present.

## After scoring

The [map receipt](map_receipt.json) closed at 21:08:23 UTC on 20 December 2026. The [execution lock](../../configs/p1_execution.json) followed at 21:09:10. Forecasts ran from 21:09:40 to 21:09:53. The [independent receipt](forecast_review.json) was written at 21:10:19, 153.69 seconds before matching began. Matching ran from 21:12:52 to 22:08:29. Both receipt copies matched their private originals byte for byte. Repeating the independent forecast check after scoring reproduced its original receipt.

The [outcome checker](../../scripts/p1/review/outcomes.py) was written and tested on synthetic data before seeing any fixes. It imports no study matching or scoring code. It joined the 135 selected survey records to the roster by source digest, reprojected their LV95 centres, recomputed uncertainty from recorded components and reconstructed all 1,215 seeded priors. Each forecast, fix and adjudication file covered the exact roster once. This review checks the numeric records and does not repeat image matching or field surveys.

All 1,215 WGS84 distances converged within five Vincenty iterations. Maximum disagreement with the scorer was below 9.24 × 10⁻⁹ m. The nearest accepted fix to any of the four decision boundaries was 16.66 m away. At both 5 m and 10 m sensitivity, all label sets and rejection reasons agreed. There were 1,180 fits below 20 inliers, 35 accepted fixes, seven successes, 28 accepted errors beyond 100 m, zero ambiguous rows and no recorded software failures.

The checker evaluated the paired difference of squares for each possible shared label using exact fractions. Each draw carried weight 1/(18 × site photo count) in the two-site comparison. The lower and upper contrasts coincided at both radii. Constant loss minus texture loss was −0.202895 at Yverdon and −0.216717 at Vufflens, giving **−0.209806** with equal site weights. Both omission checks agreed. The score therefore favoured the constant at both sites.

## Repeat the checks

Use the original private SSD workspace and [environment](../p0_next/reproduce.md) from the repository root. The three arguments to `check_gate.py` are the execution pin, forecast digest and independent receipt digest. Providing all three rechecks the existing receipt without writing forecasts, starting matching or accessing the fixes. The original pre-match check used only the first two arguments to create `build/p1/qa/forecast-verified.json` once. The last command verifies the completed result against the fix and evaluation digests.

```sh
export PYTHONPATH="$PWD/build/p0_next/deps"
.venv/bin/python -B scripts/p1/review/preflight.py
.venv/bin/python -B scripts/p1/review/check_gate.py --mock
PIN=895f4bc1a4a07ec9ec726531d5d114b9053770d2002eefa765f2e75e7c5ba968
F=af11b7fa85b4a9ff3e1e5a05d0066fc40c58a1dd690d763021576536ce60e610
QA=65d508968ddf808443afc6979f54a5ecee688e270bed0ca38b99e9b24f2a2b9f
.venv/bin/python -B scripts/p1/review/check_gate.py "$PIN" "$F" "$QA"
cmp reports/p1/forecast_review.json build/p1/qa/forecast-verified.json
cmp reports/p1/map_receipt.json build/p1/static/receipt.json
.venv/bin/python -B -m unittest -v scripts.p1.review.test_outcomes
FIXES=19bb479a55146f9f2534dfe971c16d0d0c6195f662c78e53983fa737bc086c2d
SCORE=3add7ebe334eceee6e4b0488786fa7832fc79abfdbf36a7d7776df8208a843a8
.venv/bin/python -B -m scripts.p1.review.outcomes "$FIXES" "$SCORE"
```

The [development review](dev_verification.md) covers the Chinese data separately. Rerunning its archived verifier from the durable script reproduced the original log byte for byte. All 17 checksums in `build/p1/qa/dev/verified.sha256` matched.
