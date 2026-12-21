"""Build a seamless north-up map on a 10 cm grid with one resampling in LV95.

Source rasters are pixel-area images. All grid metadata here describes the
outside edges. The 0.5 correction is applied once in each direction.
"""

import json
import math
import cv2
import numpy as np
from pyproj import Geod, Transformer

from .overview import PREFIXES, LOCK, core
from .ortho_fetch import ROOT, OUT, PIN, BOUNDS, cells, name, check

WORK = ROOT / "build/p0_next/maps"
TO_GEO = Transformer.from_crs(2056, 4326, always_xy=True)
TO_GRID = Transformer.from_crs(4326, 2056, always_xy=True)
GEOD = Geod(ellps="WGS84")
SCALE = 0.2  # Source sample spacing in metres.
OUTPUT = 0.1  # Computational spacing. This does not add information.
PIXELS = 5000
STEP = 32
BLOCK = 2048


def shape(site):
    w, s, e, n = BOUNDS[site]
    return (n - s) * PIXELS, (e - w) * PIXELS


def grid(site):
    w, s, e, n = BOUNDS[site]
    lon, lat = TO_GEO.transform((w + e) * 500, (s + n) * 500)
    dx = GEOD.fwd(lon, lat, 90, OUTPUT)[0] - lon
    dy = GEOD.fwd(lon, lat, 0, OUTPUT)[1] - lat
    # Cut only the outside border for grid convergence and the WGS84 rotation.
    h, b = [int((k - 850) * SCALE / OUTPUT) // 512 * 512 for k in shape(site)]
    return dict(
        west=lon - dx * b / 2, north=lat + dy * h / 2, sx=dx, sy=dy, height=h, width=b
    )


def source(site, x, y):
    import rasterio
    from rasterio.enums import ColorInterp, MaskFlags

    key = name(x, y)
    if key in core(site):
        path = OUT / key
        check(path, json.loads(PIN.read_text())[key])
    else:
        path = PREFIXES / (key + ".prefix")
        check(path, json.loads(LOCK.read_text())[key])
    with rasterio.open(path) as src:
        if not (
            src.shape == (10000, 10000)
            and src.dtypes == ("uint8",) * 3
            and src.colorinterp
            == (ColorInterp.red, ColorInterp.green, ColorInterp.blue)
            and src.crs.to_epsg() == 2056
            and src.tags().get("AREA_OR_POINT") == "Area"
            and all(MaskFlags.all_valid in flags for flags in src.mask_flag_enums)
            and src.overviews(1)[0] == 2
            and tuple(src.transform)[:6] == (0.1, 0, x * 1000, 0, -0.1, (y + 1) * 1000)
        ):
            raise ValueError("Invalid or masked raster " + key)
        return np.moveaxis(src.read(out_shape=(3, PIXELS, PIXELS)), 0, -1)


def source_xy(site, g, r, c):
    w, _, _, n = BOUNDS[site]
    lon = g["west"] + (c + 0.5) * g["sx"]
    lat = g["north"] - (r + 0.5) * g["sy"]
    x, y = TO_GRID.transform(lon, lat, errcheck=True)
    return (x - w * 1000) / SCALE - 0.5, (n * 1000 - y) / SCALE - 0.5


def resample(mosaic, out, coordinates):
    """Stream across original tile boundaries. Check actual inverse at grid midpoints."""
    errors = []
    border = math.inf
    for row in range(0, out.shape[0], BLOCK):
        for col in range(0, out.shape[1], BLOCK):
            patch = out[row : row + BLOCK, col : col + BLOCK]
            h, w = patch.shape[:2]
            if w % STEP or h % STEP:
                raise ValueError("Unexpected output grid")
            rr, cc = np.mgrid[0 : h + 1 : STEP, 0 : w + 1 : STEP]
            x, y = coordinates(row + rr, col + cc)
            x0, y0 = int(np.floor(x.min())), int(np.floor(y.min()))
            x1, y1 = int(np.ceil(x.max())) + 1, int(np.ceil(y.max())) + 1
            border = min(border, x0, y0, mosaic.shape[1] - x1, mosaic.shape[0] - y1)
            if border < 1:
                raise ValueError("Outside source coverage")
            # A step of 32 matches OpenCV's 5-bit interpolation fractions exactly.
            gx, gy = np.meshgrid(
                np.arange(w, dtype="f") / STEP, np.arange(h, dtype="f") / STEP
            )
            mx, my = [
                cv2.remap((axis - origin).astype("f"), gx, gy, cv2.INTER_LINEAR)
                for axis, origin in [(x, x0), (y, y0)]
            ]
            ax, ay = coordinates(
                row + rr[:-1, :-1] + STEP // 2, col + cc[:-1, :-1] + STEP // 2
            )
            mid = np.s_[STEP // 2 :: STEP, STEP // 2 :: STEP]
            errors.append(
                float(np.hypot(ax - x0 - mx[mid], ay - y0 - my[mid]).max()) * SCALE
            )
            patch[:] = cv2.remap(mosaic[y0:y1, x0:x1], mx, my, cv2.INTER_LINEAR)
    if not max(errors) < 0.001:
        raise ValueError("Grid approximation exceeds 1 mm")
    return dict(
        minimum_source_margin_m=border * SCALE,
        grid_midpoint_error_m=max(errors),
        grid_midpoints=out.shape[0] * out.shape[1] // STEP**2,
    )


def build(site):
    WORK.mkdir(parents=True, exist_ok=True)
    w, _, _, n = BOUNDS[site]
    native = np.lib.format.open_memmap(
        WORK / f"{site}.lv95.npy", "w+", np.uint8, (*shape(site), 3)
    )
    for x, y in cells(site):
        r, c = (n - y - 1) * PIXELS, (x - w) * PIXELS
        native[r : r + PIXELS, c : c + PIXELS] = source(site, x, y)
    native.flush()
    g = grid(site)
    path = WORK / f"{site}.npy"
    out = np.lib.format.open_memmap(path, "w+", np.uint8, (g["height"], g["width"], 3))
    audit = resample(native, out, lambda r, c: source_xy(site, g, r, c))
    out.flush()
    report = dict(grid=g, tiles=len(cells(site)), **audit)
    path.with_suffix(".json").write_text(
        json.dumps(report, sort_keys=True, indent=2) + "\n"
    )
    print(site, report, flush=True)


def open_map(site):
    path = WORK / f"{site}.npy"
    array = np.load(path, allow_pickle=False, mmap_mode="r")
    g = grid(site)
    if not (
        array.dtype == np.uint8
        and array.shape == (g["height"], g["width"], 3)
        and array.flags.c_contiguous
        and path.stat().st_size == array.offset + array.nbytes
    ):
        raise ValueError("Unexpected map layout")
    return np.asarray(array)


if __name__ == "__main__":
    for site in BOUNDS:
        build(site)
