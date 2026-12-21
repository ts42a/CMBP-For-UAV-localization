"""Verify private reservations. No image rendering, model calls, gt.json or frame-level exports."""

from __future__ import annotations

import ast
from contextlib import contextmanager
import csv
from datetime import datetime
from hashlib import sha256
from io import BytesIO, StringIO
import itertools
import json
import math
from pathlib import Path
import re
from zipfile import ZipFile

from PIL import Image

from .holdout_fetch import (
    DATA,
    GEOMETRY,
    LOCK,
    ROOT,
    ranges,
    selected,
    staged,
    verify_file,
    verify_ranges,
)

RESERVED = ("14", "18", "19", "20", "21")
LEGACY = tuple(f"{i:02}" for i in range(1, 12))
LIMIT_M = 5000
QUERY_COUNTS = dict(zip(RESERVED, (514, 305, 352, 350, 300)))


def require(check, reason):
    if not check:
        raise ValueError(reason)


def table(content):
    return list(csv.DictReader(StringIO(content.decode("utf-8-sig")), strict=True))


def geometry():
    key = "UAV-VisLoc_processing_scripts.zip"
    verify_file(key, DATA / key)
    with ZipFile(DATA / key) as archive:
        source = archive.read(
            "UAV-VisLoc_processing_scripts/satellite_tile_generation.py"
        )
    # Read only the dictionary literal, never import or execute downloaded code.
    specs = ast.literal_eval(
        next(
            node.value
            for node in ast.parse(source).body
            if isinstance(node, ast.Assign)
            and getattr(node.targets[0], "id", "") == "EXAMPLES"
        )
    )
    for flight, (width, height, step) in GEOMETRY.items():
        spec = specs[flight]
        require(
            (width, height, step, 2 * step, 2 * step)
            == tuple(
                spec[f]
                for f in (
                    "map_width",
                    "map_height",
                    "patch_step",
                    "patch_width",
                    "patch_height",
                )
            ),
            "unrecognized reference geometry",
        )
    return specs


def bounds(spec):
    return spec["lon1"], spec["lat2"], spec["lon2"], spec["lat1"]


def gap_m(one, other):
    """Conservative WGS84 lower bound for non-wrapping boxes in these China flights."""
    for w, s, e, n in (one, other):
        require(70 <= w <= e <= 140 and 15 <= s <= n <= 55, "unexpected map extent")
    w, s, e, n = one
    x, y, u, v = other
    # 6335 km is below both principal radii of curvature of WGS84. Each angular
    # component bounds great-circle separation below, even for diagonal gaps.
    dlon = math.radians(max(0, w - u, x - e))
    dlat = math.radians(max(0, s - v, y - n))
    return 6335000 * max(
        dlat, 2 * math.asin(math.cos(math.radians(max(n, v))) * math.sin(dlon / 2))
    )


def geography(specs, development):
    """Merge whole maps across flights before counting distinct sites."""
    boxes = {f"{i:02}": bounds(specs[f"{i:02}"]) for i in range(12, 22)}
    groups = [{k} for k in boxes]
    for a, b in itertools.combinations(boxes, 2):
        if gap_m(boxes[a], boxes[b]) <= LIMIT_M:
            ga = next(g for g in groups if a in g)
            gb = next(g for g in groups if b in g)
            if ga is not gb:
                ga.update(gb)
                groups.remove(gb)
    result = []
    for group in groups:
        gap = min(gap_m(boxes[k], area) for k in group for area in development)
        chosen = sorted(group.intersection(RESERVED))
        require(not chosen or gap > LIMIT_M, "reserved cluster overlaps development")
        result.append(
            {
                "flights": sorted(group),
                "reserved": chosen,
                "development_gap_m_lower": int(gap),
            }
        )
    reserved_groups = [g for g in result if g["reserved"]]
    require(len(reserved_groups) == 2, "expected two distinct regions")
    for group in reserved_groups:
        group["other_site_gap_m_lower"] = int(
            min(
                gap_m(boxes[a], boxes[b])
                for other in reserved_groups
                if other is not group
                for a in group["flights"]
                for b in other["flights"]
            )
        )
    return result


