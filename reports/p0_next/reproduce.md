# Reproducing the Swiss input audit

Run from the project root on the Lexar SSD. The project uses Python 3.14 and [the localization requirements](../../requirements-localization.txt). The following commands use the separate rasterio packages installed locally in `build/p0_next/deps`. In a clean environment, install the [additional pins](../../requirements-p0-next.txt) into that directory, for example with `.bootstrap/bin/uv pip install --python .venv/bin/python --target build/p0_next/deps --no-deps -r requirements-p0-next.txt`.

## Verify this instance

```sh
export PYTHONPATH="$PWD/build/p0_next/deps"
.venv/bin/python -m scripts.p0_next.seal
.venv/bin/python -m scripts.p0_next.smoke
CMBL_SLOW=1 MPLCONFIGDIR="$PWD/build/matplotlib" .venv/bin/python -m unittest discover -s tests -v
```

Check the lock itself against a trusted copy. The verifier hashes the private custody records, image samples, maps, raw surveys, geospatial inputs, model configuration, requirements files and the development lock. It compares installed package version numbers and machine architecture. The [smoke test](../../scripts/p0_next/smoke.py) uses generated pixels at a synthetic coordinate origin. It verifies the entire feature, forecast and patch localization path without loading a study image. The full test suite also exercises historical development code. Do not interpret a missing-input skip as validation.

[Source copies](../../build/p0_next/UAV-P0-Swiss-Evidence/) are organized by project-relative path. Their `SHA256.json` contains file hashes. The sources have location metadata and are **for the custodian only**. The raw HEIG-VD files reside under `datasets/raw/p0_verified/heig`, IGN records under `datasets/raw/p0_navigation`, and Swiss grids under `datasets/raw/p0_verified`. Large data, photos, joined positions, keys and study maps remain outside Git. The copies are on the same physical SSD, so a failure of that drive can affect both.

## Reconstruct in a separate workspace

Preserve the locked workspace. The source copies, the two earlier [development and reservation stores](../p0/reproduce.md), pinned DINOv2 cache, [model selection and frozen parameters](../p0/transfer.md) and matching environment are needed. The repository alone lacks those inputs. If the raw survey files are already available, restore their relative paths from the source folder in the reconstruction workspace. Otherwise use the acquisition commands below. They require network access. The same commands verify cached source files when present.

```sh
export PYTHONPATH="$PWD/build/p0_next/deps"
.venv/bin/python -m scripts.p0_next.heig_fetch --photos
.venv/bin/python -m scripts.p0_next.navigation_fetch
.venv/bin/python -m scripts.p0_next.elevation_fetch
.venv/bin/python -m scripts.p0_next.elevation_lidar --with-orthos
.venv/bin/python -m scripts.p0_next.overview
```

HEIG-VD is fixed to revision `790f565a0c3fe2099549206edab87d764ca42e5a`. Verify Git blobs and large file hashes. Preserve the provider's inventory in the source bundle for byte identity. IGN6 uses a complete ZIP. IGN8 is limited to five archive ranges for the calibration and navigation checks. SWISSIMAGE uses seven complete core tiles and 114 surrounding GeoTIFF prefixes containing all 20 cm overview blocks. The [STAC file](../../configs/p0_next_ortho.json) pins the provider's whole objects. For HTTP ranges the reader checks status, extent, length and server-reported parent checksum. The [prefix manifest](../../configs/p0_next_overviews.json) fixes the exact retrieved bytes. A prefix does not verify unread parts of the parent object. All inputs have a second local digest in the source inventory.

```sh
.venv/bin/python -m scripts.p0_next.yverdon
.venv/bin/python -m scripts.p0_next.navigation
.venv/bin/python -m scripts.p0_next.navigation_check
.venv/bin/python -m scripts.p0_next.elevation_check
.venv/bin/python -m scripts.p0_next.elevation_registration
.venv/bin/python -m scripts.p0_next.elevation_coverage
.venv/bin/python -m scripts.p0_next.mosaic
.venv/bin/python -m scripts.p0_next.mapcheck
```

For an exact private replay restore the original `build/p0_next/custody` and run `.venv/bin/python -c 'from scripts.p0_next.custody import prepare; prepare(check=True)'` before the seal verifier. This reconstructs every image byte, event selection, location, opaque key, uncertainty and draw and compares them with the staged files. A new private key would produce a different instance. The initial study used `scripts.p0_next.custody` once and `scripts.p0_next.seal --create` once. Both refuse to replace the lock. The source archive contains neither the key nor the private attempt files.

## Evaluation remains closed

The forecaster receives exactly twelve numeric fields from one map query. The localizer receives only raw untagged samples and one prior, radius and map index. The custodian must supply an ordinary RGB array with no filenames and no preceding or following attempts. Generate the map descriptors directly from the verified map and frozen CPU model in tile order. Use a separate process with no access to ledgers, raw archives, other priors, photo and flight IDs or the key. The code narrows those interfaces. Local files and Python objects do not prove process isolation.

Any future evaluation needs its own controlled handoff. Check the trusted seal first. Read the expected attempt roster separately from the private inventory and require exact unique IDs in all result files. Record the complete forecasts and their digest before acquiring any fixes. An execution error is a missing outcome. Treat only actual rejections as zeros. Apply the [decision rule and sensitivity analysis](protocol.md). This work does not execute that handoff or report a test score.
