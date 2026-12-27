# Reserve photogrammetry surveys

**Acquisition only, 20 December 2026.** Boverbreen, Norway and Wards Hill, England are two reserve geographies. Neither is cleared for scoring or counted toward the primary study. The audit reads survey records, archive directories and JPEG headers. It never displays photographs, decodes pixel arrays, aligns images or calls the localizer. The earlier UAV-VisLoc reserve is separate.

## Boverbreen

Isfort, Elias and Maas released [Boverbreen Glacier, 2022–2025](https://doi.org/10.5281/zenodo.24742622) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Their README identifies the Norwegian RTK correction service as the source for the surveyed control network and specifies ETRS89 UTM zone 32N. The archive includes two terrestrial laser scanning surveys, their registration reports and four UAV point clouds. Those products were inventoried, without processing their data.

| Year | Survey control rows | RINEX and trigger log pairs | Events and listed JPEGs | JPEGs checked | Observations dated 1980 |
|---|---:|---:|---:|---:|---:|
| 2022 | 14 | 4 | 502 | 42 | 0 |
| 2023 | 12 | 4 | 918 | 28 | 2 |
| 2024 | 12 | 6 | 1,758 | 1 | 3 |
| 2025 | 11 | 3 | 1,287 | 1 | 0 |

The sample comprises the complete first part of 2022 and 2023 and the first image of the first part of 2024 and 2025. The first 2023 header showed an oblique camera. We therefore retained the small 2022 sequence for a near-nadir example. This metadata-based selection precludes interpreting these particular flights as randomly sampled. The first three years used a DJI Phantom 4 RTK and the last a DJI M3E. The 2022 table records 14 FIX solutions with lateral RMS entries of 0.015–0.016 m. The 2025 header uses semicolons and the rows use commas. The reader preserves the source bytes and handles each separately.

Within each part the event index agrees with the sequence of JPEG suffixes in the directory. All 4,465 MRK entries carry the flag `50,Q`. The audit also obtained 31 binary logs, 17 RINEX observation files, three navigation files and 14 signature files. It did not authenticate DJI signatures. Five observation files start with an epoch dated 1980, outside the exposure intervals. Never use those start values to set the flight date. Every recorded trigger has a pair of consecutive normal RINEX epochs 0.2 seconds apart bracketing its GPS time.

The surveyed points could anchor an independent check if their image observations and control roles were established. The archive supplies coordinates without a separate table of marked pixels. The [Norwegian imagery service](https://www.geonorge.no/nib) restricts its orthoimage web services. We did not obtain an independent high-resolution reference map with confirmed use rights. The site's repeated surveys span changing glacial terrain and form one geographic group.

## Wards Hill

Mills, Peppa, Alma’Amari, Davidson, Goodyear and Penna released the [EuroSDR RPAS benchmark](https://doi.org/10.5281/zenodo.10059050) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The survey description identifies independently surveyed checkpoints at Wards Hill Quarry. The Phase 2 directory lists three Phantom 4 RTK sequences of 430, 38 and 32 JPEGs. We sampled the final compressed stream, which contains the final 15 photographs of the third sequence followed by the associated binary logs, signature, RINEX observation file and MRK file. All 32 entries carry `50,Q` and have adjacent 0.2-second observation brackets. The 15 checked camera headers report −70° pitch.

**Control association is unresolved.** The workbook matches the publisher's MD5. Station labels occupy A2–A60. Numeric coordinates occupy rows 3–61, with coordinate headings in row 2. Counting 59 entries on each side would miss this mismatch. We left the workbook unchanged and made no station-to-coordinate assignment. A query against the [Environment Agency vertical photography index](https://environment.data.gov.uk/KB6uNVj5ZcJr7jUP/ArcGIS/rest/services/Vertical_Aerial_Photography_Catalogues/FeatureServer/0) over the surrounding kilometre square returned no tile. This tests one catalogue only.

## What remains unverified

For all sampled JPEGs the XMP reports focal length, optical centre, dewarping parameters and gimbal angles. Compared with the corresponding MRK entries, absolute coordinate differences were below 0.0000001° per axis and 0.02 m in height. Both metadata copies may come from the same receiver. This checks association and transcription only. Neither the antenna trajectory nor timing at the physical shutter has independent validation here.

A physical image-centre reference would still need a validated time convention, GNSS solution, antenna-to-camera transform, camera and distortion model, attitude, surface intersection and independent checkpoint residuals with uncertainty. Ground-control RMS alone cannot bound the error of a projected image centre. No local-label availability times have been established.

The [2024](https://doi.org/10.48436/yzk5x-49910) and [2026](https://doi.org/10.48436/mfggz-ync51) TrackDrone records include highly relevant survey descriptions. TU Wien's record API returned restricted file access for both. No request or registration was submitted. The [USGS Sesuit Marsh survey](https://cmgds.marine.usgs.gov/catalog/whcmsc/SB_data_release/DR_P1EPMT7Y/2024021FA_Sesuit_Aug2024_Metadata.faq.html) describes GNSS processing of the lidar trajectory and separately documents interpolated telemetry for the camera geotags. It was not used to establish exposure timing.

## Reproduction

The [reader](../../scripts/p0_next/survey.py) uses the ignored `datasets/raw/p0_survey/` cache. A clean acquisition requests 878,448,845 bytes excluding HTTP overhead and retries. The reader checks pinned directory and workbook hashes, CRCs for sampled archive members and a combined SHA-256 over all named range digests. The two full archives were not downloaded, so their whole-file checksums were not verified. No raw observations or imagery are included in version control.

```sh
.venv/bin/python -m scripts.p0_next.survey --fetch
.venv/bin/python -m scripts.p0_next.survey
.venv/bin/python -m unittest discover -s tests -p 'test_p0_next_survey.py' -v
```
