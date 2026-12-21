"""Run the same stream and model boundary on a generated equatorial map only."""

import sys
import tempfile
from pathlib import Path
import json
import os
import subprocess
import time
import numpy as np
import cv2

from .isolate import BASE, ROOT, check, probe, profile


def generated():
    rng = np.random.default_rng(24)
    return cv2.resize(
        rng.integers(0, 256, (96, 96, 3), np.uint8),
        (3072, 3072),
        interpolation=cv2.INTER_NEAREST,
    )


def child(role):
    probe()
    from . import inference
    from scripts.predictor.map_features import tile_texture, TEX
    from dino_embedder import DinoGlobalEmbedder
    from scripts.p0_next import blind
    import torch

    torch.set_num_interop_threads(1)
    cv2.setNumThreads(1)
    g = dict(
        height=3072,
        width=3072,
        north=0.003072,
        west=-0.003072,
        sx=0.000002,
        sy=0.000002,
    )
    image = generated()
    idx = blind.map_index(g, image)
    chunks = [image[t.row0 : t.row1, t.col0 : t.col1] for t in idx.tiles]
    inference.STATIC = Path(os.environ["TMPDIR"])
    if role == "predict":
        rows = [tile_texture(x) for x in chunks]
        np.save(
            inference.STATIC / "mock.texture.npy",
            np.asarray([[r[k] for k in TEX] for r in rows]),
        )
    else:
        np.save(
            inference.STATIC / "mock.embedding.npy",
            DinoGlobalEmbedder(device="cpu").embed_rgb_arrays(chunks),
        )
    inference.serve(role, "mock", g, image)


def scenario(role):
    from . import broker

    with tempfile.TemporaryDirectory(dir=BASE) as directory:
        temp = Path(directory)
        os.mkdir(temp / "samples")
        pixels = generated()[512:-512, 512:-512].tobytes()
        (temp / "samples" / "opaque.rgb").write_bytes(pixels)
        p = dict(pixels_sha256=broker.score.digest(pixels), height="2048", width="2048")
        broker.PRIVATE = temp
        with tempfile.TemporaryDirectory(dir=BASE) as scratch:
            env = dict(
                PATH="/usr/bin:/bin",
                LANG="en_US.UTF-8",
                HOME=str(Path.home()),
                OMP_NUM_THREADS="2",
                TORCH_HOME=str(Path.home() / ".cache/torch"),
                VECLIB_MAXIMUM_THREADS="2",
                TMPDIR=scratch,
                MPLCONFIGDIR=scratch,
                PYTHONHASHSEED="0",
                CMBL_EXECUTION_BACKEND="mac-cpu",
            )
            cmd = [
                "/usr/bin/sandbox-exec",
                "-p",
                profile(role, "yverdon", scratch),
                sys.executable,
                "-B",
                "-m",
                "scripts.p1.rehearse",
                role,
            ]
            with subprocess.Popen(
                cmd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, cwd=ROOT
            ) as proc:
                check(proc.stdout.readline() == b"ready\n", "Isolated setup failed")
                for k, r in enumerate((100, 300, 100)):
                    row = dict(
                        latitude="0",
                        longitude="0",
                        radius=str(r),
                        attempt=str(k),
                        photo="opaque",
                    )
                    start = time.monotonic()
                    result = broker.send(proc, role, row, p)
                    check(
                        result["n_window_tiles"] == (21 if r == 300 else 1),
                        "Unexpected search size",
                    )
                    if role == "match":
                        check(
                            result["fine_inliers"] == 1024
                            and result["pred_lat"] == result["pred_lon"] == 0.0,
                            "Unexpected match",
                        )
                    print(
                        json.dumps([role, r, time.monotonic() - start, result]),
                        flush=True,
                    )
                proc.stdin.close()
                check(proc.wait() == 0, "Exit")


if __name__ == "__main__":
    if len(sys.argv) == 2:
        child(sys.argv[1])
    else:
        for k in ("predict", "match"):
            scenario(k)
