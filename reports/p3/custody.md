# Custody of the development evidence

The local, read-only archive contains **319 files** and a machine-readable index. It is stored in `build/p3/private` under its SHA-256 with the suffix `.zip`. Do not put the ZIP, its index or restored files in a release. The [data statement](../../DATA_STATEMENT.md) explains the access restrictions. This is a local integrity record with no third-party deposit, external timestamp or guarantee against deletion.

## What can be checked

| Records | Contents |
|---|---|
| Source and reference | Inventory, 6,774-photo ledger, recorded capture times, reference decisions, controls, registration results, pilot selection and seven-group split |
| Attempts and predictions | Historical outcomes and full-precision priors, coordinate repair records, original, quarantined and reassigned features, frame heights, quality flags, prediction tables, calibration parameters and rejections |
| Development comparisons | Crop candidate lists and outcomes, paired comparisons, navigation replay, recorded-clock roles, support probabilities, historical split, delayed forecasts, failed fits, metric scores and completion receipts |
| Reproduction | Configuration files, seeds, original run manifests and timestamps where recorded, plus keyed crop coverage, case selections and their receipt |

The private `DEVELOPMENT.json` lists project-relative paths and SHA-256 values. Its `stored_sha256` entries have corresponding ZIP members. The 2,891 `external_sha256` entries identify 10 tile embedding arrays, four attempt-level embedding arrays and the result, correspondence and completion files for each of 959 metric replay photos. These remain in place and require separate retention. A missing external file fails verification. No photographs, map rasters, weight files, reserve-site observations, Swiss rows or executable binaries enter this archive. Research code and aggregate results are supplied separately.

## Verify and recover on the original SSD

Use Python 3.14 from the project root. Compare against this recorded digest before relying on the archive.

```sh
D=726169101003d07be4498f6ac1ebf061eca96118d13123384e108493a0e115a8
.venv/bin/python -B -m scripts.p3.custody verify "$D"
.venv/bin/python -B -m scripts.p3.custody roundtrip "$D"
```

The first command checks the digest, exact membership, ZIP contents and current copies of all stored and external files. The second additionally restores the stored records in a temporary private directory and hashes them again. Codex checked the attempt keys and outcome labels across the three development branches. The original, quarantine and association tables contain 60,696, 59,868 and 60,642 attempts before excluding pilots from scoring. The association sensitivity excludes six photos with unresolved records. All 59,796 coverage keys matched the historical nonpilot attempts.

Two builds produced the same 938,852,747-byte file. The round trip matched every file. The owner-only directory has mode 0700 and the ZIP has mode 0400. File permissions can be changed by the owner. Keep the trusted digest separately.

For recovery after loss of a working file, run `.venv/bin/python -B -m scripts.p3.custody restore "$D"`. The command checks the archive independently of the working data, then writes only stored records into a new `build/p3/private/$D.restored` tree. It refuses an existing destination. Recreate the ZIP with `.venv/bin/python -B -m scripts.p3.custody build` on a complete installation. Changes yield a different digest or a failed receipt check. Existing archives are never overwritten.

The [clean reproduction record](reproduction.md) lists the additional inputs needed for statistical replay. For scientific regeneration, work in a separate copy with the appropriate source access, original caches and matching software. Follow the [P0 reconstruction](../p0/reproduce.md), [P1 development fits](../p1/dev_models.md#reproduction), [P2 replay](../p2/reproduce.md) and [P3 coverage analysis](../../scripts/p3/cohorts.py). The ZIP alone cannot rerun localization. Stored capture times retain the original clock limitations.

## Separate Swiss custody

Swiss data remain under the [P1 procedure](../p1/procedure.md). The [published score receipt](../p1/evaluation.json) records SHA-256 `19bb479a55146f9f2534dfe971c16d0d0c6195f662c78e53983fa737bc086c2d` for fixes and `edbef6c2168e463b7f3cb940e7764617d2664cb9f63710e1159696a729f5db30` for adjudication. The [forecast receipt](../p1/forecast_receipt.json) supplies the separate forecast digest below. The archive tool never opens those ledgers. Only the authorized custodian can perform these [existing checks](../p1/README.md#evidence-on-the-ssd) on the completed installation. Do not repeat prediction or matching.

```sh
export PYTHONPATH="$PWD/build/p0_next/deps"
.venv/bin/python -B -m scripts.p0_next.seal
.venv/bin/python -B -m scripts.p1.score --forecasts-sha256 af11b7fa85b4a9ff3e1e5a05d0066fc40c58a1dd690d763021576536ce60e610
```