def development():
    maps = table((ROOT / "datasets/manifests/satellite_metadata.csv").read_bytes())
    reference = ROOT / "build/p0/reference_v1"
    ledger = (reference / "ledger.csv").read_bytes()
    summary = json.loads((reference / "summary.json").read_text())
    require(
        sha256(ledger).hexdigest() == summary["ledger_sha256"]
        and summary["update_sha256"] == LOCK["files"]["updated_v1.1.zip"]["sha256"],
        "stale development ledger",
    )
    records = table(ledger)
    require(
        len(maps) == 14
        and len(records) == 6774
        and len({r["filename"] for r in records}) == 6774
        and {r["region"] for r in records} == set(LEGACY),
        "incomplete development comparison set",
    )
    boxes = [
        tuple(float(row["bounds_" + k]) for k in ("west", "south", "east", "north"))
        for row in maps
    ]
    expected = {"satellite" + r + ".tif" for r in LEGACY if r != "09"}
    expected.update(f"satellite09_0{i}-0{j}.tif" for i in (1, 2) for j in (1, 2))
    require(
        {row["filename"] for row in maps} == expected,
        "unexpected development raster roster",
    )
    extents = sorted((r["filename"], *box) for r, box in zip(maps, boxes))
    require(
        sha256(json.dumps(extents).encode()).hexdigest()
        == LOCK["development_extents_sha256"],
        "development map bounds changed",
    )
    for flight in LEGACY:
        points = [
            (float(r["original_lon"]), float(r["original_lat"]))
            for r in records
            if r["region"] == flight
        ]
        require(
            all(math.isfinite(x) and math.isfinite(y) for x, y in points),
            "invalid development route",
        )
        x, y = zip(*points)
        boxes.append((min(x), min(y), max(x), max(y)))
    hashes = {r["photo_sha256"] for r in records}
    require(
        all(re.fullmatch("[0-9a-f]{64}", x) for x in hashes), "missing development hash"
    )
    return boxes, hashes


@contextmanager
def opened(flight):
    key = flight + ".zip"
    if (DATA / key).exists():
        verify_file(key, DATA / key)
        with ZipFile(DATA / key) as archive:
            yield archive, True
    else:
        require(flight in GEOMETRY, "missing required flight archive")
        with staged(flight) as archive:
            pieces = ranges(flight, archive)
        verify_ranges(flight, pieces)
        with staged(flight, pieces) as archive:
            yield archive, False


def joined(rows, names):
    """Casefold once, then require an exact 1:1 join without using row numbers."""
    keys = [r["filename"].casefold() for r in rows]
    items = [Path(name).name.casefold() for name in names]
    require(
        len(set(keys)) == len(keys) == len(items) and set(items) == set(keys),
        "query identity mismatch",
    )


def source_metadata(flight, spec, update):
    rows = table(update.read(f"updated_v1.1/{flight}/{flight}-UAV-coordinates.csv"))
    require(len(rows) == QUERY_COUNTS[flight], "missing updated metadata")
    w, s, e, n = bounds(spec)
    for r in rows:
        require(
            w <= float(r["lon"]) < e and s < float(r["lat"]) <= n,
            "track outside map extent",
        )
    return rows


def indexed_tiles(flight, spec, source, update):
    name = f"{flight}/{flight}-satellite-tile-coordinates.csv"
    updated = "updated_v1.1/" + name
    data = update.read(updated) if updated in update.namelist() else source.read(name)
    w, s, e, n = bounds(spec)
    dy = (n - s) / spec["map_height"]
    dx = (e - w) / spec["map_width"]
    index = set()
    for r in table(data):
        top, left = map(int, Path(r["patchname"]).stem.split("_"))
        require((top, left) not in index, "duplicate satellite index")
        index.add((top, left))
        require(
            abs(float(r["latitude"]) - (n - (top + spec["patch_height"] / 2) * dy))
            < 1e-8
            and abs(float(r["longitude"]) - (w + (left + spec["patch_width"] / 2) * dx))
            < 1e-8,
            "CSV disagrees with reference tile centres",
        )
    return index


