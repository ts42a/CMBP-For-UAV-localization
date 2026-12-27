# Direct registration of region 06 development photographs to Sentinel-2

## Plan recorded before consulting the flight log or comparing any positions

Use only pixel values from 344 raw region 06 JPEGs in filename order and the
three locally cached Sentinel-2 L2A red chips. The chip footprint supplies a
coarse search area. Neither flight metadata nor any study map, model output,
or evaluation label enters the search. This is a retrospective development
check. The interval of interest (93–184), ±12 alternatives and plausible
230–400 m image widths were supplied in advance.

Use SIFT correspondences and RANSAC similarities on consecutive images. Split
at weak joins (<12 inliers) or turns (>40 degrees), then partition each run
evenly into disjoint groups of at most 11 images. Build a local mosaic per
group. Predict dark water from low red texture and green dominance. Match
local contrast in the red channel over all chip locations that contain the
template, all headings and a width grid extending beyond the supplied range.
Use separate searches for each date and for a horizontally reflected version
of each mosaic. Use only SCL classes 4, 5, 6 and positive red pixels. Require
at least 80% usable weighted support. Refine a short list from the coarse
grid at full resolution.

A date passes when the best normalized score is ≥0.43 and exceeds both the
best retained remote alternative (>80 m away) and the best mirrored match by
at least 0.055. A group passes with at least two passing dates agreeing in
centre (≤40 m), heading (≤6 degrees) and width ratio (≤1.08). Use the largest
pairwise-compatible subset, breaking ties by average score. Reverse the
actual and reflected roles to measure spurious acceptances. Repeated dates
share terrain and processing, so this is a stability screen, not independent
replication or a calibrated probability of correctness.

Save all image-only results before loading the CSV. Compare the median
accepted-date projection of each raw image centre with its recorded location
and with records at filename offsets −12 and +12. Use identical available
photos for all three options. Report aggregate distances for the target and
both outside ranges, along with group-level sensitivity, date disagreement
and paired differences with an assumed 50 m registration perturbation per
photo. Two radial errors can change in opposite directions by up to 100 m
in difference. This sensitivity assumption is not an accuracy bound. No
alignment to the log, clock sorting, translations or rotations are fitted.
Centres of projected photographs may differ from aircraft positions. Do not
interpret the test as survey evidence or as corrected labels.

## Reproduction and interpretation

Run from the checkout root with the development JPEGs, log and three
region 06 chips already present. No map download is performed.

```sh
.venv/bin/python scripts/p0/direct.py
.venv/bin/python scripts/p0/direct_assess.py
.venv/bin/python -m unittest discover -s tests -p 'test_p0_direct.py'
```

The first command writes private candidate coordinates to ignored
`build/p0/direct/candidates.json`. Only the second command reads the log.
It writes aggregate values to `build/p0/direct/summary.json`. Dates come
from Sentinel-2 tile T49SCR on 2024-02-17, 2024-04-12 and 2024-12-30.
The SHA-256 of the plan above, including its final line break and excluding
the blank line before this section, was
`8c67866e30a30ecf71b9a847287519b64940790af277ca8ea472fe32c0c99086`.
This records the within-session sequence of work and carries no external
preregistration or timestamp guarantee.

The matcher uses reduced JPEGs with orientation metadata disabled and
pixel-centred similarity transformations. The templates are local mosaics
with feathered edges. Both inputs use local red contrast over approximately
60 m. The score is the weighted cosine similarity after centring the
template. Missing satellite values contribute zero and the full template
norm is retained. On the 20 m search grid the method evaluates 36 headings
and seven widths from 215 to 420 m. Full-resolution refinement covers six
spatially separated coarse candidates per date and orientation, with 2.5°
and 3% steps. The remote competitor is the best retained refined competitor,
so the separation check can miss alternatives that failed coarse selection.
Coordinates use EPSG:32649 at each 10 m pixel centre. There is no independent
subpixel adjustment.

## Findings

**The accepted photos in the disputed interval disagree with their
same-filename log positions by hundreds of metres.** Their positions fit log
entries roughly six filenames later. Both surrounding control sets strongly
favour the same filename. The result covers three accepted strips from two
visual passes. It cannot establish an exact correction or interval endpoints.

