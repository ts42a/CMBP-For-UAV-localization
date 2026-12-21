"""Read frozen Swiss LV95 terrain and surface tiles, with a local LN02 transformation."""

import numpy as np
from pyproj import Transformer

from .elevation_fetch import BOUNDS, GRID, OUT, PRODUCTS, filename, verify


def _transformer():
    # PROJ's EPSG:2056+5728 -> EPSG:4979 operation. Require the pinned local
    # CHGeo2004 + HTRANS grid explicitly. Never use a ballpark height pass-through.
    grid = OUT / GRID
    verify(grid, GRID)
    return Transformer.from_pipeline(
        "proj=pipeline step inv proj=somerc lat_0=46.9524055555556 "
        "lon_0=7.43958333333333 k_0=1 x_0=2600000 y_0=1200000 ellps=bessel "
        "step proj=push v_3 step proj=cart ellps=bessel "
        "step proj=helmert x=674.374 y=15.056 z=405.346 "
        "step inv proj=cart ellps=GRS80 step proj=pop v_3 "
        f'step proj=vgridshift grids="{grid}" multiplier=1 '
        "step proj=unitconvert xy_in=rad xy_out=deg"
    )


def _read(site, surface):
    import rasterio

    w, s, e, n = BOUNDS[site]
    spacing = PRODUCTS[surface][1]
    size = int(1000 / spacing)
    field = np.empty(((n - s) * size, (e - w) * size), dtype=np.float32)
    for x in range(w, e):
        for y in range(s, n):
            name = filename(x, y, surface)
            path = OUT / name
            verify(path, name)
            with rasterio.open(path) as src:
                if not (
                    src.crs.to_epsg() == 2056
                    and src.count == 1
                    and src.shape == (size, size)
                    and src.res == (spacing, spacing)
                    and src.bounds
                    == (1000 * x, 1000 * y, 1000 * (x + 1), 1000 * (y + 1))
                    and src.tags().get("AREA_OR_POINT") == "Area"
                ):
                    raise ValueError(f"Unexpected LV95 geometry in {name}")
                tile = src.read(1, masked=True)
                if np.ma.is_masked(tile) or not np.isfinite(tile.data).all():
                    raise ValueError(f"Missing terrain data in {name}")
                i, j = (n - 1 - y) * size, (x - w) * size
                field[i : i + size, j : j + size] = tile.data
    return field


def _broadcast(*values):
    data = np.broadcast_arrays(*(np.asarray(v, dtype=float) for v in values))
    if not all(np.isfinite(d).all() for d in data):
        raise ValueError("Non-finite coordinates")
    return data


def _sample(field, col, row):
    """Bilinear sample relative to pixel centres, with no border extrapolation."""
    rows, cols = field.shape
    if np.any((col < 0) | (row < 0) | (col > cols - 1) | (row > rows - 1)):
        raise ValueError("Requested point outside valid elevation grid")
    i = np.minimum(row.astype(np.intp), rows - 2)
    j = np.minimum(col.astype(np.intp), cols - 2)
    a, b = col - j, row - i
    top = (1 - a) * field[i, j] + a * field[i, j + 1]
    bottom = (1 - a) * field[i + 1, j] + a * field[i + 1, j + 1]
    return (1 - b) * top + b * bottom


class Terrain:
    """Sample bare ground or 2019 surface in metres at LV95 easting/northing."""

    def __init__(self, site):
        if site not in BOUNDS:
            raise ValueError(f"Unknown Swiss survey area {site!r}")
        self.site = site
        self.bounds = tuple(1000 * a for a in BOUNDS[site])
        self._fields = {}
        self._tx = _transformer()

    def ln02(self, e, n, *, surface=False):
        """Return bilinear LV95/LN02 metres, accepting scalars or broadcast arrays."""
        e, n = _broadcast(e, n)
        w, _, _, top = self.bounds
        spacing = PRODUCTS[surface][1]
        if surface not in self._fields:
            self._fields[surface] = _read(self.site, surface)
        return _sample(
            self._fields[surface],
            (e - w) / spacing - 0.5,
            (top - n) / spacing - 0.5,
        )

    def to_wgs84(self, e, n, h):
        """LV95/LN02 metres to longitude, latitude in degrees and ellipsoidal metres."""
        data = _broadcast(e, n, h)
        if data[0].ndim == 0:
            return self._tx.transform(*map(float, data), errcheck=True)
        return self._tx.transform(*data, errcheck=True)

    def height(self, e, n, *, surface=False):
        """Return ellipsoidal metres on the Swiss realization of ETRS89 ≈ WGS84."""
        return self.to_wgs84(e, n, self.ln02(e, n, surface=surface))[2]
