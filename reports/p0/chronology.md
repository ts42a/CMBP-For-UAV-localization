# P0 chronology and early-label access

**The archived early-flight claim fails.** In the saved v1 split, 1,389 of 3,203 evaluation images preceded a support capture in every one of the 200 random 20-frame draws. In 22 cases a pool image in a different region also lay within 300 m of an evaluation centre. These are frame counts. The audit reproduced the historical seeds and checked the release timestamps and positions without reading outcome columns or training a model.

A prospective split planner now enforces delayed label availability before the forecast. **No prospective score is available.** The release supplies local capture strings with no timezone, synchronized clock evidence, forecast log or measured label delivery times. All seven groups have already been used for development.

## Reproduce the metadata audit

From the repository root with the project environment, run

```sh
.venv/bin/python -m experiments.recal_v1.splits --audit-recorded --corrected
.venv/bin/python -m unittest discover -s tests -p 'test_recal*.py'
```

The raw audit also works without `--corrected`. The optional sensitivity requires the verified publisher update and motion controls used by [alignment.py](../../scripts/p0/alignment.py). Both modes write private files under `build/p0/chronology/`. The raw report is `summary.json`. The sensitivity adds `corrected_summary.json`. These files contain input digests, temporal and distance margins, frame counts, available budgets and hashes of the corresponding role tables. No predictor or OOF cache is used.

The manifest and release CSVs agreed on 6,774 photo identifiers, numbers, timestamps and positions. Region 07 had 30 malformed dates and was excluded. The original pilot selection was reconstructed and checked against a digest of the 100 pilot keys outside region 07. This leaves 6,644 recorded frames. Region 06 has one adjacent reversal in number order. The raw timestamp on photograph 93 precedes the timestamp on 92 by 36 minutes 53 seconds.

## Recorded-clock simulation

For this diagnostic only, assume the local clocks agree, labels become available 60 seconds after capture, and forecasts occur one second before capture. Use `--delay-seconds` to vary that hypothetical label delay. All counts below use the default. The location buffer uses WGS84 geodesic distances between recorded image centres. Its scope excludes any inference about shared footprints or identical map tiles.

| Development group | Later flight | Later-flight evaluation | Pooled continuation | Continuation with adjusted poses |
|---|---|---:|---:|---:|
| G1 | 01 to 02 | 1,061 | 1,745 | 1,745 |
| G2 | 03 to 04 | 728 | 1,378 | 1,378 |
| G3 | Single flight | 0 | 357 | 357 |
| G4 | Single flight | 0 | 239 | 233 |
| G5 | Single usable flight | 0 | 62 | 62 |
| G6 | 08 to 09 | 756 | 1,684 | 1,684 |
| G7 | Single flight | 0 | 519 | 519 |
| **Total** | | **2,545** | **5,984** | **5,978** |

All three later-flight groups support budgets of 0, 5, 10, 20 and 50. The shortest simulated interval between the final available support label and an evaluation forecast is 77,949 seconds. The minimum later-flight distance is 1,715.06 m. In pooled continuation the corresponding minima are 2 seconds and 300.19 m. Pooled continuation permits forecasts in the original flight. The two columns overlap and must be analyzed separately. Region 03 informed localizer development.

### Region 06 association sensitivity

The alternative pairs photographs 93–178 with pose records 99–184. It omits photographs 179–184 because the association remains unresolved. The recorded time, centre and derived forecast and availability times move together. Pilot status stays with the photograph. After pilot exclusions 83 frames change pose, six are removed and 6,638 remain. The change reduces G4 continuation to 233 evaluations, with a 95-second minimum margin and 303.26 m minimum distance. G4 has no later flight, so later-flight evaluation counts stay unchanged. This is a sensitivity to image-to-record association. Absolute location and clock accuracy still require independent evidence.

## Offline replay using verified records

The [planner](../../experiments/recal_v1/splits.py) takes pilot-free, adjudicated frame dictionaries. Each must carry `group`, `region`, `filename`, globally unique `flight_id`, `lat`, `lon`, `capture_utc`, `forecast_utc`, and `label_available_utc`. Supply timestamps as ISO strings with explicit zones. The caller must verify the clock, flight identities and positions, document the label source and cost, and record actual label availability. An offset string alone cannot prove synchronization. The release simulations have a distinct schema and cannot be passed through as verified records.

