"""Stage raw, outcome-blind UAV-VisLoc v1.1 archives. Never extract to a study tree."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager
import argparse
import hashlib
import json
from itertools import zip_longest
from pathlib import Path
import shutil
import subprocess
import time
from tempfile import TemporaryFile
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "datasets/raw/p0_holdout"
LOCK = json.loads((ROOT / "configs/p0_holdout.json").read_text())
FILES = LOCK["files"]
TAIL = 2 * 1024**2
CHUNK = 24 * 1024**2
# Width, height, square patch step from the publisher's satellite_tile_generation.py.
# The supplied 600/1020 px patches overlap by half their width and height.
GEOMETRY = {"14": (38724, 35045, 300), "21": (35638, 29511, 510)}


def digest(path, algorithm="sha256"):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, algorithm).hexdigest()


def verify_file(key, path):
    row = FILES[key]
    if path.stat().st_size != row["size"] or digest(path, "md5") != row["md5"]:
        raise ValueError(f"{key} fails publisher size or MD5 check")
    if "sha256" in row and digest(path) != row["sha256"]:
        raise ValueError(f"{key} fails pinned SHA-256 check")


def ranges_digest(pieces):
    """Pin boundaries and bytes. Whole-ZIP MD5 cannot validate a partial transfer."""
    result = hashlib.sha256()
    for a, b, path in pieces:
        if path.stat().st_size != b - a:
            raise ValueError("unexpected segment length")
        result.update(f"{a}:{b}:{digest(path)}\n".encode("ascii"))
    return result.hexdigest()


def verify_ranges(flight, pieces):
    if ranges_digest(pieces) != FILES[flight + ".zip"]["ranges_sha256"]:
        raise ValueError("staged bytes fail pinned SHA-256 check")


def fetch(key, start, stop, path):
    """Retry intermittent transfers with bounded backoff and byte-range resume."""
    for delay in (0, 20, 60, 120):
        if delay:
            time.sleep(delay)
        try:
            fetch_range(key, start, stop, path)
            return
        except subprocess.CalledProcessError as exc:
            if delay == 120 or exc.returncode not in {
                6,
                7,
                16,
                18,
                22,
                28,
                35,
                52,
                55,
                56,
                92,
            }:
                raise


def fetch_range(key, start, stop, path):
    """Fetch a half-open byte range, preserving valid partial progress."""
    if path.exists():
        if path.stat().st_size != stop - start:
            raise ValueError(f"wrong range length for {key}")
        return
    temp = path.with_name(path.name + ".part")
    resume = temp.stat().st_size if temp.exists() else 0
    if resume > stop - start:
        raise ValueError(f"oversized partial segment for {key}")
    if start + resume < stop:
        with temp.open("ab") as handle:
            subprocess.run(
                [
                    "curl",
                    "--fail",
                    "-sSL",
                    "--proto",
                    "=https",
                    "--user-agent",
                    "CMBP-UAV-VisLoc-Reservation/1.0",
                    "--connect-timeout",
                    "25",
                    "--max-time",
                    "1200",
                    "--range",
                    f"{start + resume}-{stop - 1}",
                    "--max-filesize",
                    str(stop - start - resume),
                    f"{LOCK['record']}/files/{key}",
                ],
                stdout=handle,
                check=True,
            )
    if temp.stat().st_size != stop - start:
        raise ValueError(f"short transfer for {key}")
    temp.replace(path)


@contextmanager
def staged(flight, segments=()):
    """Temporary sparse file for ZIP parsing. Only requested ranges are readable."""
    key = flight + ".zip"
    size = FILES[key]["size"]
    tail = DATA / (key + ".tail")
    if tail.stat().st_size != TAIL or digest(tail) != FILES[key]["tail_sha256"]:
        raise ValueError("unverified ZIP central directory")
    with TemporaryFile(dir=DATA) as target:
        for start, stop, path in [*segments, (size - TAIL, size, tail)]:
            if path.stat().st_size != stop - start:
                raise ValueError(f"incomplete {key} range")
            with path.open("rb") as source:
                target.seek(start)
                shutil.copyfileobj(source, target)
        with ZipFile(target) as archive:
            yield archive


def selected(flight, info):
    """Stage every query and CSV, plus a contiguous central quarter of each map axis."""
    width, height, step = GEOMETRY[flight]
    if info.is_dir():
        return False
    if "/satellite-tile/" not in info.filename:
        return True
    _, top, left = Path(info.filename).stem.split("_")
    y, x = int(top), int(left)
    return (
        y % (2 * step) == 0
        and abs(y + step - height / 2) < height / 8 + step
        and abs(x + step - width / 2) < width / 8 + step
    )


def ranges(flight, archive):
    """Select compressed bytes by file boundaries. Queries are independent of label values."""
    members = sorted(archive.infolist(), key=lambda x: x.header_offset)
    ends = [x.header_offset for x in members[1:]] + [archive.start_dir]
    spans = []
    for m, end in zip(members, ends):
        if not selected(flight, m):
            continue
        start = m.header_offset
        if spans and spans[-1][1] == start and end - spans[-1][0] <= CHUNK:
            spans[-1][1] = end
        else:
            spans.append([start, end])
    return [(a, b, DATA / f"{flight}.{a}-{b}.bin") for a, b in spans]


def download_staged():
    jobs = {}
    for flight in GEOMETRY:
        key = flight + ".zip"
        size = FILES[key]["size"]
        if (DATA / key).exists():
            verify_file(key, DATA / key)
            continue
        fetch(key, size - TAIL, size, DATA / (key + ".tail"))
        with staged(flight) as archive:
            pieces = ranges(flight, archive)
            jobs[flight] = pieces
            print(
                key,
                len(pieces),
                "segments,",
                sum(b - a for a, b, _ in pieces),
                "bytes",
                flush=True,
            )
    with ThreadPoolExecutor(max_workers=5) as pool:
        futures = [
            pool.submit(fetch, f + ".zip", *job)
            for batch in zip_longest(*jobs.values())
            for f, job in zip(jobs, batch)
            if job is not None
        ]
        for future in futures:
            future.result()
    for flight, pieces in jobs.items():
        verify_ranges(flight, pieces)


def archive_spans(flight):
    """Plan the whole file once from the pinned, previously staged ranges."""
    key = flight + ".zip"
    with staged(flight) as archive:
        pieces = ranges(flight, archive)
    size = FILES[key]["size"]
    cursor = 0
    spans = []
    missing = []
    for a, b, path in [*pieces, (size - TAIL, size, DATA / (key + ".tail"))]:
        for start in range(cursor, a, CHUNK):
            stop = min(start + CHUNK, a)
            gap = start, stop, DATA / f"{flight}.{start}-{stop}.bin"
            missing.append(gap)
            spans.append(gap)
        spans.append((a, b, path))
        cursor = max(cursor, b)
    return spans, missing


def complete(flight):
    """Fill gaps between staged ranges. A completed file must match the publisher."""
    key = flight + ".zip"
    destination = DATA / key
    if destination.exists():
        verify_file(key, destination)
        return
    spans, missing = archive_spans(flight)
    with ThreadPoolExecutor(max_workers=8) as pool:
        tasks = [pool.submit(fetch, key, *gap) for gap in missing]
        for i, task in enumerate(as_completed(tasks), start=1):
            task.result()
            if i % 20 == 0 or i == len(tasks):
                print(f"{key} additional ranges {i}/{len(tasks)}", flush=True)
    temp = destination.with_suffix(".assembling")
    with temp.open("wb") as target:
        for start, stop, path in spans:
            if path.stat().st_size != stop - start:
                raise ValueError("incomplete segment")
            target.seek(start)
            with path.open("rb") as source:
                shutil.copyfileobj(source, target)
    verify_file(key, temp)
    temp.replace(destination)
    print(
        f"{key} publisher checksum verified, SHA-256 {digest(destination)}", flush=True
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--complete",
        action="store_true",
        help="Also fetch the remaining 16.8 GB for 14 and 21",
    )
    args = parser.parse_args()
    DATA.mkdir(exist_ok=True, parents=True)
    for key, record in FILES.items():
        if "tail_sha256" not in record:
            fetch(key, 0, record["size"], DATA / key)
            verify_file(key, DATA / key)
    download_staged()
    if args.complete:
        for flight in GEOMETRY:
            complete(flight)