def central_coverage(spec, cells, rows):
    """Check actual coverage of a preselected rectangle, including its interior."""
    xs = sorted({x for _, x in cells})
    ys = sorted({y for y, _ in cells})
    width, height = spec["patch_width"], spec["patch_height"]
    require(
        xs
        and ys
        and len(cells) == len(xs) * len(ys)
        and all(b - a <= width for a, b in zip(xs, xs[1:]))
        and all(b - a <= height for a, b in zip(ys, ys[1:])),
        "central map gap",
    )
    w, s, e, n = bounds(spec)
    dx = (e - w) / spec["map_width"]
    dy = (n - s) / spec["map_height"]
    left, right = w + dx * xs[0], w + dx * (xs[-1] + width)
    bottom, top = n - dy * (ys[-1] + height), n - dy * ys[0]

    # Only an aggregate coverage diagnostic. Do not export or select the qualifying labels.
    def margin(row):
        lon, lat = float(row["lon"]), float(row["lat"])
        return (
            min(
                gap_m((lon, lat, lon, lat), edge)
                for edge in (
                    (left, bottom, left, top),
                    (right, bottom, right, top),
                    (left, bottom, right, bottom),
                    (left, top, right, top),
                )
            )
            if left <= lon <= right and bottom <= lat <= top
            else 0
        )

    margins = [margin(r) for r in rows]
    interior = sum(m >= 700 for m in margins)
    require(interior > 0, "no 700 m reference context")
    return {
        "width_px": xs[-1] + width - xs[0],
        "height_px": ys[-1] + height - ys[0],
        "width_m_lower": int(
            gap_m((left, bottom, left, top), (right, bottom, right, top))
        ),
        "height_m_lower": int(
            gap_m((left, bottom, right, bottom), (left, top, right, top))
        ),
        "frames_interior": sum(m > 0 for m in margins),
        "frames_with_700m_margin": interior,
    }


def chip_coverage(spec, cells, rows):
    """Area of the regular chip grid plus at most one extra v1.1 edge chip."""
    width, height = spec["map_width"], spec["map_height"]
    pw, ph, step = spec["patch_width"], spec["patch_height"], spec["patch_step"]
    xs = range(0, width - pw + 1, step)
    ys = range(0, height - ph + 1, step)
    expected = set(itertools.product(ys, xs))
    require(
        expected and expected <= cells and step <= min(pw, ph),
        "incomplete reference grid",
    )
    extras = cells - expected
    require(len(extras) <= 1, "unexpected extra chip layout")
    right, bottom = xs[-1] + pw, ys[-1] + ph
    regular = (0, 0, right, bottom)
    top, left = next(iter(extras), (0, 0))
    require(
        0 <= left <= width - pw and 0 <= top <= height - ph, "edge chip out of bounds"
    )
    edge = (left, top, left + pw, top + ph)

    def intersection(*rects):
        x, y, u, v = zip(*rects)
        return max(0, min(u) - max(x)) * max(0, min(v) - max(y))

    def covered(rect):
        return (
            intersection(rect, regular)
            + intersection(rect, edge)
            - intersection(rect, regular, edge)
        )

    def contains(rect, x, y):
        return rect[0] <= x < rect[2] and rect[1] <= y < rect[3]

    raster = (0, 0, width, height)
    extent = bounds(spec)
    on_edge = outside = 0
    lost = {"1024": 0, "3072": 0}
    for row in rows:
        x = width * (float(row["lon"]) - extent[0]) / (extent[2] - extent[0])
        y = height * (extent[3] - float(row["lat"])) / (extent[3] - extent[1])
        if not contains(regular, x, y):
            if contains(edge, x, y):
                on_edge += 1
            else:
                outside += 1
        # Illustrative centred context only. No simulated priors or matching.
        for side in lost:
            h = int(side) / 2
            box = x - h, y - h, x + h, y + h
            if (
                h <= x <= width - h
                and h <= y <= height - h
                and not math.isclose(covered(box), int(side) ** 2, rel_tol=1e-10)
            ):
                lost[side] += 1
    return {
        "raster_pixels": width * height,
        "uncovered_pixels": width * height - covered(raster),
        "regular_grid_right_gap_px": width - right,
        "regular_grid_bottom_gap_px": height - bottom,
        "edge_chip_only_centres": on_edge,
        "uncovered_centres": outside,
        "centred_squares_lost_to_chipping": lost,
    }