```python
from experiments.recal_v1.splits import build, plans

rows, coverage = build(validated_frames)
by_group = plans(validated_frames)
```

- If the final photograph is filtered, supply `flight_last_capture_utc` from the unfiltered roster on every retained record for that flight. Otherwise the last included capture defines the boundary. The recorded-time simulation carries this information from all original release rows before pilot exclusions. The last photos of 01, 03 and 08 are pilots, 4, 4 and 6 seconds later than the final included capture. Enforcing those boundaries did not change any assignment. This offline boundary does not demonstrate actual flight closure.
- Forecast must precede capture. Labels can become available only at or after capture. Invalid records, duplicate frame keys, ambiguous clock offsets, conflicting groups and overlapping first flights cause an error.
- Use the first 50 captures of the earliest flight as a fixed support pool, or that whole flight if shorter. This replaces the old fraction of eventual flight length. Reserve a six-frame gap after the pool. A later-flight evaluation must also come from a subsequent flight. The optional `later_flight=False` sensitivity permits the same flight and pools captures in chronological order across the group.
- The latest availability in the entire pool must be **strictly before** each retained forecast, including when capture times tie. In later-flight replay the forecast must also follow the last capture of the earlier flight. Exclude every evaluation centre within 300 m of any pooled centre, across all regions. Never relax the buffer. Groups with no evaluation yield no plan.
- Each feasible budget gets the chronological support prefix and the same evaluation frame keys. Read only the chosen support keys for target fitting. At budget zero there are no local labels. Keep all perturbations of a frame together and distinguish simulated attempts from a single observed update. Keep identifiers and adjudication fields out of model features. Join evaluation outcomes after freezing predictions.
- `analysis.py` and `historical_splits.py` require explicit `--historical-v1` for historical reproduction. The archived analysis accepts only its original split digest. Its outputs go under `build/p0/historical_v1/`. The previous protocol and historical results remain available as a record of the failure.

The [offline updater](../../experiments/recal_v1/prospective.py) uses evaluation locations and capture logs to determine eligibility after the flight. Its coverage is a retrospective subset. It takes a single budget per call and never requests evaluation labels. The prior mapping and label callback both take a single `(region, filename)` key.

```python
from experiments.recal_v1.prospective import predict

probabilities = predict(validated_frames, frozen_source_priors, read_support_label, budget=20)
```

## Single-query forecast before capture

Call `forecast_one` at forecast time, before the new image is captured. It accepts a scalar source probability, a group and flight ID, two timestamps, a budget and a closed prior flight's fixed support set and label reader. There is no query identity, capture log, image, location or outcome in this interface. Record each forecast before joining later evidence. Apply spatial buffers only in the offline evaluation.

```python
from experiments.recal_v1.prospective import forecast_one

p = forecast_one(earlier_events, read_event, closed_utc=prior_flight_closed,
                 forecast_utc=now, group=site, flight_id=current_flight,
                 source_prior=frozen_probability, budget=20)
```

Each frozen `SupportEvent` contains only an opaque event ID, group, earlier flight ID, capture time, label availability time and source probability. The caller must fix the complete support set before the new forecast and attest to the earlier flight's closure. The function rejects mixed groups, same-flight support, duplicate IDs, tied captures, capture at or after closure, and closure at or after forecast. It validates **every** selected label's recorded availability strictly before the forecast before requesting any observation. Missing, tied or late availability on the selected prefix stops the forecast. Unselected labels never reach the callback. The live rule checks the first B observations only. The replay checks the entire pool to hold the comparison population fixed across budgets.

Both paths require a source model and probabilities frozen independently of target outcomes. At budget zero they return the original evaluation probabilities unchanged and never call the label reader. For positive budgets they clip probabilities to [0.000001, 0.999999] before taking logits, fit one intercept per group with a zero-centred normal prior of standard deviation 1.5 and unit observation weights, and add it to evaluation logits. An infeasible replay group returns no forecasts. Simulated label vectors and failed fits are rejected.

The tests exercise the updater only with synthetic observations, including a callback that fails on any unselected key. The release audit supplies no observed updates. Source model provenance, the truth of each observation and the external clock evidence remain caller responsibilities.
