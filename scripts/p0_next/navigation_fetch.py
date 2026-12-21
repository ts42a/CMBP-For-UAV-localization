"""Fetch the primary EPFL/UNIGE archive and the IGN8 survey metadata. No extraction."""

import argparse
from contextlib import contextmanager
import hashlib
from tempfile import TemporaryFile
from zipfile import ZipFile
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "datasets/raw/p0_navigation"
# Versioned Zenodo file, bytes, checksum from each record's files[].checksum.
FILES = {
    "ign6XL.zip": (4705381, 4085920667, "415b93d587cad450b8178e5b124ef77e"),
    "IGN_8.zip": (4476489, 5850180044, "9a104192e23e764a0761974d9e51b123"),
}


def verify(path, name):
    _, size, md5 = FILES[name]
    if path.stat().st_size != size:
        raise ValueError(f"wrong length: {name}")
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "md5").hexdigest() != md5:
            raise ValueError(f"publisher hash mismatch: {name}")


BLOCK = 48 * 1024**2


def get_range(span):
    name, start, end = span
    record, size, _ = FILES[name]
    entry = DATA / f"{name}.{start}.part"
    url = f"https://zenodo.org/api/records/{record}/files/{name}/content"
    pause = 0
    for _ in range(12):
        time.sleep(pause)
        offset = start + (entry.stat().st_size if entry.exists() else 0)
        if offset == end:
            return entry
        if not start <= offset < end <= size:
            raise ValueError(f"invalid partial range: {span}")
        stop = min(end, offset + 16 * 1024**2)
        with entry.open("ab") as stream:
            result = subprocess.run(
                [
                    "curl",
                    "-fsSL",
                    "--proto",
                    "=https",
                    "--connect-timeout",
                    "25",
                    "--speed-limit",
                    "5000",
                    "--speed-time",
                    "45",
                    "--max-time",
                    "210",
                    "--range",
                    f"{offset}-{stop - 1}",
                    "--max-filesize",
                    str(stop - offset),
                    url,
                ],
                stdout=stream,
            )
        received = start + entry.stat().st_size
        if result.returncode == 0 and received == stop:
            if stop == end:
                return entry
            pause = 0
            continue
        pause = min(120, max(8, pause * 2))
        print(f"{name} curl exit {result.returncode}, retrying {start}", flush=True)
    raise IOError(f"failed after retries: {span}")


def blocks(name):
    size = FILES[name][1]
    first = DATA / (name + ".part")
    offset = first.stat().st_size if first.exists() else 0
    for start in range(offset, size, BLOCK):
        yield name, start, min(start + BLOCK, size)


def complete(name):
    from shutil import copyfileobj

    target = DATA / name
    entry = target.with_suffix(".zip.assembled")
    first = DATA / (name + ".part")
    files = ([first] if first.exists() else []) + [
        DATA / f"{name}.{start}.part" for _, start, end in blocks(name)
    ]
    with entry.open("wb") as stream:
        for path in files:
            with path.open("rb") as source:
                copyfileobj(source, stream, 1024**2)
    verify(entry, name)
    entry.replace(target)
    print(f"verified {name}", flush=True)


# Half-open ranges of the IGN8 archive: base observation and navigation, rover pulses,
# surveyed points, and final event, PPK, EO, documentation and ZIP directory.
METADATA = {
    "ign8.master": (
        453,
        23520097,
        "28f27e37ef429135df6f71bcb484b6c9e1b098fd2cfd8265caef353387b9fcd2",
    ),
    "ign8.nav": (
        23521879,
        23525830,
        "8dd65b2b0edff3633e21fdefb03b38cd0547557d5b72f8c8eb373570aad99881",
    ),
    "ign8.rover": (
        23530484,
        34426762,
        "8c60bfdab35838150f51841e6bf2cd314a7e173f9162393499454c6061da9861",
    ),
    "ign8.gcp": (
        168657756,
        168663854,
        "e503173ad9276745cac9fd8ad761d143db6d7664ee5445a873043a2bcc45333b",
    ),
    "ign8.eo": (
        5849685575,
        5850180044,
        "493ba2262c02bd8dac8d12871da04de7a42d6fa34581293dbdb21b4c74ba4881",
    ),
}


def metadata(name):
    start, end, sha = METADATA[name]
    data = (DATA / name).read_bytes()
    if len(data) != end - start or hashlib.sha256(data).hexdigest() != sha:
        raise ValueError(f"unverified metadata: {name}")
    return data


@contextmanager
def open_calibration():
    with TemporaryFile(dir=DATA) as sparse:
        for name, (start, end, _) in METADATA.items():
            sparse.seek(start)
            sparse.write(metadata(name))
        with ZipFile(sparse) as z:
            yield z


def fetch_metadata():
    for name, (start, end, _) in METADATA.items():
        dest = DATA / name
        if not dest.exists():
            get_range(("IGN_8.zip", start, end)).replace(dest)
        metadata(name)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--full-calibration",
        action="store_true",
        help="also download the full calibration ZIP",
    )
    args = cli.parse_args()
    DATA.mkdir(parents=True, exist_ok=True)
    fetch_metadata()
    with ThreadPoolExecutor(max_workers=10) as pool:
        pending = {}
        counts = {}
        for name in FILES:
            if name == "IGN_8.zip" and not args.full_calibration:
                continue
            if (DATA / name).exists():
                verify(DATA / name, name)
            else:
                spans = list(blocks(name))
                counts[name] = len(spans)
                for span in spans:
                    pending[pool.submit(get_range, span)] = name
                if not spans:
                    complete(name)
        for future in as_completed(pending):
            name = pending[future]
            future.result()
            counts[name] -= 1
            if counts[name] % 10 == 0:
                print(name, counts[name], "ranges remaining", flush=True)
            if counts[name] == 0:
                complete(name)
