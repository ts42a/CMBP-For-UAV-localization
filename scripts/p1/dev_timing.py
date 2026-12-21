"""Measure per-opportunity cost of the Chinese replay with the map index in memory."""

from __future__ import annotations

import platform
import time

from .dev_models import OUTPUT, ROOT, development, frozen, require

import cv2
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from scripts.predictor.map_features import (
    MapFeatureService,
    RegionIndex,
    TileSpec,
    dist_m,
    load_region,
    TEX,
)


def forecast(service, lat, lon, radius, model, texture):
    idx = service.idx
    win = idx.window(lat, lon, radius)
    row = dict(log_radius=float(np.log(radius)), n_window_tiles=len(win))
    mode = "geometry"
    if texture:
        mode = "texture"
        near = int(np.argmin(dist_m(idx, lat, lon)))
        local = service.texture(near)
        window = [service.texture(int(i)) for i in win] if len(win) else [local]
        for k in TEX:
            row["tex_near_" + k] = local[k]
            row["tex_win_" + k] = float(np.mean([r[k] for r in window]))
    x = frozen.design(row, frozen.COLUMNS[mode])
    return frozen.evaluate(x, model), len(win)


def measure(service, prior, model, texture, target, n):
    durations = []
    for _ in range(n):
        start = time.perf_counter_ns()
        score, count = forecast(service, *prior, model, texture)
        durations.append((time.perf_counter_ns() - start) / 1e6)
        require(abs(score - target) < 1e-6, "Unexpected map or model output")
    return count, float(np.median(durations))


def run():
    data, keep, pred = development()
    # Skip any run without the corresponding fold-specific saved values.
    locked = pd.read_csv(OUTPUT / "locked.csv", dtype={"region": str})
    require(
        locked.equals(
            locked.drop_duplicates(["region", "filename", "radius_m", "offset_k"])
        )
        and locked[["region", "filename", "radius_m", "offset_k"]].equals(
            pred.loc[keep, ["region", "filename", "radius_m", "offset_k"]].reset_index(
                drop=True
            )
        ),
        "Saved scores out of order",
    )
    sample = data.df.loc[keep].reset_index(drop=True)
    rows = []
    for group in sorted(set(data.group)):
        tr = np.flatnonzero(data.group != group)
        models = [
            frozen.fit_map(x, data.y, data.group, tr) for x in (data.extra, data.tex)
        ]
        for region, flight in sample[sample.group_7 == group].groupby("region"):
            print("Timing Chinese map", region, flush=True)
            rasters, tiles = load_region(region, TileSpec(1024, 512))
            require(
                all(
                    p.path.resolve().is_relative_to(
                        ROOT / "datasets/raw/UAV_VisLoc_dataset"
                    )
                    for p in rasters
                ),
                "Wrong development map",
            )
            # No embeddings or query matching are needed for either forecast.
            idx = RegionIndex(tiles, rasters, None)
            for radius, sub in flight.groupby("radius_m"):
                i = sub.index[len(sub) // 2]
                row = sample.loc[i]
                prior = (row.center_lat, row.center_lon, radius)
                service = MapFeatureService(idx)
                count, geo = measure(
                    service, prior, models[0], False, locked.geometry.iloc[i], 30
                )
                _, cold = measure(
                    service, prior, models[1], True, locked.texture.iloc[i], 1
                )
                _, warm = measure(
                    service, prior, models[1], True, locked.texture.iloc[i], 30
                )
                rows.append(
                    dict(
                        region=region,
                        radius_m=radius,
                        tiles=count,
                        geometry_ms=geo,
                        texture_uncached_ms=cold,
                        texture_cached_ms=warm,
                        system=platform.system(),
                        machine=platform.machine(),
                    )
                )
    result = pd.DataFrame(rows)
    require(len(result) == 30, "Incomplete timing sample")
    result.to_csv(ROOT / "reports/p1/dev_timing.csv", index=False)
    print(
        result.groupby("radius_m")[
            ["geometry_ms", "texture_uncached_ms", "texture_cached_ms"]
        ].median()
    )


if __name__ == "__main__":
    cv2.setNumThreads(1)
    with threadpool_limits(1):
        run()
