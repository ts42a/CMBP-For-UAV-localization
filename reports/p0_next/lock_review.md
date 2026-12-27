# Swiss input lock review

**20 December 2026. The reviewed inputs agree with the closed [version 2 lock](../../configs/p0_next_lock.json).** Its SHA-256 is `1cf658f72d1dc8e5c25e87f68b666c71c2ff116615f74577803282471aa1f4e7`. I used metadata, hashes and synthetic inputs only. I did not inspect or decode study imagery or run study matching, forecasting or scoring.

## Integrity and completeness

I recomputed all 79 listed software and development file hashes, checked the predecessor lock, Python, architecture and 12 package versions, and verified the canonical digest of the 256-entry evidence manifest against the source pin. I reconstructed the 158-entry private digest using the recorded map and RGB hashes and freshly computed metadata and key hashes. Both digests matched. The [separate audit](independent.md) covers large-file verification. I did not rehash the imagery, originals or copies.

The revised [map check](../../scripts/p0_next/mapcheck.py) records the map SHA-256 and the [seal](../../scripts/p0_next/seal.py) compares it to the product manifest. This closes the reported gap between map checking and initial sealing. I verified 25 Yverdon photos and 110 Vufflens photos, unique source and sample hashes, and all nine radius and draw combinations per photo across 1,215 unique attempts. The lock and custody records agree on zero support labels and closed outcome access.

## Coordinate and coverage checks

The mosaic uses outside edges, a single half-pixel displacement for sampling and north-up rows. Tile centres and the patch-to-map conversion use continuous edge coordinates consistently. On a 33 × 33 lattice including the outer edges, the smallest sampled margins inside the LV95 source rectangles were 59.52 m at Yverdon and 51.01 m at Vufflens. I recomputed coverage for every prior. After allowing for the search radius and the largest crop half-width of 1,536 pixels, the least extra room was 9,103.56 pixels at Yverdon and 8,939.24 pixels at Vufflens. Coverage alone does not establish registration accuracy.

One inherited detail in [query rotation](../../scripts/localization/patch_verify.py) concerns OpenCV integer pixel centres. Rotating around half the width and height instead of half the last pixel index shifts image content by up to √2 resized query pixels at 180°. This follows from applying the rotation minus the identity to (0.5, 0.5). Keep the frozen localizer unchanged and treat that displacement as part of its prediction error. It does not imply a corresponding shift of the survey references.

## Conditions for a future evaluator

All 19 [synthetic contract tests](../../tests/test_p0_next_contract.py) passed after revision. The forecast accepts exactly 12 numeric covariates. The localizer clears its per-attempt cache on entry and exit, including failures. The revised [index builder](../../scripts/p0_next/blind.py) generates tile embeddings in order from the map and CPU embedder and rejects externally supplied arrays. Additional synthetic checks confirmed tile order and rejection of zero, nonfinite, non-unit and incorrectly shaped output.

The [adjudicator](../../scripts/p0_next/adjudication.py) implements the inclusive endpoint, paired ambiguity bounds and equal site weights. The revised code rejects removal of a whole photo from all three inputs and checks exact site sizes. A separate evaluator must still check exact IDs against the verified roster, reject duplicates before forming dictionaries, isolate each attempt, enforce the pinned model and configuration, and seal all forecasts before releasing fixes. Execution failures invalidate the pair. Local checksums provide neither an external timestamp nor proof of independent custody. **Outcome access remains closed under the [protocol](protocol.md).**
