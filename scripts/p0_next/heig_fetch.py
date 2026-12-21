"""Download immutable HEIG-VD sources, verifying every blob before local use."""

from concurrent.futures import ThreadPoolExecutor
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from time import sleep
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "datasets/raw/p0_verified/heig"
BASE = "https://huggingface.co"
REPO = "heig-vd-geo/scop-datasets"
REV = "790f565a0c3fe2099549206edab87d764ca42e5a"
SITES = ["p4rtk_yverdon_2020", "p4rtk_mezieres"]


def fetch(url, dest, cap):
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".partial")
    for i in range(4):
        reply = subprocess.run(
            [
                "curl",
                "--proto",
                "=https",
                "--connect-timeout",
                "20",
                "--max-time",
                "650",
                "--max-filesize",
                str(max(65536, cap)),
                "-fsSL",
                "-o",
                str(tmp),
                url,
            ],
            check=False,
        )
        if reply.returncode == 0:
            return tmp
        sleep(2**i)
    raise RuntimeError(dest.name)


def validate(data, rec):
    if len(data) != rec["size"]:
        raise ValueError("Size mismatch " + rec["path"])
    digest = hashlib.sha256(data).hexdigest()
    if "lfs" in rec:
        valid = digest == rec["lfs"]["oid"]
    else:
        valid = (
            hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
            == rec["oid"]
        )
    if not valid:
        raise ValueError("Bad provider checksum " + rec["path"])
    return digest


def get(rec):
    name = rec["path"]
    dest = OUT / Path(name).relative_to("datasets")
    if not dest.resolve().is_relative_to(OUT.resolve()):
        raise ValueError("Unexpected path")
    file = (
        dest
        if dest.is_file()
        else fetch(
            f"{BASE}/datasets/{REPO}/resolve/{REV}/{quote(name)}", dest, rec["size"]
        )
    )
    digest = validate(file.read_bytes(), rec)
    if file != dest:
        file.replace(dest)
    return name, digest


def entries(site, photos):
    path = OUT / (site + ".json")
    if not path.is_file():
        tmp = fetch(
            f"{BASE}/api/datasets/{REPO}/tree/{REV}/datasets/{site}?recursive=true",
            path,
            2_000_000,
        )
        tmp.replace(path)
    records = json.loads(path.read_text())
    for r in records:
        if r["type"] != "file":
            continue
        name = Path(r["path"]).relative_to(Path("datasets") / site)
        if name.name == "thumbnail.jpg" or (
            "_ms_p4" in name.parts
            and name.name not in {"chunk.zip", "frame.zip", "project.zip"}
        ):
            continue
        if name.suffix.lower() == ".jpg" and not photos:
            continue
        yield r


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--photos", action="store_true")
    args = parser.parse_args()
    todo = [r for r in entries(SITES[0], args.photos) if "/100_0059/" not in r["path"]]
    if len(todo) != len(set(r["path"] for r in todo)):
        raise ValueError("Duplicate source record")
    todo.sort(key=lambda r: (r["path"].lower().endswith(".jpg"), r["path"]))
    with ThreadPoolExecutor(4) as pool:
        manifest = {}
        for i, (name, sha) in enumerate(pool.map(get, todo), 1):
            manifest[name] = sha
            if i % 10 == 0 or i == len(todo):
                print("verified", i, "of", len(todo), flush=True)
    out = OUT / ("0045.sha256.json" if args.photos else "logs.sha256.json")
    out.write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n")


if __name__ == "__main__":
    main()
