# Rebuild the article from the supplement

The supplement is self-contained for the five tables, six figures, equations, references and Word article. No map, photograph, model, network request or private key is needed after installing the software. **Leave the historical launchers and Swiss broker closed.** A separate [controlled replay](reproduction.md) checks the calculations upstream of these aggregates.

## Check the release

Start with the three delivered files and the separate `SHA256SUMS` in the same directory. Check the file digests against a trusted copy of the release record. The first sixteen hexadecimal characters of the ZIP digest are also in its filename. Extract the supplement into a new empty directory.

```sh
set -eu
shasum -a 256 -c SHA256SUMS
mkdir supplement
unzip -q UAV_Study_Supplement_*.zip -d supplement
cd supplement
shasum -a 256 -c SHA256SUMS
shasum -a 256 -c reports/p1/SHA256SUMS
shasum -a 256 -c reports/p2/SHA256SUMS
```

The ZIP has a fixed member order and timestamps. It contains its own manifest of every other member. The [source inventory](reproduction.source.json) identifies the prior study code and configurations used in the clean replay. Additional article code and documents are covered by the ZIP manifest. The [packager](../../scripts/p3/package.py) checks the prior source and evidence pins, rejects links and unexpected input names and refuses to overwrite an existing archive. Local permissions alone cannot protect against a deliberate rewrite by the owner. Preserve the separate digest.

## Generate the tables and figures

Use CPython 3.14.8 on arm64 macOS for the numerical lock. Use two distinct environments so that the authoring tools keep their own XML dependencies. The commands use Python's standard environment manager. The recorded analysis installation used uv with the same locked wheels.

```sh
set -eu
python3.14 -m venv .science
.science/bin/python -m pip install -r requirements-p3.txt
.science/bin/python -m pip check
mkdir -p build/p3/mpl
export MPLCONFIGDIR="$PWD/build/p3/mpl"
.science/bin/python -B -m scripts.p3.tables --output build/p3/tables.json
cmp reports/p3/tables.json build/p3/tables.json
.science/bin/python -B -m scripts.p3.verify --tables-only
.science/bin/python -B -m scripts.p3.figures
.science/bin/python -B -m unittest discover -s tests -p test_p3_article.py
```

| Article | Supplied evidence |
|---|---|
| Table 1 | [Comparison](comparison.csv) and [source assessment](literature.md) |
| Table 2 | [P1 evaluation](../p1/evaluation.json) and [probability bands](calibration.csv) |
| Table 3 | [Paired development scores](../p1/dev_metrics.csv) |
| Table 4 | [Radius counts](cohorts.radius.csv) and [coverage](cohorts.coverage.csv) |
| Table 5 | [P2 operating counts](../p2/operating.csv) at 100 m |
| Figure 1 | [Rounded group means](regions.csv) and P1 frame counts |
| Figure 2 | [P1 chronology](../p1/procedure.md) drawn by [the figure program](../../scripts/p3/figures.py) |
| Figures 3 and 4 | Five probability bands per site or group in [the calibration table](calibration.csv) |
| Figure 5 | [Relative offsets](examples.json) and [selection rule](cases.md) |
| Figure 6 | [Development replay](../p1/dev_curves.csv) with [random expectation](../p1/dev_random.csv) reported separately |

## Generate the manuscript

The reference build used CPython 3.12.14, the [authoring pins](../../paper/p3/requirements.txt), Arial, Times New Roman and Cambria Math. DejaVu Sans used by Matplotlib is supplied with the library. The editor verifies the table values before assembling the document. The [independent file checks](../../scripts/p3/verify.py) compare all 266 Word table cells, six embedded images, equations, reference targets and declaration text with the supplied sources. They also reconcile the two uncertainty settings, cohort counts, calibration bands, wrong-fix accounting and half-budget rates.

```sh
python3.12 -m venv .writing
.writing/bin/python -m pip install -r paper/p3/requirements.txt
.writing/bin/python -B -m scripts.p3.manuscript
.science/bin/python -B -m scripts.p3.verify
```

The result is `output/pdf/P3/UAV_Localization_Transfer.docx`. For a PDF, open the new document in a compatible Word processor and export all 16 A4 pages. The reference renderer was LibreOfficeDev 26.8.0.0.alpha0 on arm64 macOS. To use a local LibreOffice command-line installation, run the following on the newly generated file only.

```sh
soffice --headless --convert-to pdf --outdir output/pdf/P3 \
    output/pdf/P3/UAV_Localization_Transfer.docx
```

Renderer versions and fonts can change line breaks. PDF metadata includes the creation time, so compare rendered pages as well as text. The delivery checksums refer to the supplied files. A re-export can have a different PDF digest.

## From study inputs to these aggregates

The [clean reproduction record](reproduction.md) and [custody guide](custody.md) document the separate access-controlled route. The [original data statement](../../DATA_STATEMENT.md) links to UAV-VisLoc. The [model manifest](../../configs/dinov2_artifacts_v1.json) pins the [DINOv2 implementation](https://github.com/facebookresearch/dinov2/tree/7764ea0f912e53c92e82eb78a2a1631e92725fc8) and weight checksum. The [artifact downloader](../../scripts/localization/download_model_artifacts.py) documents how to obtain these separately. The [development reconstruction](../p0/reproduce.md) explains ledger repair and the rejected alternatives. The [Swiss source guide](../p0_next/reproduce.md) and [references](literature.md) identify the survey releases, control files, terrain products and map grid. The [P2 procedure](../p2/reproduce.md) covers the retrospective comparisons. Historical relative links can point to custodian-only inputs or reports outside this extract.

On an authorized copy, the [cohort program](../../scripts/p3/cohorts.py) resolves ambiguous crop coverage by repeating retrieval on Chinese development photos. Its cached mode verifies the earlier private [coverage receipt](cohorts.receipt.json). The [display program](../../scripts/p3/evidence.py) checks existing roster, forecast and adjudication digests before aggregating. It cannot train or match. For an isolated regeneration use the commands in the private replay record. Keep private data and restored files out of the supplement.

The P1 execution already consumed both Swiss surveys. Use only the recorded input verifier and final scorer against the existing ledgers. There is no authorization to repeat matching, fill missing rows, change the endpoint, use other reserves or retune on Swiss labels.
