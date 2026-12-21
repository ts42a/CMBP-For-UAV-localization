"""Fetch the frozen 2019 swisstopo tiles and Swiss LN02 conversion grid."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "datasets/raw/p0_verified/elevation"
GRID = "ch_swisstopo_chgeo2004_ETRS89_LN02.tif"
GRID_SHA = "ec9638c152f4519278b3e7a781d1a7c2769bd54de39accec099bd5036f4fd214"
# West, south, east and north tile edges in kilometres (upper limits exclusive).
BOUNDS = {"vufflens": (2530, 1157, 2532, 1160), "yverdon": (2540, 1181, 2541, 1182)}
PRODUCTS = (("swissalti3d", 2), ("swisssurface3d-raster", 0.5))
# SHA-256 from the public STAC file:checksum multihash (1220 prefix removed).
TILE_SHA = {
    "swissalti3d_2019_2530-1157_2_2056_5728.tif": "3f0a1bb2347401fff80805dbde02757464236bbb05c8d11a7484674fd6032a84",
    "swissalti3d_2019_2530-1158_2_2056_5728.tif": "f3e6f4b99453a32619d55c0b430442a5e53e66c18a52d0f28272cae1c4c5fef1",
    "swissalti3d_2019_2530-1159_2_2056_5728.tif": "68e3c85a4c6fb8cd7182edd71c75c1f15a993ff9632154da5a0b16a8d8140148",
    "swissalti3d_2019_2531-1157_2_2056_5728.tif": "28ece560c4861b8ec4cb824ec28afa6c5e0e26fe2dad78c7497a1a9b7b129eb2",
    "swissalti3d_2019_2531-1158_2_2056_5728.tif": "f10e48bb811aa72cd1354a4cb241be6b06e464a827720db30f023b8f1023df9e",
    "swissalti3d_2019_2531-1159_2_2056_5728.tif": "d6e1a8358e63d7b7a0a8b84e7f00bc1515f5ee2b759e816464d41d1c96f9f1a3",
    "swissalti3d_2019_2540-1181_2_2056_5728.tif": "6bb636dd6789bcc078b3c62e065664d1c17a9d5a721c6af25414d690895054ba",
    "swisssurface3d-raster_2019_2530-1157_0.5_2056_5728.tif": "bb2532966c830bb1e2bf215af8f24dcfd4d28faf5f40237849756dd3dc9b7c20",
    "swisssurface3d-raster_2019_2530-1158_0.5_2056_5728.tif": "b11716117bab9bc431346b493b3abf702575e9c060af9535154ce3d96ccd32fa",
    "swisssurface3d-raster_2019_2530-1159_0.5_2056_5728.tif": "17a634e1eef0ea8034b3aad5edb9fa9318d52180bb649de08cde296ae9113655",
    "swisssurface3d-raster_2019_2531-1157_0.5_2056_5728.tif": "5889a6aceaecc345fa60ca328f3ae2b32a280e1cb281b70c382529539d9a909c",
    "swisssurface3d-raster_2019_2531-1158_0.5_2056_5728.tif": "7ad08fbd66790db4934004b656f90d6fe3c561bce927fe17a1c37e2f9278a4bb",
    "swisssurface3d-raster_2019_2531-1159_0.5_2056_5728.tif": "0a661e1659a27374da22472382ad6b56ac18203c4e96948d6e37c7c1f772cdb1",
    "swisssurface3d-raster_2019_2540-1181_0.5_2056_5728.tif": "4c372304761eb582858caf572562fb57200a854727b060200ad93c003cc469eb",
}


def filename(e, n, surface):
    product, spacing = PRODUCTS[surface]
    return f"{product}_2019_{e}-{n}_{spacing}_2056_5728.tif"


def url(name):
    if name == GRID:
        return "https://cdn.proj.org/" + GRID
    product = name.split("_")[0]
    item = name.rsplit("_", 3)[0]
    return f"https://data.geo.admin.ch/ch.swisstopo.{product}/{item}/{name}"


def verify(file, name):
    with file.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != (GRID_SHA if name == GRID else TILE_SHA[name]):
        raise ValueError(f"Changed or incomplete file {name}")
    return digest


def fetch(name):
    target = OUT / name
    file = target if target.is_file() else target.with_suffix(".partial")
    if file != target:
        subprocess.run(
            [
                "curl",
                "--proto",
                "=https",
                "--retry",
                "3",
                "--fail",
                "--silent",
                "--show-error",
                "--location",
                "--max-filesize",
                "35000000",
                "--connect-timeout",
                "25",
                "--max-time",
                "150",
                "-o",
                str(file),
                url(name),
            ],
            check=True,
        )
    digest = verify(file, name)
    if file != target:
        file.replace(target)
    return dict(file=name, source=url(name), sha256=digest, bytes=target.stat().st_size)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        entries = list(pool.map(fetch, [GRID, *TILE_SHA]))
    (OUT / "sources.json").write_text(json.dumps(entries, indent=2) + "\n")
    print(
        "Verified", len(entries), "sources,", sum(e["bytes"] for e in entries), "bytes"
    )
