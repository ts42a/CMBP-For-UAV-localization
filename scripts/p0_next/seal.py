"""Create once or verify the local Swiss input lock. Never authorizes scoring."""

import argparse
import hashlib
from importlib.metadata import version
import json
import platform
from pathlib import Path
import shutil

from . import elevation_fetch as height, heig_fetch as heig, navigation_fetch as nav
from . import (
    ortho_fetch as ortho,
    overview,
    custody,
    elevation_coverage,
    elevation_lidar,
    mosaic,
)
from .custody import PRIVATE, WORK, MAPS, ROOT, cohort, ledger, require, digest
from dino_embedder import verify_model_artifacts

PIN = ROOT / "configs/p0_next_lock.json"
OLD = ROOT / "configs/p0_transfer_lock.json"
OLD_SHA = "ae2bdb08da50a8a30c7fa7b372992f051c4c763d61964f3eb05d58564948392a"
BUNDLE = WORK / "UAV-P0-Swiss-Evidence"
ENV = (
    "numpy",
    "scipy",
    "pandas",
    "opencv-python",
    "torch",
    "torchvision",
    "scikit-learn",
    "pillow",
    "pyproj",
    "tifffile",
    "rasterio",
    "PyYAML",
)


def sha(file):
    with file.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def manifest(files, relative=ROOT):
    return {p.relative_to(relative).as_posix(): sha(p) for p in sorted(set(files))}


