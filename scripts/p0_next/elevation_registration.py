"""Relative map registration without UAV photos, camera positions or matcher outputs.

The 2019 surface edges and classified ground reflectance are separate checks.
Match unsigned gradient orientations to the 2023 orthophoto using a fixed
search in each nonoverlapping geographic window. Keep rejected windows.
"""

import argparse
import json
import cv2
import numpy as np

from . import ortho_fetch
from .elevation_fetch import BOUNDS, OUT, ROOT, filename, verify
from .elevation_lidar import CELLS, ground_intensity

WIDTH = 250  # 125 m windows on the 0.5 m grid
RADIUS = 20  # +/- 10 m per axis
RES = 0.5


def products(x, y):
    import rasterio

    name = ortho_fetch.name(x, y)
    path = ortho_fetch.OUT / name
    digest = json.loads(ortho_fetch.PIN.read_text())[name]
    ortho_fetch.check(path, digest)
    bounds = (1000 * x, 1000 * y, 1000 * (x + 1), 1000 * (y + 1))

    def read(file, size, *, rgb=False):
        with rasterio.open(file) as src:
            if not (
                src.crs.to_epsg() == 2056
                and src.shape == (size, size)
                and src.count == (3 if rgb else 1)
                and src.bounds == bounds
                and src.tags().get("AREA_OR_POINT") == "Area"
                and src.transform.a == 1000 / size
                and src.transform.e == -1000 / size
            ):
                raise ValueError(f"Unexpected georeferencing: {file}")
            if rgb:
                # Read at native resolution to avoid a precomputed COG overview.
                out = np.zeros((2000, 2000), np.float32)
                for i, w in enumerate((0.299, 0.587, 0.114), 1):
                    out += w * cv2.resize(
                        src.read(i), (2000, 2000), interpolation=cv2.INTER_AREA
                    )
                return out
            data = src.read(1, masked=True)
            if np.ma.is_masked(data) or not np.isfinite(data.data).all():
                raise ValueError(f"Invalid elevation: {file}")
            return data.data

    terrain = []
    for surface, size in [(False, 500), (True, 2000)]:
        key = filename(x, y, surface)
        verify(OUT / key, key)
        terrain.append(read(OUT / key, size))
    dtm, dsm = terrain
    return (
        read(path, 10000, rgb=True),
        dsm,
        dsm - cv2.resize(dtm, dsm.shape, interpolation=cv2.INTER_LINEAR),
    )


def smooth(im):
    return cv2.GaussianBlur(im, (7, 7), 0.85)


def orientation(im, floor, cap, valid=True):
    """Double angle vectors treat either contrast polarity as the same edge."""
    dx = cv2.Sobel(im, cv2.CV_32F, 1, 0, scale=0.125)
    dy = cv2.Sobel(im, cv2.CV_32F, 0, 1, scale=0.125)
    mag2 = dx * dx + dy * dy
    weight = valid * np.clip((np.sqrt(mag2) - floor) / (cap - floor), 0, 1)
    w = weight / np.maximum(mag2, 1e-12)
    return np.stack((w * (dx * dx - dy * dy), w * (2 * dx * dy)), axis=-1).astype(
        np.float32
    )


