"""One-attempt contract. No paths, identifiers, timestamps, history or outcomes."""

from dataclasses import dataclass
from math import isfinite
import numpy as np

from scripts.p0.transfer import COLUMNS, design, forecast
from scripts.predictor.map_features import MapFeatureService, dist_m, TEX
from tile_index import TileSpec, build_tiles
from region_map import Raster
from windowed_matcher import RegionIndex, M_PER_DEG_LAT, M_PER_DEG_LON_EQ


@dataclass(frozen=True, slots=True)
class Prior:
    latitude: float
    longitude: float
    radius: int

    def __post_init__(self):
        if not (
            type(self.latitude) is float
            and -90 < self.latitude < 90
            and type(self.longitude) is float
            and -180 <= self.longitude <= 180
            and type(self.radius) is int
            and self.radius in (100, 300, 1000)
        ):
            raise ValueError("Invalid search input")


def map_index(grid, rgb, *, embedder=None):
    """Build in tile order from the map. Never import externally supplied embeddings."""
    from dino_embedder import DinoGlobalEmbedder

    if set(grid) != {"height", "width", "west", "north", "sx", "sy"} or not all(
        isfinite(x) for x in grid.values()
    ):
        raise ValueError("Map grid")
    if (
        type(rgb) is not np.ndarray
        or rgb.shape != (grid["height"], grid["width"], 3)
        or rgb.dtype != np.uint8
        or min(grid["sx"], grid["sy"]) <= 0
    ):
        raise ValueError("Invalid map samples")
    raster = Raster(0, None, "", sat=rgb, **grid)
    tiles = build_tiles(
        raster.height,
        raster.width,
        raster.west,
        raster.north,
        raster.sx,
        raster.sy,
        TileSpec(1024, 512),
    )
    if not tiles:
        raise ValueError("No search tiles")
    embeddings = None
    if embedder is not None:
        if (
            type(embedder) is not DinoGlobalEmbedder
            or embedder.image_size != 224
            or embedder.device.type != "cpu"
        ):
            raise ValueError("Frozen CPU embedder required")
        embeddings = embedder.embed_rgb_arrays(
            [rgb[t.row0 : t.row1, t.col0 : t.col1] for t in tiles]
        )
    if embeddings is not None and (
        embeddings.shape != (len(tiles), 384)
        or not np.isfinite(embeddings).all()
        or not np.allclose(np.linalg.norm(embeddings, axis=1), 1, atol=1e-5)
    ):
        raise ValueError("Map embeddings")
    return RegionIndex(tiles, [raster], embeddings)


def margin_px(grid, prior):
    """Lower bound for the full search disc plus largest verification crop."""
    j = (prior.longitude - grid["west"]) / grid["sx"]
    i = (grid["north"] - prior.latitude) / grid["sy"]
    rx = prior.radius / (
        M_PER_DEG_LON_EQ * np.cos(np.radians(prior.latitude)) * grid["sx"]
    )
    ry = prior.radius / (M_PER_DEG_LAT * grid["sy"])
    return float(
        min(j - rx, grid["width"] - j - rx, i - ry, grid["height"] - i - ry) - 1536
    )


def features(index, prior):
    """Same texture and window rules as MapFeatureService, with no embedding features."""
    if type(prior) is not Prior:
        raise ValueError("One prior required")
    service = MapFeatureService(index)
    win = index.window(prior.latitude, prior.longitude, prior.radius)
    nearest = int(np.argmin(dist_m(index, prior.latitude, prior.longitude)))
    tiles = [service.texture(int(j)) for j in win] or [service.texture(nearest)]
    data = {"log_radius": float(np.log(prior.radius)), "n_window_tiles": len(win)}
    for k in TEX:
        data["tex_near_" + k] = float(service.texture(nearest)[k])
        data["tex_win_" + k] = float(np.mean([row[k] for row in tiles]))
    design(data, COLUMNS["texture"])
    return data


def predict(data):
    if type(data) is not dict or any(type(k) is not str for k in data):
        raise ValueError("Numeric feature dictionary required")
    return forecast(data)


def query_bgr(rgb):
    if (
        type(rgb) is not np.ndarray
        or rgb.ndim != 3
        or rgb.shape[-1] != 3
        or rgb.dtype != np.uint8
    ):
        raise ValueError("Expected untagged RGB array")
    return rgb[:, :, ::-1].copy(order="C")


def localize(index, prior, rgb, embedder, frozen, verifier):
    """One isolated attempt for a future evaluator. No references or label support."""
    from windowed_matcher import QueryContext, localize_windowed

    if type(prior) is not Prior or index.embs is None:
        raise ValueError("One prior and map embeddings required")
    index.clear_cache()
    try:
        ctx = QueryContext(query_bgr(rgb), embedder, frozen, verifier)
        return localize_windowed(
            ctx,
            index,
            prior.latitude,
            prior.longitude,
            float(prior.radius),
            frozen,
            verifier,
        )
    finally:
        index.clear_cache()
