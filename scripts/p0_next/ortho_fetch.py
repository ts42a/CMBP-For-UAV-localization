"""Fetch complete 1 km swisstopo orthophoto tiles with official STAC checksums."""

from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
from .heig_fetch import ROOT, fetch

OUT = ROOT / "datasets/raw/p0_verified/swissimage"
BOUNDS = {"yverdon": (2537, 1178, 2544, 1185), "vufflens": (2527, 1154, 2535, 1163)}
BOX = {
    "yverdon": "6.6131,46.7501,6.7058,46.8139",
    "vufflens": "6.4856,46.5332,6.5914,46.6151",
}
URL = "https://data.geo.admin.ch/api/stac/v0.9/collections/ch.swisstopo.swissimage-dop10/items"
BASE = "https://data.geo.admin.ch/ch.swisstopo.swissimage-dop10"
PIN = ROOT / "configs/p0_next_ortho.json"


def cells(site):
    w, s, e, n = BOUNDS[site]
    return [(x, y) for x in range(w, e) for y in range(s, n)]


def name(x, y):
    return f"swissimage-dop10_2023_{x}-{y}_0.1_2056.tif"


def catalogue(site):
    found = {}
    url = URL + "?bbox=" + BOX[site] + "&limit=1000"
    for i in range(6):
        if not url or not url.startswith(URL + "?"):
            break
        path = OUT / (site + (f"_{i}" if i else "") + ".json")
        if not path.exists():
            fetch(url, path, 2000000).replace(path)
        page = json.loads(path.read_text())
        for rec in page["features"]:
            key = rec["id"] + "_0.1_2056.tif"
            if key in rec["assets"]:
                asset = rec["assets"][key]
                checksum = asset["checksum:multihash"]
                if (
                    not checksum.startswith("1220")
                    or len(checksum) != 68
                    or key in found
                ):
                    raise ValueError(key)
                found[key] = checksum[4:].lower()
        url = next(
            (link["href"] for link in page["links"] if link["rel"] == "next"), None
        )
    return {name(x, y): found[name(x, y)] for x, y in cells(site)}


def check(path, digest):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
            raise ValueError(f"STAC digest mismatch {path.name}")


def download(key, digest):
    path = OUT / key
    item = key.split("_0.1_")[0]
    if not path.is_file():
        tmp = fetch(f"{BASE}/{item}/{key}", path, 180000000)
        check(tmp, digest)
        tmp.replace(path)
    else:
        check(path, digest)
    return key


def main():
    if PIN.exists():
        pinned = json.loads(PIN.read_text())
    else:
        pinned = {k: v for site in BOUNDS for k, v in catalogue(site).items()}
        PIN.write_text(json.dumps(pinned, indent=2, sort_keys=True) + "\n")
    if set(pinned) != {name(x, y) for site in BOUNDS for x, y in cells(site)}:
        raise ValueError("Incomplete catalogue")
    with ThreadPoolExecutor(5) as pool:
        for i, work in enumerate(
            as_completed([pool.submit(download, k, v) for k, v in pinned.items()]), 1
        ):
            print(i, len(pinned), work.result(), flush=True)


if __name__ == "__main__":
    main()