def fingerprint(records):
    return digest(
        json.dumps(
            records, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    )


def sources():
    yield nav.DATA / "ign6XL.zip"
    yield from (nav.DATA / k for k in nav.METADATA)
    yield heig.OUT / "p4rtk_yverdon_2020.json"
    yield heig.OUT / "0045.sha256.json"
    for k in json.loads((heig.OUT / "0045.sha256.json").read_text()):
        yield heig.OUT / Path(k).relative_to("datasets")
    yield from (height.OUT / k for k in [height.GRID, *height.TILE_SHA])
    for x, y in elevation_lidar.SHA:
        yield height.OUT / f"swisssurface3d_2019_{x}-{y}_2056_5728.las.zip"
    for site in ortho.BOUNDS:
        for x, y in ortho.cells(site):
            k = ortho.name(x, y)
            yield (
                ortho.OUT / k
                if k in overview.core(site)
                else overview.PREFIXES / (k + ".prefix")
            )


def provider_checks(raw):
    def check(path, expected):
        require(
            raw[path.relative_to(ROOT).as_posix()] == expected,
            "Provider hash differs for " + path.name,
        )

    for k, (_, _, sha256) in nav.METADATA.items():
        check(nav.DATA / k, sha256)
    for k, sha256 in height.TILE_SHA.items():
        check(height.OUT / k, sha256)
    check(height.OUT / height.GRID, height.GRID_SHA)
    for (x, y), sha256 in elevation_lidar.SHA.items():
        check(height.OUT / f"swisssurface3d_2019_{x}-{y}_2056_5728.las.zip", sha256)
    for k, sha256 in json.loads((heig.OUT / "0045.sha256.json").read_text()).items():
        check(heig.OUT / Path(k).relative_to("datasets"), sha256)
    tiles = json.loads(ortho.PIN.read_text())
    prefixes = json.loads(overview.LOCK.read_text())
    for site in ortho.BOUNDS:
        for k in overview.core(site):
            check(ortho.OUT / k, tiles[k])
    for k, sha256 in prefixes.items():
        check(overview.PREFIXES / (k + ".prefix"), sha256)


def products():
    for folder, names in [
        (
            "navigation",
            "strict.csv ledger.csv checkpoints.csv digest.json cone.csv secondary.json",
        ),
        ("yverdon", "ledger.csv withheld.csv summary.json"),
        (
            "elevation",
            "checks.json registration_vufflens.json registration_yverdon.json target_coverage.json",
        ),
        ("custody", "photos.csv attempts.csv summary.json local.key"),
    ]:
        for k in names.split():
            yield WORK / folder / k
    for site in ortho.BOUNDS:
        yield MAPS / f"{site}.check.json"
        yield MAPS / f"{site}.json"
        yield MAPS / f"{site}.npy"
    yield from (PRIVATE / "samples").iterdir()


def software():
    require(sha(OLD) == OLD_SHA, "Version 1 lock changed")
    old = json.loads(OLD.read_text())
    require(old["outcome_access"] is False, "Version 1 already opened")
    for k, expected in old["sha256"].items():
        require(sha(ROOT / k) == expected, "Version 1 input changed: " + k)
        yield ROOT / k
    verify_model_artifacts()
    yield OLD
    yield ortho.PIN
    yield overview.LOCK
    for sub in ("localization", "p0_next", "predictor"):
        for path in (ROOT / "scripts" / sub).glob("*.py"):
            if path.name != "survey.py":
                yield path
    for k in ("holdout", "holdout_fetch", "release", "alignment"):
        yield ROOT / f"scripts/p0/{k}.py"
    for k in ("protocol", "yverdon_plan", "navigation"):
        yield ROOT / f"reports/p0_next/{k}.md"
    for k in (
        "requirements-localization.txt",
        "requirements-p0-next.txt",
        "configs/p0_holdout.json",
    ):
        yield ROOT / k


def completeness(selected, photos, attempts):
    by_sha = {r["sha256"] for r in selected}
    ids = {r["photo"] for r in photos}
    require(
        len(ids) == len(photos) == len(selected) == len(by_sha)
        and {r["source_sha256"] for r in photos} == by_sha,
        "Incomplete sample roster",
    )
    require(
        len({r["attempt"] for r in attempts}) == len(attempts) == 9 * len(photos)
        and {(r["photo"], int(r["radius"]), int(r["draw"])) for r in attempts}
        == {(key, r, k) for key in ids for r in (100, 300, 1000) for k in range(3)},
        "Incomplete draws",
    )
    return len(ids), len(attempts)


def snapshot():
    selected = cohort()
    n, m = completeness(
        selected, ledger(PRIVATE / "photos.csv"), ledger(PRIVATE / "attempts.csv")
    )
    summary = json.loads((PRIVATE / "summary.json").read_text())
    require(
        summary["photos"] == n
        and summary["attempts"] == m
        and summary["outcomes"] == summary["support_labels"] == 0
        and summary["minimum_extra_context_px"] > 0,
        "Closed study required",
    )
    coverage = json.loads((WORK / "elevation/target_coverage.json").read_text())
    for site in ortho.BOUNDS:
        mosaic.open_map(site)
        check = json.loads((MAPS / f"{site}.check.json").read_text())
        require(
            check["cells"] == len(ortho.cells(site))
            and check["max_abs_channel_error"] <= 10,
            "Grid check",
        )
        require(
            coverage[site]["centres"]
            == summary[site]["photos"]
            == sum(r["site"] == site for r in selected),
            "Site count differs",
        )
        require(
            fingerprint(coverage[site])
            == fingerprint(elevation_coverage.audit(site, False)),
            "Stale coverage",
        )
    for name, want in json.loads((WORK / "navigation/digest.json").read_text()).items():
        base = WORK / "navigation" if name.endswith(".csv") else nav.DATA
        require(sha(base / name) == want, "Stale navigation record")
    code = manifest(software())
    raw = manifest(sources())
    provider_checks(raw)
    private = manifest(products())
    for site in ortho.BOUNDS:
        result = json.loads((MAPS / f"{site}.check.json").read_text())
        require(
            result["map_sha256"]
            == private[(MAPS / f"{site}.npy").relative_to(ROOT).as_posix()],
            "Map changed after checking",
        )
    return dict(
        version=2,
        date="2026-12-20",
        scope="Swiss survey-referenced two-site transfer",
        outcome_access=False,
        forecast_support_labels=0,
        photos={s: summary[s]["photos"] for s in ortho.BOUNDS},
        attempts=m,
        python=platform.python_version(),
        machine=platform.machine(),
        packages={k: version(k) for k in ENV},
        source_count=len(raw),
        sources_sha256=fingerprint(raw),
        private_count=len(private),
        private_sha256=fingerprint(private),
        software_sha256=code,
    )


def verify(expected, actual):
    require(
        expected.get("outcome_access") is False
        and expected.get("forecast_support_labels") == 0,
        "Study must stay closed",
    )
    require(fingerprint(expected) == fingerprint(actual), "Swiss lock mismatch")


def copy_evidence(expected):
    """Preserve originals in a separate user-facing folder on the SSD without overwriting."""
    raw = manifest(sources())
    require(fingerprint(raw) == expected["sources_sha256"], "Changed source")
    BUNDLE.mkdir(mode=0o700, parents=True, exist_ok=True)
    for key, want in raw.items():
        dest = BUNDLE / key
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists():
            tmp = dest.with_suffix(dest.suffix + ".copying")
            shutil.copyfile(ROOT / key, tmp)
            require(sha(tmp) == want, "Copy failed " + key)
            tmp.replace(dest)
        require(sha(dest) == want, "Existing copy mismatch " + key)
    (BUNDLE / "SHA256.json").write_text(
        json.dumps(raw, indent=2, sort_keys=True) + "\n"
    )
    print(
        "Verified copies",
        len(raw),
        sum((BUNDLE / k).stat().st_size for k in raw),
    )


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--create", action="store_true")
    ap.add_argument("--copy-evidence", action="store_true")
    args = ap.parse_args()
    if args.create:
        require(not PIN.exists(), "Existing lock cannot be replaced")
        custody.prepare(check=True)
    actual = snapshot()
    if args.create:
        with PIN.open("x") as f:
            f.write(json.dumps(actual, indent=2, sort_keys=True) + "\n")
    expected = json.loads(PIN.read_text())
    verify(expected, actual)
    if args.copy_evidence:
        copy_evidence(expected)
    print("Verified closed lock", sha(PIN), actual["photos"], actual["attempts"])


if __name__ == "__main__":
    main()
