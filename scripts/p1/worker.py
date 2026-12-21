"""Map preparation and one-at-a-time prediction or localization. No custody access."""

import sys
import io
from .isolate import probe

import json
import time
import numpy as np
import torch
import cv2
from scripts.p0_next import blind
from scripts.predictor.map_features import tile_texture, TEX
from dino_embedder import DinoGlobalEmbedder
from .isolate import MAPS, check


def load_map(site):
    metadata = json.loads((MAPS / (site + ".json")).read_text())
    return metadata["grid"], np.asarray(
        np.load(MAPS / (site + ".npy"), allow_pickle=False, mmap_mode="r")
    )


def prepare(role, site, offset=0, end=None):
    g, image = load_map(site)
    if role == "embeddings":
        idx = blind.map_index(g, image, embedder=DinoGlobalEmbedder(device="cpu"))
        out = idx.embs
    else:
        idx = blind.map_index(g, image)
        out = []
        for t in idx.tiles[offset:end]:
            f = tile_texture(image[t.row0 : t.row1, t.col0 : t.col1])
            out.append([f[k] for k in TEX])
        out = np.array(out, dtype=np.float64)
    check(np.isfinite(out).all(), "Non-finite descriptor")
    buffer = io.BytesIO()
    np.save(buffer, out, allow_pickle=False)
    sys.stdout.buffer.write(buffer.getvalue())


def main():
    probe()
    role, site, *args = sys.argv[1:]
    cv2.setNumThreads(1)
    torch.set_num_interop_threads(1)
    if role == "smoke":
        from scripts.p0_next.smoke import main as smoke

        t = time.monotonic()
        smoke()
        print(
            "seconds",
            time.monotonic() - t,
            "threads",
            torch.get_num_threads(),
            flush=True,
        )
    elif role in ("embeddings", "texture"):
        prepare(role, site, *map(int, args))
    else:
        from .inference import serve

        serve(role, site, *load_map(site))


if __name__ == "__main__":
    main()
