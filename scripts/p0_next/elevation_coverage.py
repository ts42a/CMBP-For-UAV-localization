"""Relate map-registration windows to the Swiss survey centres, without outcomes."""

import argparse
import csv
import hashlib
from io import StringIO
import json
import numpy as np

from .elevation_fetch import BOUNDS, ROOT
from .elevation_lidar import CELLS

BUILD = ROOT / "build/p0_next"
INVENTORIES = {
    "yverdon": ("yverdon", "eligible"),
    "vufflens": ("navigation", "strict_holdout"),
}


def centres(source, flag):
    rows = list(csv.DictReader(StringIO(source.decode())))
    if not rows or not all(r[flag] in ("0", "1") for r in rows):
        raise ValueError("Malformed eligibility flag")
    targets = [r for r in rows if r[flag] == "1"]
    if not targets or len({r["image_id"] for r in targets}) != len(targets):
        raise ValueError("Empty or reused target set")
    xy = np.array([(float(r["easting_m"]), float(r["northing_m"])) for r in targets])
    if not np.isfinite(xy).all():
        raise ValueError("Bad coordinates")
    return xy


def anomalous(rows, xy):
    # 125 m search block, 105 m central template. Report both geometries.
    for r in rows:
        if r["status"] != "supported":
            continue
        shift = np.hypot(r["east_m"], r["north_m"])
        if shift <= 5:
            continue
        difference = np.abs(xy - [r["e"], r["n"]])
        center = np.linalg.norm(difference, axis=1)
        edge = np.linalg.norm(np.maximum(difference - 62.5, 0), axis=1)
        yield dict(
            e=r["e"],
            n=r["n"],
            east_m=r["east_m"],
            north_m=r["north_m"],
            shift_m=float(shift),
            nearest_centre_m=float(center.min()),
            nearest_edge_m=float(edge.min()),
            within_template=int(np.sum(np.max(difference, axis=1) <= 52.5)),
            within_window=int(np.sum(edge == 0)),
            within_100m_of_window=int(np.sum(edge <= 100)),
        )


def blocks(xy):
    # Every centre belongs to exactly one half-open 125 m block [west,east) x [south,north).
    return (np.floor(xy / 125) + 0.5) * 125


def coverage(rows, xy, cells):
    lookup = {(r["e"], r["n"]): r for r in rows}
    expected = {
        (1000 * x + 125 * (i + 0.5), 1000 * y + 125 * (j + 0.5))
        for x, y in cells
        for i in range(8)
        for j in range(8)
    }
    if len(lookup) != len(rows) or set(lookup) != expected:
        raise ValueError("Changed window inventory")
    target_blocks = blocks(xy)
    tally = {}
    for cell in sorted(cells):
        sub = [r for r in rows if (int(r["e"] // 1000), int(r["n"] // 1000)) == cell]
        mask = (np.floor(xy / 1000) == cell).all(axis=1)
        hits = [lookup[tuple(k)]["status"] == "supported" for k in target_blocks[mask]]
        template = (np.abs(target_blocks[mask] - xy[mask]) <= 52.5).all(axis=1)
        tally[f"{cell[0]}-{cell[1]}"] = dict(
            windows=len(sub),
            supported=sum(r["status"] == "supported" for r in sub),
            targets=len(hits),
            targets_in_supported_window=sum(hits),
            targets_in_supported_template=int(
                np.sum(template & np.asarray(hits, bool))
            ),
            unsupported_target_windows=[
                list(k)
                for k in sorted(set(map(tuple, target_blocks[mask])))
                if lookup[k]["status"] != "supported"
            ],
        )
    supported = [r for r in rows if r["status"] == "supported"]
    large = list(anomalous(rows, xy))
    far = [
        r
        for r in rows
        if r["status"] != "supported"
        and "east_m" in r
        and np.hypot(r["east_m"], r["north_m"]) > 5
    ]
    return dict(
        cells=tally,
        supported_windows=len(supported),
        targets_in_supported_window=sum(
            r["targets_in_supported_window"] for r in tally.values()
        ),
        targets_in_supported_template=sum(
            r["targets_in_supported_template"] for r in tally.values()
        ),
        rejected_peaks_over_5m=len(far),
        supported_over_5m=large,
    )


def audit(site, provisional):
    folder, flag = INVENTORIES[site]
    source = BUILD / folder / ("geometry_only.csv" if provisional else "ledger.csv")
    data = source.read_bytes()
    flag = "geometry_strict" if provisional else flag
    xy = centres(data, flag)
    if set(map(tuple, np.floor(xy / 1000))) != set(CELLS[site]):
        raise ValueError("Target cells differ from acquired LiDAR inventory")
    report = (BUILD / f"elevation/registration_{site}.json").read_bytes()
    result = json.loads(report)
    if result["site"] != site:
        raise ValueError("Site mismatch")
    w, s, e, n = BOUNDS[site]
    cells = [(x, y) for x in range(w, e) for y in range(s, n)]
    ground = coverage(result["rows"]["ground_intensity"], xy, CELLS[site])
    return dict(
        source=str(source.relative_to(ROOT)),
        selector=flag,
        centres=len(xy),
        source_sha256=hashlib.sha256(data).hexdigest(),
        registration_sha256=hashlib.sha256(report).hexdigest(),
        raised_edges=coverage(result["rows"]["raised_edges"], xy, cells),
        ground_intensity=ground,
        ground_not_sampled=[f"{x}-{y}" for x, y in cells if (x, y) not in CELLS[site]],
        ground_no_supported_window=[
            key for key, r in ground["cells"].items() if r["supported"] == 0
        ],
        ground_no_supported_target_window=[
            key
            for key, r in ground["cells"].items()
            if r["targets_in_supported_window"] == 0
        ],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--provisional",
        action="store_true",
        help="Separate planning file, requires geometry_only.csv for both sites",
    )
    args = parser.parse_args()
    results = {site: audit(site, args.provisional) for site in INVENTORIES}
    filename = (
        "target_coverage_provisional.json"
        if args.provisional
        else "target_coverage.json"
    )
    path = BUILD / "elevation" / filename
    path.write_text(json.dumps(results, indent=2, allow_nan=False) + "\n")
    print(path)
