"""Reconcile the private archive with the extracted data and build the P0 reference ledger."""

from __future__ import annotations

import ast
import csv
import json
import math
import zlib
import zipfile
from collections import Counter

import tifffile
from PIL import Image
from pyproj import Geod

from .alignment import (
    OUT,
    POSE,
    RAW,
    ROOT,
    UPDATE,
    pose_index,
    publisher_rows,
    sha,
    verify_association,
)

ARCHIVE = RAW.with_suffix(".zip")
ARCHIVE_SHA = "4ab80ac0cd52b8f674c445fbd5ab836e22f556770decae06dc1f04977d44cfed"
MANIFEST = ROOT / "datasets/manifests/manifest.csv"
SAT = MANIFEST.with_name("satellite_metadata.csv")
GEOD = Geod(ellps="WGS84")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, strict=True))


def unique(rows, key):
    index = {r[key]: r for r in rows}
    require(
        len(index) == len(rows) and index and all(index), f"Missing/duplicate {key}"
    )
    return index


def check_member(path, members):
    info = members.pop(path.relative_to(RAW).as_posix())
    require(path.stat().st_size == info.file_size, f"Size mismatch {path}")
    crc = 0
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            crc = zlib.crc32(chunk, crc)
    require(crc == info.CRC, f"Archive CRC mismatch {path}")


def raster_bounds(path, stored):
    """PixelIsArea coordinates refer to *edges*. A pixel centre is i+0.5, j+0.5."""
    with tifffile.TiffFile(path) as tif:
        g = tif.geotiff_metadata
        h, w = tif.pages[0].shape[:2]
        require(
            g["GeographicTypeGeoKey"] == 4326
            and g["GTRasterTypeGeoKey"] == 1
            and g["GTModelTypeGeoKey"] == 2
            and "ModelTransformation" not in g,
            f"Unexpected CRS or grid {path}",
        )
        x, y, _, west, north, _ = g["ModelTiepoint"]
        sx, sy, _ = g["ModelPixelScale"]
    require(x == y == 0 and sx > 0 and sy > 0, f"Invalid transform {path}")
    bounds = (west, north, west + w * sx, north - h * sy)
    require(
        (h, w) == (int(stored["shape_h"]), int(stored["shape_w"]))
        and tuple(ast.literal_eval(stored["pixel_scale"])[:2]) == (sx, sy)
        and all(
            abs(float(stored["bounds_" + k]) - a) < 1e-10
            for k, a in zip(("west", "north", "east", "south"), bounds)
        ),
        f"Cached georeferencing differs from TIFF {path}",
    )
    return bounds


def union(rectangles):
    left, top, right, bottom = zip(*rectangles)
    box = min(left), max(top), max(right), min(bottom)
    for i, (w, n, e, s) in enumerate(rectangles):
        require(w < e and s < n, "Invalid map extent")
        for x, y, u, v in rectangles[:i]:
            require(
                min(u, e) - max(w, x) <= 1e-10 or min(n, y) - max(s, v) <= 1e-10,
                "Overlapping chips",
            )
    area = sum((e - w) * (n - s) for w, n, e, s in rectangles)
    require(
        math.isclose(area, (box[2] - box[0]) * (box[1] - box[3]), rel_tol=1e-9),
        "Gaps in coverage",
    )
    return box


def inside(lat, lon, bounds):
    w, n, e, s = bounds
    return w <= float(lon) < e and s < float(lat) <= n


def ledger_row(region, frame, source, bounds):
    state = "original_unverified"
    if source is None:
        state = "unresolved_no_pose"
    elif frame["num"] != source["num"]:
        state = "reassociated_sensitivity"
    elif region == "07":
        state = "excluded_coverage"
    return {
        "region": region,
        "filename": frame["filename"],
        "num": frame["num"],
        "decision": state,
        "absolute_error_bound_m": "unknown",
        "validated_for_navigation": 0,
        "clock_verified": 0,
        "original_in_bounds": int(inside(frame["lat"], frame["lon"], bounds)),
        "pose_source_num": source["num"] if source else "",
        "associated_in_bounds": int(inside(source["lat"], source["lon"], bounds))
        if source
        else "",
        "displacement_m": round(
            GEOD.inv(
                float(frame["lon"]),
                float(frame["lat"]),
                float(source["lon"]),
                float(source["lat"]),
            )[2],
            3,
        )
        if source
        else "",
        **{"original_" + k: frame.get(k, "") for k in POSE},
        **{"associated_" + k: source.get(k, "") if source else "" for k in POSE},
    }


