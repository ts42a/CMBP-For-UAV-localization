"""Fetch just the 20 cm overview of each surrounding COG, pinned by object and range."""

from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import re
import subprocess

import tifffile

from .elevation_fetch import BOUNDS as CENTRAL
from .ortho_fetch import OUT, BASE, PIN, BOUNDS, name, cells, check

PREFIXES = OUT / "prefixes"
LOCK = PIN.with_name("p0_next_overviews.json")
HEADER = 65536


def core(site):
    a, b, c, d = CENTRAL[site]
    return {name(x, y) for x in range(a, c) for y in range(b, d)}


def end_offset(file):
    with tifffile.TiffFile(file) as tif:
        a, b = tif.pages[:2]
        end = min(a.dataoffsets)
        if (a.shape, b.shape) != (
            (10000, 10000, 3),
            (5000, 5000, 3),
        ) or not HEADER < end < 30000000:
            raise ValueError("Unexpected overview or extent")
        if (
            min(b.dataoffsets) < HEADER
            or max(i + j for i, j in zip(b.dataoffsets, b.databytecounts, strict=True))
            > end
        ):
            raise ValueError("Unexpected tile order")
        return end


def portion(key, digest, start, stop):
    dest = PREFIXES / (key + f".{start}.range")
    meta = dest.with_suffix(".headers")
    url = f"{BASE}/{key.split('_0.1_')[0]}/{key}"
    subprocess.run(
        [
            "curl",
            "--proto",
            "=https",
            "-fsS",
            "--retry",
            "4",
            "--retry-all-errors",
            "--connect-timeout",
            "20",
            "--max-time",
            "600",
            "--max-filesize",
            str(stop - start),
            "-r",
            f"{start}-{stop - 1}",
            "-D",
            str(meta),
            "-o",
            str(dest),
            url,
        ],
        check=True,
    )
    headers = meta.read_text().strip().lower().split("\n\n")[-1].splitlines()
    if not (
        " 206" in headers[0]
        and f"x-amz-meta-sha256: {digest}" in headers
        and any(
            re.fullmatch(rf"content-range: bytes {start}-{stop - 1}/[0-9]+", line)
            for line in headers
        )
        and dest.stat().st_size == stop - start
    ):
        raise ValueError("Invalid object or range " + key)
    return dest


def acquire(key, digest, expected):
    dest = PREFIXES / (key + ".prefix")
    if not dest.exists():
        full = OUT / key
        if full.exists():
            check(full, digest)
            with full.open("rb") as f:
                data = f.read(end_offset(full))
        else:
            hdr = portion(key, digest, 0, HEADER)
            tail = portion(key, digest, HEADER, end_offset(hdr))
            data = hdr.read_bytes() + tail.read_bytes()
        temp = dest.with_suffix(".tmp")
        temp.write_bytes(data)
        if end_offset(temp) != len(data):
            raise ValueError("Truncated overview")
        temp.replace(dest)
    if end_offset(dest) != dest.stat().st_size:
        raise ValueError("Unexpected range extent")
    actual = hashlib.sha256(dest.read_bytes()).hexdigest()
    if expected is not None and expected[key] != actual:
        raise ValueError("Overview changed " + key)
    return key, actual


def main():
    PREFIXES.mkdir(parents=True, exist_ok=True)
    pinned = json.loads(PIN.read_text())
    expected = json.loads(LOCK.read_text()) if LOCK.exists() else None
    keys = [
        name(x, y)
        for site in BOUNDS
        for x, y in cells(site)
        if name(x, y) not in core(site)
    ]
    if expected is not None and set(expected) != set(keys):
        raise ValueError("Incomplete overview manifest")
    manifest = {}
    with ThreadPoolExecutor(5) as pool:
        for i, work in enumerate(
            as_completed([pool.submit(acquire, k, pinned[k], expected) for k in keys]),
            1,
        ):
            key, sha = work.result()
            manifest[key] = sha
            print(i, len(keys), key, flush=True)
    if expected is None:
        with LOCK.open("x") as f:
            f.write(json.dumps(manifest, sort_keys=True, indent=2) + "\n")


if __name__ == "__main__":
    main()
