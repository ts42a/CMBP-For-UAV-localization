"""Model-side code. Only one untagged request is permitted on the pipe at a time."""

import json
import sys
import numpy as np
import yaml
from scripts.p0_next import blind
from scripts.predictor.map_features import TEX
from dino_embedder import DinoGlobalEmbedder
from patch_verify import PatchVerifier

from .isolate import ROOT, STATIC, check

FIX_FIELDS = (
    "geo_verify_status",
    "used_homography",
    "fine_inliers",
    "pred_lat",
    "pred_lon",
    "n_window_tiles",
    "n_candidates",
)


def texture_features(index, table, p):
    """Frozen feature reduction on a complete map-only table, in original tile order."""
    win = index.window(p.latitude, p.longitude, p.radius)
    nearest = int(np.argmin(blind.dist_m(index, p.latitude, p.longitude)))
    members = win if len(win) else [nearest]
    row = {"log_radius": float(np.log(p.radius)), "n_window_tiles": len(win)}
    for i, k in enumerate(TEX):
        row["tex_near_" + k] = float(table[nearest, i])
        # Match the frozen reduction of a list of Python floats, down to order and dtype.
        row["tex_win_" + k] = float(np.mean(table[members, i].tolist()))
    return row


def request(line, stream, role, index, table, resources, *, crosscheck=False):
    payload = json.loads(line)
    check(
        type(payload) is list and len(payload) == (3 if role == "predict" else 5),
        "Unexpected request",
    )
    p = blind.Prior(*payload[:3])
    if role == "predict":
        fields = texture_features(index, table, p)
        if crosscheck:
            check(
                fields == blind.features(index, p),
                "Disagreement with frozen feature extractor",
            )
        a, b = blind.predict(fields)
        check(a == 0.5 and 0 <= b <= 1, "Bad forecast")
        return dict(baseline=a, texture=b, n_window_tiles=fields["n_window_tiles"])
    check(role == "match", "Wrong phase")
    h, w = payload[3:]
    check(
        type(h) is int and type(w) is int and 0 < h <= 6144 and 0 < w <= 6144,
        "Unexpected shape",
    )
    raw = stream.read(h * w * 3)
    check(len(raw) == h * w * 3, "Incomplete query")
    rgb = np.frombuffer(raw, dtype=np.uint8).reshape(h, w, 3)
    result = blind.localize(index, p, rgb, *resources)
    check(not index.tile_cache, "Query cache survived localization")
    return {field: result[field] for field in FIX_FIELDS}


def resources_for(role, index, table):
    n = len(index.tiles)
    check(np.isfinite(table).all(), "Invalid map")
    if role == "predict":
        check(
            table.shape == (n, 5) and table.dtype == np.float64, "Missing texture rows"
        )
        return ()
    check(
        role == "match"
        and table.shape == (n, 384)
        and table.dtype == np.float32
        and np.allclose(np.linalg.norm(table, axis=1), 1, atol=1e-5),
        "Bad descriptor table",
    )
    index.embs = table
    model = DinoGlobalEmbedder(device="cpu")
    cfg = yaml.safe_load((ROOT / "configs/matcher_stage4_frozen.yaml").read_text())
    return model, cfg, PatchVerifier(model.model, cfg["fine_match"])


def serve(role, site, grid, image):
    index = blind.map_index(grid, image)
    ext = "texture" if role == "predict" else "embedding"
    table = np.load(STATIC / f"{site}.{ext}.npy", allow_pickle=False, mmap_mode="r")
    resources = resources_for(role, index, table)
    stream = sys.stdin.buffer
    print("ready", flush=True)
    first = True
    while True:
        line = stream.readline(512)
        if not line:
            return
        result = request(line, stream, role, index, table, resources, crosscheck=first)
        del line
        first = False
        print(json.dumps(result, allow_nan=False), flush=True)
        del result
