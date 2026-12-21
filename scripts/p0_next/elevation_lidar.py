"""Retrieve swisstopo point clouds for the tiles containing survey targets."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import subprocess
from .elevation_fetch import BOUNDS, OUT

CELLS = {
    "yverdon": ((2540, 1181),),
    "vufflens": ((2531, 1158), (2531, 1159), (2531, 1157)),
}
# swissSURFACE3D 2019 file:checksum values, encoded as SHA-256.
SHA = {
    (2540, 1181): "7282a5d97b9f4204669d553dfad8ced05e7c5812a58b8e6bba89e9c4e3ad0aef",
    (2531, 1158): "d79f397e4f669485b8f0bd831edda0dd96cd9e35f2a636cd8b535dbb0f87007e",
    (2531, 1159): "c42654699a504c089d5b49b189313416229f96eac88113d6f816dc50ee8f38c1",
    (2531, 1157): "92ffceee7a2b9f710057ced3625504374cc31edf345e749ad092f351ff943c2f",
}


def archive(cell, *, download=False):
    x, y = cell
    item = f"swisssurface3d_2019_{x}-{y}"
    path = OUT / f"{item}_2056_5728.las.zip"
    url = f"https://data.geo.admin.ch/ch.swisstopo.swisssurface3d/{item}/{path.name}"
    tmp = path
    if download and not path.exists():
        OUT.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".partial")
        subprocess.run(
            [
                "curl",
                "--proto",
                "=https",
                "-fsSL",
                "--max-filesize",
                "160000000",
                "--continue-at",
                "-",
                "--connect-timeout",
                "20",
                "--speed-limit",
                "5000",
                "--speed-time",
                "90",
                "--max-time",
                "1500",
                "--retry",
                "3",
                "-o",
                str(tmp),
                url,
            ],
            check=True,
        )
    with tmp.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != SHA[cell]:
            raise ValueError(f"Unexpected point cloud digest: {tmp}")
    if tmp != path:
        tmp.replace(path)
    return path


def ortho_core():
    """Get only the seven full-resolution tiles, using the common map manifest."""
    from .ortho_fetch import PIN, download, name

    pins = json.loads(PIN.read_text())
    todo = [
        name(x, y)
        for w, s, e, n in BOUNDS.values()
        for x in range(w, e)
        for y in range(s, n)
    ]
    with ThreadPoolExecutor(4) as pool:
        for key in pool.map(lambda k: download(k, pins[k]), todo):
            print("Verified", key, flush=True)


def ground_intensity(cell):
    """Aggregate classified ground returns to the 0.5 m north-up surface lattice.

    The verified files are LAS 1.2, format 1, with cm coordinates relative to
    the SW tile corner. Stream without extracting the point clouds to disk.
    """
    import numpy as np
    import struct
    from zipfile import ZipFile

    x, y = cell
    count = np.zeros(2000**2, dtype=np.int32)
    total = np.zeros_like(count, dtype=np.float64)
    dtype = np.dtype(
        dict(
            names=["x", "y", "i", "class"],
            formats=["<i4", "<i4", "<u2", "u1"],
            offsets=[0, 4, 12, 15],
            itemsize=28,
        )
    )
    with ZipFile(archive(cell)) as z, z.open(f"{x}_{y}.las") as stream:
        header = stream.read(227)
        if not (
            header[:4] == b"LASF"
            and header[24:26] == bytes((1, 2))
            and struct.unpack_from("<HIIBH", header, 94) == (227, 227, 0, 1, 28)
            and struct.unpack_from("<6d", header, 131)
            == (0.01, 0.01, 0.01, x * 1000, y * 1000, 0)
        ):
            raise ValueError("Unexpected LiDAR record layout or coordinates")
        length = struct.unpack_from("<I", header, 107)[0]
        for k in range(0, length, 500000):
            size = min(length - k, 500000)
            data = np.frombuffer(stream.read(size * 28), dtype=dtype, count=size)
            # LAS 1.2 flags above the low five classification bits are excluded.
            ground = data[data["class"] == 2]
            ix = ground["x"] // 50
            iy = 1999 - ground["y"] // 50
            if np.any((ix < 0) | (ix >= 2000) | (iy < 0) | (iy >= 2000)):
                raise ValueError("Out-of-bounds point")
            indices = iy * 2000 + ix
            np.add.at(count, indices, 1)
            np.add.at(total, indices, np.log1p(ground["i"].astype(np.float64)))
        if stream.read(1):
            raise ValueError("Unexpected LAS trailer")
    return tuple(a.astype(np.float32).reshape(2000, 2000) for a in (total, count))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-orthos", action="store_true")
    args = parser.parse_args()
    if args.with_orthos:
        ortho_core()
    with ThreadPoolExecutor(2) as pool:
        for result in pool.map(lambda cell: archive(cell, download=True), SHA):
            print("Verified", result.name, flush=True)
