# Independent check of the Chinese development replay

**Passed for the archived development data.** A separate reviewer recomputed the [model](dev_models.md) and [navigation](dev_navigation.md) summaries from numeric development records without importing P0 or P1 code. The review used no Swiss or reserved-site records, predictions, maps or images. It makes no assessment of the two-site result or absolute reference accuracy.

- The [P0 transfer lock](../../configs/p0_transfer_lock.json) hashes and development artifact checksums matched. The portable manifest digest matched after excluding the machine-specific image path. The 6,774 original photographs reduced to 6,652 after excluding flight 07 and the disputed 92 photographs of flight 06. Removing 97 remaining pilot photographs from scoring left 6,555 photographs and 58,995 draws. All labels matched acceptance and recorded distance at the inclusive 100 m threshold.
- Refitting geometry and texture logistic regressions with the frozen outer and inner groups and solving the pooled calibration intercept independently gave a maximum probability difference of 0.000000414 after rounding up. Equal-group Brier was 0.250000 for 0.5, 0.282047 for prevalence, 0.280331 for geometry and 0.261686 for texture. The raw boosted model with extended geometry and texture reproduced 0.244270 in a separate refit. Its post hoc rank cannot change the frozen comparison.
- All 714 group and flight metric rows, 42 model summaries, 294 group scores and 294 omitted-group scores agreed. The other exploratory models were checked from stored predictions. Precision scenarios, 30 timing window tile counts and timing medians agreed. Timing was not remeasured.
- Independent ranking and fallback calculations matched 552 policy rows, 18 paired contrasts and nine random selection summaries. At half the attempts and 100 m, the equal-group texture advantage over geometry was 0.4414 percentage points. Omitting one group gave −0.3842 to +1.1480 points. All upper limits for the change in wrong fixes per attempt exceeded zero.

The reports now clarify the order of exclusions and the five accepted fixes exactly at 25.000 m in the rounded records. All 13 development unit tests passed. Run the [independent verifier](../../scripts/p1/review/dev.py) from the project root with the development cache present. The original script, logs and checked file digests remain in the local, Git-ignored directory `build/p1/qa/dev/`.

```sh
PYTHONPATH=build/p0_next/deps .venv/bin/python -B scripts/p1/review/dev.py
PYTHONPATH=build/p0_next/deps .venv/bin/python -B -m unittest discover -s tests -p 'test_p1_dev*.py'
```
