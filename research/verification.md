# Verification guide

## What the checks establish

The analyses answer different questions. Repeating the computations on the same evidence adds no independent geographic observations.

| Analysis | Scope |
|---|---|
| [Frozen P0–P3 replay](replay/README.md) | All 45 jobs and 180 comparisons passed, including 12 with recorded timing, path or provenance differences. This replay passed 623 study tests and six scorer tests. Swiss predictions and outcomes were already recorded. |
| [Fresh development run](mac/final_run/README.md) | All 59,868 outcomes agreed with the archive. Excluding 97 pilot photographs left 58,995 scored attempts. Both predictor refits reproduced the original predictions and fold metrics. |
| [Swiss sensitivity](swiss_sensitivity/README.md) | A post hoc analysis resamples whole photographs and preserves equal site weights. Its ranges condition on the two observed surveys. |
| [First paired matcher comparison](second_matcher/README.md) | The first 48 development photographs supplied 432 paired attempts from three groups. One region supplied every RootSIFT acceptance. |
| [Expanded matcher comparison](extension500/README.md) | The supplementary design selects 500 additional photographs in five Chinese development groups for 4,500 paired attempts. These are separate from the 48 original photographs. The comparison supplies no new Swiss evidence. |
| [Regional analysis](regional/README.md) | The score decomposition and geographic reweighting use fixed predictions and existing aggregates. No test images were reopened. |
| [Delayed feedback](feedback/README.md) | The controlled comparison replays acceptance decisions and policy choices in China and Switzerland. The public checker verifies aggregate arithmetic and source rates. |
| [Three new US regions](unseen/README.md) | A separate implementation checked 720 histories and 4,870 fields. A fresh driver repeated only the three opening matches using the same frozen localizer. The public check verifies the published summary, local locks and model inputs. |

## Public verification

Use Python 3.10 or newer. The following checks require no study images. The distribution checks require Git, and the historical scan needs a complete public clone. See [the distribution record](distribution.md) for what it inspects.

```sh
python3 -B study.py check
python3 -B study.py tables
python3 -B research/feedback/verify.py
python3 -B research/feedback/test_decision.py
python3 -B research/feedback/test_swiss.py
python3 -B research/unseen/verify.py
python3 -B research/regional/audit.py | cmp - research/regional/results.json
python3 -B research/regional/test_regional.py
(cd research/regional && shasum -a 256 -c SHA256SUMS)
python3 -B research/swiss_sensitivity/audit.py
python3 -B research/second_matcher/table.py
python3 -B research/extension500/table.py
python3 -B research/mac/final_run/audit.py
python3 -B research/check_distribution.py --history
(cd research/mac/final_run && shasum -a 256 -c SHA256SUMS)
(cd research/replay && shasum -a 256 -c SHA256SUMS)
(cd research/second_matcher && shasum -a 256 -c SHA256SUMS)
(cd research/swiss_sensitivity && shasum -a 256 -c SHA256SUMS)
(cd research/extension500 && shasum -a 256 -c SHA256SUMS)
python3 -B -m unittest discover -s research
python3 -B -m unittest research.replay.test_audit
```

The first command verifies the [143-file manifest](inputs.sha256), the separate feedback and US study manifests, earlier P1 and P2 entries and regenerated Tables 1–5. It reconstructs the Swiss bounds and development decision intervals. The matcher scripts check both sets of regional counts and averages. The Mac audit checks the 180-entry registry and the two predictor refits against public aggregates and recorded digests. Follow the individual analysis links above for the additional uncertainty and matcher checks.

For the wider test suites, use the [locked environment](../requirements-p3.txt) on the original platform.

```sh
python -B -m unittest discover -s research/feedback
python -B -m unittest discover -s research/mac
python -B research/second_matcher/test_second_matcher.py
python -B -m unittest scripts.p1.review.test_outcomes
python -B scripts/protocol/verify.py --only env,frozen_config,workflow
python -B -m unittest discover -s tests
```

The workflow suite checks public pilot counts by region and exercises the exclusion routine on fixtures. Checking the exact 100-photo membership requires the withheld pilot prediction table. The separate test in `tests/test_private_exclusions.py` verifies its digest and keys in controlled storage. Without those inputs and two other private P1 fixtures, three tests skip. The contracts verifier treats skipped tests as incomplete.

## Review checkout

For a smaller working directory dedicated to paper review, start a separate clone. This materialises the analyses, reports and the two source modules required to reproduce the article tables. The complete history remains available locally. The US verifier checks original source hashes, so use a full working tree for that command. No private study material is needed.

```sh
git clone --no-checkout https://github.com/ts42a/CMBP-For-UAV-localization.git uav-review
cd uav-review
git sparse-checkout set --no-cone '/README.md' '/.git*' '/LICENSE' '/DATA_STATEMENT.md' '/reports/' '/research/' '/configs/' '/results/' '/study.py' '/scripts/p3/tables.py' '/scripts/localization/integrity.py'
git checkout main
python3 -B study.py tables
python3 -B research/regional/test_regional.py
```

This view supports the paper tables and aggregate analyses. For the full manifest check, contracts, image processing or development work, restore the rest of the checkout with `git sparse-checkout disable` before running the checks above. The full manifest verifier deliberately fails if required files are missing.

## Controlled source and evidence

The original study checkout stays separate. Public source history has been filtered. Original commit identifiers in historical checks refer to the restricted source. Set `ARCHIVE` to the root of a private Git checkout retaining the original full edition and `STUDY` to the original controlled workspace. Set `DEST` to an unused private directory outside the public release. These commands use local files only.

```sh
python3 -B study.py check --history "$ARCHIVE"
python3 -B study.py check --ssd "$STUDY"
python3 -B study.py size --history "$ARCHIVE"
python3 -B study.py restore "$DEST" --history "$ARCHIVE"
```

The historical check verifies 292 source files, 334 [original inputs](../reports/p3/reproduction.source.json) and 32 P2 source pins. These sets overlap. The SSD check verifies both copies of the 180 archived and replayed artifacts. The size comparison counts Python, C++ and shell files at the current committed revision against the original full edition. Restore verifies and writes the original source and supporting input files without the private Git database or experimental outputs. Keep the restored files private. The [custody guide](../reports/p3/custody.md) describes additional data required for a full replay.

Six earlier checks still lack original pilot outcome, feature, embedding or regional GPU records. The earlier [Mac diagnostics](mac/README.md) and the fresh run cannot certify those original files or establish absolute field accuracy. Leave the Swiss matching and reserve evaluations closed.