def raised_edges(dsm, above):
    # Restrict to edges close to a comparatively flat elevated interior.
    m = (above > 2.5).astype(np.uint8)
    k = np.ones((3, 3), np.uint8)
    interior = (cv2.erode(m, k) > 0) & ((cv2.dilate(dsm, k) - cv2.erode(dsm, k)) < 1.0)
    nearby = cv2.dilate(interior.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    return orientation(smooth(m.astype(np.float32)), 0.06, 0.30, nearby)


def intensity_edges(total, count, above):
    density = smooth(count)
    z = smooth(total) / np.maximum(density, 1e-5)
    valid = (density > 0.5) & (np.abs(above) < 0.75)
    valid = cv2.erode(valid.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    return orientation(z, 0.05, 0.25, valid)


def refine(a, b, c):
    curvature = 2 * b - a - c
    return float(0.5 * (c - a) / curvature) if curvature > 1e-8 else 0.0


def displacement(photo, edges):
    """Return map minus LiDAR displacement in east/north metres."""
    patch = edges[RADIUS:-RADIUS, RADIUS:-RADIUS]
    weight = float(np.hypot(patch[:, :, 0], patch[:, :, 1]).sum())
    if weight < 128:
        return {"status": "insufficient_edges", "weight": weight}
    score = cv2.matchTemplate(photo, patch, cv2.TM_CCORR) / weight
    y, x = map(int, np.unravel_index(score.argmax(), score.shape))
    peak = float(score[y, x])
    iy, ix = np.indices(score.shape)
    rest = score[(iy - y) ** 2 + (ix - x) ** 2 >= 6**2]
    scale = max(float(np.std(rest)), 1e-5)
    z = (peak - float(np.median(rest))) / scale
    margin = (peak - float(np.max(rest))) / scale
    bounded = 0 < y < 2 * RADIUS and 0 < x < 2 * RADIUS
    if bounded:
        x1 = x + refine(*score[y, x - 1 : x + 2])
        y1 = y + refine(*score[y - 1 : y + 2, x])
    else:
        x1, y1 = x, y
    clear = z >= 5 and margin >= 1.5 and peak >= 0.03
    return dict(
        status=("supported" if clear else "ambiguous") if bounded else "boundary",
        weight=weight,
        peak=peak,
        z=z,
        margin=margin,
        east_m=(x1 - RADIUS) * RES,
        north_m=(RADIUS - y1) * RES,
    )


def contrast_status(candidate, other):
    """Require a clear win over a rotation that can still align repeated edges."""
    if candidate["status"] == "supported" and (
        "peak" not in other or candidate["peak"] < 1.2 * other["peak"]
    ):
        return "rotation_ambiguous"
    return candidate["status"]


def windows(photo, edges, x, y):
    out = []
    for row in range(8):
        for col in range(8):
            block = np.s_[
                row * WIDTH : (row + 1) * WIDTH, col * WIDTH : (col + 1) * WIDTH
            ]
            # A 180-degree rotation preserves unsigned gradient angles. It
            # breaks point correspondence and probes spurious peaks.
            direct = displacement(photo[block], edges[block])
            null = displacement(
                photo[block], np.ascontiguousarray(edges[block][::-1, ::-1])
            )
            out.append(
                dict(
                    e=1000 * x + 125 * (col + 0.5),
                    n=1000 * (y + 1) - 125 * (row + 0.5),
                    rotated_peak=null.get("peak"),
                    rotated_raw=null["status"],
                    rotated_status=contrast_status(null, direct),
                    **(direct | {"status": contrast_status(direct, null)}),
                )
            )
    return out


def summary(rows):
    accepted = [r for r in rows if r["status"] == "supported"]
    out = dict(
        windows=len(rows),
        eligible=sum(r["status"] != "insufficient_edges" for r in rows),
        supported=len(accepted),
        rotated_raw_supported=sum(r["rotated_raw"] == "supported" for r in rows),
        rotated_supported=sum(r["rotated_status"] == "supported" for r in rows),
    )
    if accepted:
        a = np.array([(r["east_m"], r["north_m"]) for r in accepted])
        radius = np.linalg.norm(a, axis=1)
        out.update(
            median_east_north_m=np.median(a, axis=0).tolist(),
            radial_q25_median_q75_m=np.quantile(radius, [0.25, 0.5, 0.75]).tolist(),
            radial_max_m=float(radius.max()),
        )
    return out


def audit(site, central_only=False):
    cv2.setNumThreads(1)
    w, s, e, n = BOUNDS[site]
    cells = (
        [CELLS[site][0]]
        if central_only
        else [(x, y) for x in range(w, e) for y in range(s, n)]
    )
    rows = {"raised_edges": [], "ground_intensity": []}
    for x, y in cells:
        photo, dsm, above = products(x, y)
        g = orientation(smooth(photo), 1.5, 14.0)
        rows["raised_edges"] += windows(g, raised_edges(dsm, above), x, y)
        if (x, y) in CELLS[site]:
            rows["ground_intensity"] += windows(
                g, intensity_edges(*ground_intensity((x, y)), above), x, y
            )
    return dict(
        site=site,
        cells=cells,
        summary={k: summary(v) for k, v in rows.items()},
        rows=rows,
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--site", choices=CELLS)
    ap.add_argument("--central-only", action="store_true")
    args = ap.parse_args()
    for site in [args.site] if args.site else CELLS:
        result = audit(site, args.central_only)
        suffix = "_central" if args.central_only else ""
        path = ROOT / f"build/p0_next/elevation/registration_{site}{suffix}.json"
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
        print(site, json.dumps(result["summary"]), flush=True)