def build():
    _, motion = verify_association()
    require(sha(ARCHIVE) == ARCHIVE_SHA, "Unexpected archive revision")
    with zipfile.ZipFile(ARCHIVE) as z:
        files = [x for x in z.infolist() if not x.is_dir()]
        members = {x.filename: x for x in files}
        require(len(members) == len(files), "Duplicate archive paths")
    manifest = unique(read(MANIFEST), "filename")
    sat = unique(read(SAT), "filename")
    ranges = RAW / "satellite_ coordinates_range.csv"
    maps = unique(read(ranges), "mapname")
    check_member(RAW / "README_dataset.txt", members)
    check_member(ranges, members)
    ledger, summary, digests = [], {}, Counter()
    for i in range(1, 12):
        region = f"{i:02}"
        folder = RAW / region
        meta = folder / f"{region}.csv"
        check_member(meta, members)
        rows = read(meta)
        orig = unique(rows, "filename")
        by_num = {int(r["num"]): r for r in rows}
        require(
            len(by_num) == len(rows) and min(by_num) > 0,
            "Duplicate/invalid record numbers",
        )
        require(
            set(orig)
            == {
                p.name
                for p in (folder / "drone").iterdir()
                if p.suffix.lower() in (".jpg", ".jpeg")
            },
            f"Photo/CSV mismatch in {region}",
        )
        new = unique(publisher_rows(region), "filename")
        missing = {f"06_{n:04}.JPG" for n in range(93, 99)} if region == "06" else set()
        require(
            set(new) == set(orig) - missing,
            f"Unexpected change in publisher rows for {region}",
        )
        require(
            all(orig[n][k] == r[k] for n, r in new.items() for k in ("lat", "lon")),
            "Changed coordinates require review",
        )
        parts = []
        for path in sorted(folder.glob("*.tif")):
            check_member(path, members)
            parts.append(raster_bounds(path, sat.pop(path.name)))
        require(len(parts) == (4 if region == "09" else 1), "Unexpected raster count")
        bounds = union(parts)
        r = maps.pop(f"satellite{region}.tif")
        csv_bounds = [
            float(r[k])
            for k in ("LT_lon_map", "LT_lat_map", "RB_lon_map", "RB_lat_map")
        ]
        corner_error = max(
            GEOD.inv(*bounds[j : j + 2], *csv_bounds[j : j + 2])[2] for j in (0, 2)
        )
        require(region == "09" or corner_error < 0.001, "Unexplained map discrepancy")
        exif_gps = exif_time = 0
        for name, row in orig.items():
            m = manifest.pop(name)
            require(
                m["region_folder"] == m["flight_id"] == m["map_id"] == region
                and all(m[k] == v for k, v in row.items()),
                f"Manifest mismatch {name}",
            )
            image = folder / "drone" / name
            check_member(image, members)
            with Image.open(image) as im:
                exif = im.getexif()
                exif_gps += int(bool(exif.get_ifd(34853)))
                exif_time += int(
                    bool(exif.get_ifd(34665).get(36867) or exif.get(36867))
                )
            src = by_num.get(pose_index(region, int(row["num"])))
            entry = ledger_row(region, row, src, bounds)
            entry["photo_sha256"] = sha(image)
            digests[entry["photo_sha256"]] += 1
            entry["publisher_camera_record"] = (
                new[src["filename"]]["attr_2"] if src else ""
            )
            ledger.append(entry)
        summary[region] = dict(
            photos=len(rows),
            publisher_rows=len(new),
            rasters=len(parts),
            missing_record_numbers=max(by_num) - len(rows),
            capture_exif=exif_time,
            gps_exif=exif_gps,
            max_range_corner_delta_m=round(corner_error, 3),
            outside_map=sum(
                not r["original_in_bounds"] for r in ledger if r["region"] == region
            ),
        )
        print(region, summary[region], flush=True)
    require(not any((manifest, sat, maps, members)), "Unconsumed inputs")
    out = OUT / "reference_v1"
    out.mkdir(parents=True, exist_ok=True)
    path = out / "ledger.csv"
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(ledger[0]))
        writer.writeheader()
        writer.writerows(ledger)
    data = dict(
        archive_sha256=ARCHIVE_SHA,
        archive_files=len(files),
        update_sha256=sha(UPDATE),
        ledger_sha256=sha(path),
        motion=motion,
        flights=summary,
        photos=len(ledger),
        duplicate_photo_copies=sum(d - 1 for d in digests.values()),
        decisions=dict(Counter(r["decision"] for r in ledger)),
        verified_navigation_positions=0,
    )
    (out / "summary.json").write_text(
        json.dumps(data, indent=2, allow_nan=False) + "\n"
    )
    print(data["decisions"], data["ledger_sha256"])


if __name__ == "__main__":
    build()
