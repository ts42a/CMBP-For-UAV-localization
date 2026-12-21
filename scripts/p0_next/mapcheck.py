"""Verify resampled pixels with direct projection and interpolation across every tile seam."""

import json
import hashlib
import numpy as np
from .mosaic import WORK, BOUNDS, TO_GEO, TO_GRID, grid, open_map, cells, source


def test_points(site):
    w, s, e, n = BOUNDS[site]
    points = []
    for x, y in cells(site):
        for a in (200, 500, 800):
            for b in (200, 500, 800):
                points.append((1000 * x + a, 1000 * y + b))
        for fraction in (200, 500, 800):
            for shift in (-0.05, 0.05):
                if x > w:
                    points.append((1000 * x + shift, 1000 * y + fraction))
                if y > s:
                    points.append((1000 * x + fraction, 1000 * y + shift))
    return np.array(points).T


def audit(site):
    g = grid(site)
    image = open_map(site)
    lon, lat = TO_GEO.transform(*test_points(site), errcheck=True)
    col = ((lon - g["west"]) / g["sx"]).astype(int)
    row = ((g["north"] - lat) / g["sy"]).astype(int)
    if not (
        (row >= 0) & (row < image.shape[0]) & (col >= 0) & (col < image.shape[1])
    ).all():
        raise ValueError("Probe outside map")
    # Map each actual output pixel centre directly to input-space 20 cm indices.
    e, n = TO_GRID.transform(
        g["west"] + (col + 0.5) * g["sx"],
        g["north"] - (row + 0.5) * g["sy"],
        errcheck=True,
    )
    ci = e * 5 - 0.5
    ri = n * 5 - 0.5
    expected = np.zeros((len(ci), 3))
    weights = np.zeros(len(ci))
    seam = np.zeros(len(ci), bool)
    for x, y in cells(site):
        original = source(site, x, y)
        for dc in (0, 1):
            for dr in (0, 1):
                a, b = ci.astype(int) + dc, ri.astype(int) + dr
                mask = (a // 5000 == x) & (b // 5000 == y)
                valid = (1 - np.abs(a - ci)) * (1 - np.abs(b - ri))
                expected[mask] += (
                    original[4999 - b[mask] % 5000, a[mask] % 5000] * valid[mask, None]
                )
                weights[mask] += valid[mask]
                seam |= (a // 5000 != ci.astype(int) // 5000) | (
                    b // 5000 != ri.astype(int) // 5000
                )
    if np.any(np.abs(weights - 1) > 1e-8) or not seam.any():
        raise ValueError("Missing input support")
    error = np.abs(image[row, col] - expected)
    if not error.max() <= 10:
        raise ValueError(f"Grid sampling disagreement: {error.max()}")
    with (WORK / f"{site}.npy").open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return dict(
        map_sha256=digest,
        cells=len(cells(site)),
        samples=len(col),
        straddling=int(sum(seam)),
        mean_abs_channel_error=float(error.mean()),
        max_abs_channel_error=float(error.max()),
    )


if __name__ == "__main__":
    for site in BOUNDS:
        result = audit(site)
        print(site, result, flush=True)
        (WORK / f"{site}.check.json").write_text(
            json.dumps(result, sort_keys=True, indent=2) + "\n"
        )
