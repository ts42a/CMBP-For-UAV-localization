"""Exercise the entire input boundary on generated samples. Takes no source files."""

import json
import cv2
import numpy as np
import yaml

from . import blind
from .heig_fetch import ROOT
from scripts.label_windowed import is_accepted
from dino_embedder import DinoGlobalEmbedder
from patch_verify import PatchVerifier


def main():
    config = yaml.safe_load((ROOT / "configs/matcher_stage4_frozen.yaml").read_text())
    # The only in-range tile is centred on the origin. Its 2x context equals the query.
    grid = dict(
        height=3072,
        width=3072,
        north=0.003072,
        west=-0.003072,
        sx=0.000002,
        sy=0.000002,
    )
    rng = np.random.default_rng(43)
    image = cv2.resize(
        rng.integers(0, 256, (96, 96, 3), np.uint8),
        (3072, 3072),
        interpolation=cv2.INTER_NEAREST,
    )
    prior = blind.Prior(0.0, 0.0, 100)
    index = blind.map_index(grid, image)
    p = blind.predict(blind.features(index, prior))
    embedder = DinoGlobalEmbedder(device="cpu")
    index = blind.map_index(grid, image, embedder=embedder)
    verifier = PatchVerifier(embedder.model, config["fine_match"])
    result = blind.localize(
        index, prior, image[512:-512, 512:-512], embedder, config, verifier
    )
    if not (
        p[0] == 0.5
        and 0 <= p[1] <= 1
        and not index.tile_cache
        and result["n_window_tiles"] == 1
        and is_accepted(config["accept_rule"], result)
        and abs(result["pred_lat"]) < 1e-6
        and abs(result["pred_lon"]) < 1e-6
    ):
        raise ValueError("Synthetic identity verification failed")
    print(
        json.dumps(
            dict(
                synthetic=True,
                tiles=len(index.tiles),
                inliers=result["fine_inliers"],
                error_deg=[result["pred_lat"], result["pred_lon"]],
                cache_empty=True,
            )
        )
    )


if __name__ == "__main__":
    main()
