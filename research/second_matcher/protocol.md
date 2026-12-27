# Second matcher diagnostic plan

The design was fixed locally before measuring this additional matcher. Previous development and Swiss results were available. This is a retrospective diagnostic with no independent time stamp. It does not amend the original protocol, use any Swiss image, or reopen a held-out site.

## Sample

Take three distinct development groups in UAV-VisLoc. Use regions 01, 05 and 11 from G1, G3 and G7 respectively. These span the first, middle and last part of the numbering and avoid localizer tuning group G2, disputed flight 06, excluded region 07 and the multi-raster case. These are convenience choices. In each region remove all historical pilot frames, order the remaining images by ascending SHA-256 of UTF-8 text `second-matcher-v1|RR|filename` with filename breaking ties, and take the first 16. No replacement for a failure. Stop on missing inputs.

Use the existing deterministic prior generator with seed 20260927, radii 100, 300 and 1000 metres, and three draws per radius. Include all 432 attempts, including empty windows. Compare with the archived post-quarantine DINOv2 outcomes and group-held-out M1_texture fixed-effects probabilities on precisely those keys. Read both outcome tables only after committing the new matcher's estimates to disk. Never tune a parameter on this sample.

## Image matching

Use the original 1024 pixel satellite tiles with stride 512. Admit tile centres by the same local metric circle as the frozen matcher. Reject empty windows. Take the bounding rectangle of the admitted tiles, and allow feature centres only in their union. Resize the query to long edge 768 and the map rectangle to at most 1536, preserving aspect ratio. Use grayscale OpenCV SIFT (contrast threshold 0.02, maximum 1200 query and 5000 map keypoints), L1 normalisation and elementwise square root. Find the two closest map descriptors per query descriptor by exhaustive Euclidean distance. Require first distance below 0.80 times second distance. Keep the closest match per map keypoint and unique query and map positions.

Fit a 2D similarity from query to map with OpenCV estimateAffinePartial2D, RANSAC radius 4 resized map pixels, 2000 iterations, 0.99 confidence and ten refinement iterations. Require at least six inliers, inlier fraction at least 0.15, scale in [0.06, 6] and a transformed query centre in the allowed tile union. Use pixel centres when undoing resizing. Reject if any requirement fails. No DINO retrieval, flight height, heading, truth or previous estimates enter the image matcher. Pin OpenCV to one CPU thread, turn off OpenCL and reset its RNG seed to 20261226 at each fit. Perform a known-transform positive control and an empty-window test. Do not vary the matcher after seeing outcomes.

## Comparisons

A success is an accepted position whose WGS84 geodesic error is at most 100 m. Report acceptance, correct and wrong accept counts, the joint success table and the paired success-rate difference (RootSIFT minus DINOv2). Also report each fixed forecast's Brier reduction relative to 0.5, namely 0.25 minus mean squared error, and the change in reduction. Higher reduction favours the model. The same probabilities are scored twice for this sensitivity check. They were trained against DINOv2 outcomes and are not learned probabilities of RootSIFT success.

Give each sampled region equal weight and each attempt within region equal weight. Calculate descriptive 95% percentile intervals with 10,000 stratified paired photograph resamples, NumPy default_rng 20261226, shape (10000, 3, 16) in region and hash order. Retain every photograph's nine attempts together and pair both matchers in each draw. Report intervals by region and for the equally weighted mean. These conditional intervals omit between-region uncertainty and possible dependence between neighbouring photographs. Do not infer a universal failure, a Swiss replication, significance, or individual component effects. Acceptance rules and search implementations differ. No result replaces a frozen endpoint.
