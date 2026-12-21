"""Prepare private reference records and a zero-label attempt roster. No model calls."""

import csv
from datetime import datetime
import hashlib
import hmac
from io import BytesIO, StringIO
import json
import math
from pathlib import Path
import secrets
from zipfile import ZipFile

import numpy as np
from PIL import Image
from pyproj import Geod

from .blind import Prior, margin_px
from .mosaic import TO_GEO, BOUNDS, grid, WORK as MAPS
from .heig_fetch import ROOT
from .navigation_fetch import DATA
from scripts.label_windowed import offset_for, shift
from scripts.p0 import holdout

WORK = ROOT / "build/p0_next"
PRIVATE = WORK / "custody"
GEOD = Geod(ellps="WGS84")
FLIGHTS = {"yverdon": "0045", "vufflens": "ign6"}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def ledger(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def cohort():
    one = ledger(WORK / "yverdon/ledger.csv")
    two = ledger(WORK / "navigation/ledger.csv")
    require(
        len(one) == 97
        and len(two) == 735
        and sum(x["flight"] == "ign6" for x in two) == 295,
        "Source population",
    )
    require(
        all(r["source_verified"] == "1" for r in two if r["flight"] == "ign6"),
        "Unverified primary archive",
    )
    selected = [r for r in one if r["eligible"] == "1"]
    strict = [r for r in two if r["strict_holdout"] == "1"]
    require(
        len(selected) == 25
        and len(strict) == 110
        and strict == ledger(WORK / "navigation/strict.csv"),
        "Incomplete selection",
    )
    for rows, site in ((selected, "yverdon"), (strict, "vufflens")):
        for r in rows:
            require(
                r["site"] == site
                and r["flight"] == FLIGHTS[site]
                and r["eligible"] == "1"
                and not r["exclusions"]
                and r["capture_utc"].endswith("Z")
                and float(r["marker_max_m"]) <= 2
                and int(r["marker_count"]) >= (3 if site == "yverdon" else 1),
                "Wrong exposure",
            )
            datetime.fromisoformat(r["capture_utc"])
            require(Path(r["member"]).stem == r["image_id"], "Image name mismatch")
        for k in ("member", "image_id", "sha256", "capture_utc"):
            require(len({x[k] for x in rows}) == len(rows), "Duplicate exposure")
    return selected + strict


def separation():
    """All 11 development regions plus every map 12–21. Use physical grid bounds."""
    boxes, hashes = holdout.development()
    ref = holdout.geometry()
    boxes.extend(holdout.bounds(ref[f"{i:02}"]) for i in range(12, 22))
    for flight in holdout.RESERVED:
        with holdout.opened(flight) as (z, _):
            members = [
                n
                for n in z.namelist()
                if n.startswith(flight + "/UAV-image/") and not n.endswith("/")
            ]
            require(
                len(members) == holdout.QUERY_COUNTS[flight], "Incomplete reservation"
            )
            hashes.update(digest(z.read(key)) for key in members)
    swiss = [TO_GEO.transform_bounds(*(v * 1000 for v in b)) for b in BOUNDS.values()]

    def lower(a, b):
        w, s, e, n = a
        x, y, u, v = b
        require(
            -90 <= w <= e <= 140
            and -90 <= x <= u <= 140
            and 0 < s < n <= 60
            and 0 < y <= v <= 60,
            "Out of scope extent",
        )
        dl = math.radians(max(w - u, x - e, 0))
        da = math.radians(max(s - v, y - n, 0))
        return 6335000 * max(
            da, 2 * math.asin(math.cos(math.radians(max(n, v))) * math.sin(dl / 2))
        )

    gap = min(lower(area, old) for area in swiss for old in boxes)
    between = lower(*swiss)
    require(gap > 5000 and between > 5000, "Geographic overlap")
    return hashes, dict(
        previous_photo_digests=len(hashes),
        previous_min_gap_m=gap,
        between_map_min_gap_m=between,
    )


def strip(raw, shape):
    with Image.open(BytesIO(raw)) as photo:
        require(
            photo.getexif().get(274, 1) == 1
            and photo.size == shape
            and photo.mode in ("L", "RGB"),
            "Unexpected array",
        )
        rgb = np.asarray(photo.convert("RGB"))
        if photo.mode == "L":
            require(
                np.all(rgb == np.asarray(photo)[:, :, None]), "Greyscale values changed"
            )
        return np.ascontiguousarray(rgb)


def identifier(key, domain, value):
    return hmac.digest(key, (domain + "|" + value).encode(), "sha256").hex()


def priors(r, lon, lat):
    g = grid(r["site"])
    for radius in (100, 300, 1000):
        for k in range(3):
            east, north = offset_for(
                20260927, r["flight"], Path(r["member"]).name, radius, k
            )
            y, x = shift(lat, lon, east, north)
            p = Prior(float(y), float(x), radius)
            slack = margin_px(g, p)
            require(slack >= 0, "Map context truncated")
            yield p, k, slack


def store(path, data, check):
    if check:
        require(path.read_bytes() == data, f"Reconstruction failed for {path.name}")
    else:
        path.write_bytes(data)


def write_rows(name, rows, check):
    stream = StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    store(PRIVATE / (name + ".csv"), stream.getvalue().encode(), check)


def prepare(*, check=False):
    require(
        check or not (ROOT / "configs/p0_next_lock.json").exists(),
        "Existing Swiss lock",
    )
    PRIVATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    samples = PRIVATE / "samples"
    samples.mkdir(mode=0o700, exist_ok=True)
    file = PRIVATE / "local.key"
    if not check and not file.exists():
        with file.open("xb") as f:
            f.write(secrets.token_bytes(32))
        file.chmod(0o600)
    key = file.read_bytes()
    require(len(key) == 32, "Invalid key")
    photos = cohort()
    seen, report = separation()
    images, attempts, margin = [], [], []
    pixels = set()
    for site in BOUNDS:
        metadata = json.loads((MAPS / f"{site}.json").read_text())
        require(
            metadata["grid"] == grid(site) and metadata["minimum_source_margin_m"] > 0,
            "Map geometry mismatch",
        )
    with ZipFile(DATA / "ign6XL.zip") as z:
        for r in photos:
            site = r["site"]
            yverdon = site == "yverdon"
            path = ROOT / r["member"]
            if yverdon:
                require(
                    path.parent
                    == ROOT
                    / "datasets/raw/p0_verified/heig/p4rtk_yverdon_2020/images/100_0045",
                    "Unexpected path",
                )
            else:
                require(
                    r["archive"] == "ign6XL.zip"
                    and r["member"].lower().endswith(".tif"),
                    "Unexpected archive",
                )
            raw = path.read_bytes() if yverdon else z.read(r["member"])
            sha = digest(raw)
            require(
                sha == r["sha256"] and sha not in seen, "Duplicate or changed query"
            )
            seen.add(sha)
            rgb = strip(raw, (5472, 3648) if yverdon else (5120, 3840))
            image = identifier(key, "photo", sha)
            dest = samples / (image + ".rgb")
            # A raw byte stream has no container metadata. Keep this directory private.
            if not check:
                with dest.open("wb") as f:
                    f.write(memoryview(rgb))
            px = digest(memoryview(rgb))
            require(
                px not in pixels and px == digest(dest.read_bytes()),
                "Duplicate or changed pixels",
            )
            pixels.add(px)
            lon, lat = TO_GEO.transform(
                float(r["easting_m"]), float(r["northing_m"]), errcheck=True
            )
            _, _, offset = GEOD.inv(
                lon,
                lat,
                *TO_GEO.transform(
                    float(r["camera_easting_m"]), float(r["camera_northing_m"])
                ),
            )
            uncertainty = float(r["uncertainty_m"])
            require(
                math.isfinite(uncertainty)
                and uncertainty > 0
                and math.isfinite(offset),
                "Missing geometry",
            )
            u = max(5.0, uncertainty + 1.5)
            images.append(
                dict(
                    photo=image,
                    site=site,
                    source_sha256=sha,
                    pixels_sha256=px,
                    height=rgb.shape[0],
                    width=rgb.shape[1],
                    longitude=lon,
                    latitude=lat,
                    uncertainty_m=u,
                    camera_shift_m=offset,
                )
            )
            for p, k, slack in priors(r, lon, lat):
                token = identifier(key, "attempt", f"{image}|{p.radius}|{k}")
                attempts.append(
                    dict(
                        attempt=token,
                        photo=image,
                        radius=p.radius,
                        draw=k,
                        latitude=p.latitude,
                        longitude=p.longitude,
                    )
                )
                margin.append(slack)
    require(
        len({x["attempt"] for x in attempts}) == 9 * len(photos), "Incomplete attempts"
    )
    require(
        set(samples.iterdir()) == {samples / (row["photo"] + ".rgb") for row in images},
        "Unlisted files",
    )
    write_rows("photos", images, check)
    write_rows("attempts", sorted(attempts, key=lambda r: r["attempt"]), check)
    report.update(
        photos=len(images),
        attempts=len(attempts),
        minimum_extra_context_px=min(margin),
        support_labels=0,
        outcomes=0,
    )
    for site in BOUNDS:
        group = [r for r in images if r["site"] == site]
        report[site] = dict(
            photos=len(group),
            attempts=len(group) * 9,
            maximum_sensitivity_m=max(r["uncertainty_m"] for r in group),
            maximum_camera_to_target_m=max(r["camera_shift_m"] for r in group),
        )
    store(
        PRIVATE / "summary.json",
        (json.dumps(report, sort_keys=True, indent=2) + "\n").encode(),
        check,
    )
    if not check:
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    prepare()