The image-only procedure finished before the log was opened. Its candidate
file had SHA-256
`96ee046b506fb16fb6f2f03a0aa2fa18d5441ab910a3e72428d98f040302d45e`.
Ten of 33 strips passed, representing 105 of 344 photographs. Zero of 33
reflected strips passed the reversed test. Three accepted photos near the
end of the file series lacked one or more comparison rows, leaving 102
paired observations. The log reader uses `filename`, `lon` and `lat` only,
interpreting the latter two as WGS84 degrees. Offset +k compares photo i to
the CSV record for filename i+k, in numerical filename order. No assumption
about chronological order is needed.

### Prespecified comparison

Distances are Euclidean metres between the estimated image centre and the
projected CSV position. Entries give medians. Counts use the same paired
support at every offset, with accepted strips divided by strips containing
at least one eligible photograph.

| Filename range | Strips | Photos | −12 | Same filename | +12 | Median / max date spread |
|---|---:|---:|---:|---:|---:|---:|
| 1–92 | 2/8 | 22/80 | 719.4 | 10.8 | 718.6 | 4.4 / 11.1 |
| 93–184 | 3/9 | 32/92 | 965.9 | 351.0 | 359.3 | 10.6 / 23.6 |
| 185–344 | 5/15 | 48/148 | 717.0 | 19.5 | 693.6 | 10.0 / 25.6 |

Date spread is the greatest pairwise separation between accepted dates
for each photograph. A strip crossing a range boundary contributes to the
denominator of both ranges. All 70 accepted controls favoured the original
log position over both endpoints by more than 100 m. Neither tested endpoint
gave close agreement for the target. Its median paired difference, nominal
minus +12, was −10.3 m and ranged from −40.8 to +9.9 m when dropping each
strip in turn. For −12 the difference was −666.2 m, ranging from −719.3 to
−379.2 m. Giving each strip one vote by taking the median of strip medians
gave 349.6 m nominally for the target.

### Exploratory integer offsets

After seeing the three primary comparisons, I examined every integer offset
from −12 to +12 on the same frozen observations. The full 25-offset arrays
are in the local aggregate summary. Selected median distances in metres are
shown below. The +6 value was identified through this sweep.

| Filename range | 0 | +4 | +5 | +6 | +7 | +8 | Best offset by strip |
|---|---:|---:|---:|---:|---:|---:|---|
| 1–92 | 10.8 | 240.1 | 299.8 | 359.8 | 419.8 | 479.8 | 0 for 2/2 |
| 93–184 | 351.0 | 116.3 | 59.6 | 21.0 | 65.6 | 124.9 | +6 for 3/3 |
| 185–344 | 19.5 | 235.1 | 291.9 | 350.8 | 409.3 | 468.7 | 0 for 5/5 |

Among the 32 accepted target photographs, 27 had their smallest distance
at +6. At that offset 28 were within 50 m and the 90th percentile was 59.8 m.
Under the original association none was within 50 m and the 90th percentile
was 368.6 m. The controls gave 70/70 within 50 m nominally and 0/70 at +6.
For the target the median paired improvement at +6 was 329.6 m. It exceeded
100 m for 31/32 photographs. For all 70 controls, staying at zero improved
the distance by more than 100 m compared with +6.

Deleting each accepted target strip in turn retained a +6 minimum, with
median paired improvements of 309.4–338.9 m. Selecting one passing date per
strip in all 27 combinations also retained +6, with 324.5–330.7 m median
improvements. All corresponding control checks favoured zero. Under an
assumed 50 m perturbation of each location, each median distance can change
by at most 50 m. On that conservative screen, offsets +4 through +7 remain
unexcluded for the target. This is a sensitivity analysis without a
probability interpretation.

### Limits

The accepted target observations comprise 10 photographs from 93–135,
22 from 136–178 and none from 179–184. There was no accepted coverage of
93–98 or 173–184. Nearby photos overlap, relative poses share matches and
different dates see the same terrain. The three target strips cannot be
treated as 32 independent trials. Most strips failed the screen, which
favours distinctive terrain. The reflected controls do not exclude
systematic errors shared across dates. Local planar mosaics, terrain
relief, viewing angle, changes in water and vegetation, coarse pixels and
the distinction between aircraft and image centres all affect agreement.
These observations support a local association problem. They do not
identify its cause, validate replacement labels, establish timing errors
or justify shifting the complete flight.