def verify_flight(flight, spec, update, seen):
    rows = source_metadata(flight, spec, update)
    timestamps = [datetime.fromisoformat(r["date"]) for r in rows if "T" in r["date"]]
    poses = sum(
        all(
            r[k] not in ("", "-") and math.isfinite(float(r[k]))
            for k in ("roll", "pitch", "Phi1")
        )
        for r in rows
    )
    with opened(flight) as (archive, full):
        names = [m.filename for m in archive.infolist() if not m.is_dir()]
        require(len(names) == len(set(names)), "duplicate ZIP member")
        queries = [name for name in names if name.startswith(flight + "/UAV-image/")]
        joined(rows, queries)
        sizes = set()
        for name in queries:
            content = archive.read(name)  # checks ZIP CRC without displaying pixels
            token = sha256(content).hexdigest()
            require(
                token not in seen, "a query duplicates development or another query"
            )
            seen.add(token)
            with Image.open(BytesIO(content)) as im:
                sizes.add((im.width, im.height, im.mode))
        expected = indexed_tiles(flight, spec, archive, update)
        prefix = flight + "/satellite-tile/"
        tiles = {name: archive for name in names if name.startswith(prefix)}
        tiles.update(
            {
                name.removeprefix("updated_v1.1/"): update
                for name in update.namelist()
                if name.startswith("updated_v1.1/" + prefix) and not name.endswith("/")
            }
        )
        all_cells = set()
        available = set()
        for name, source in tiles.items():
            _, top, left = Path(name).stem.split("_")
            cell = int(top), int(left)
            all_cells.add(cell)
            key = name if source is archive else "updated_v1.1/" + name
            if (
                not full
                and source is archive
                and not selected(flight, source.getinfo(key))
            ):
                continue
            with Image.open(BytesIO(source.read(key))) as im:
                require(
                    im.size == (spec["patch_width"], spec["patch_height"]),
                    "tile dimensions differ",
                )
            if source is archive:
                available.add(cell)
        require(
            len(tiles) == len(all_cells) and all_cells == expected,
            "missing or misnamed reference tile",
        )
        status = {
            "archive": "complete" if full else "verified_ranges",
            "queries": len(rows),
            "query_headers": sorted(sizes),
            "unique_capture_times": len(set(timestamps)),
            "attitude_records": poses,
            "reference_tiles_total": len(tiles),
            "reference_tiles_local": len(tiles)
            if full
            else len(available) + sum(a is update for a in tiles.values()),
        }
        if full:
            status["chip_coverage"] = chip_coverage(spec, all_cells, rows)
        if flight in GEOMETRY:
            central = {
                tuple(map(int, Path(info.filename).stem.split("_")[1:]))
                for info in archive.infolist()
                if info.filename.startswith(prefix) and selected(flight, info)
            }
            require(central <= available, "incomplete map")
            status["central_reference"] = central_coverage(spec, central, rows)
        return status


def audit():
    require(
        LOCK["approved_for_evaluation"] is False,
        "reservation is not an unblinding path",
    )
    for key in ("updated_v1.1.zip", "README.md"):
        verify_file(key, DATA / key)
    specs = geometry()
    boxes, seen = development()
    groups = geography(specs, boxes)
    with ZipFile(DATA / "updated_v1.1.zip") as update:
        flights = {k: verify_flight(k, specs[k], update, seen) for k in RESERVED}
    return {
        "record": LOCK["doi"],
        "evaluation_authorized": False,
        "site_groups": groups,
        "duplicate_queries": 0,
        "development_frames_checked": 6774,
        "flights": flights,
    }


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2))
