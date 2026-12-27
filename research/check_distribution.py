"""Check staged files for the forms of location and literature exposure found here."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
COORD = re.compile(
    r"(?:^|_)(?:lat|lon|lng|latitude|longitude|easting|northing|gps|wgs84|utm|"
    r"coordinates?|filename|frame_id|photo_id|image_id|tile_id|tile_index|raster_id|tile_(?:row|col)[01]|offset_(?:east|north)_m)(?:_|$)",
    re.I,
)
ARTICLES = {"jiang2024_msas", "li2023_rspnet", "luo2026_semgeoframe"}
REMOVALS = "14f7b1dfdf435789eda579bbe8336985082bf9c5044f1de771df7de8dd7f0975"


def load_withheld(data):
    if hashlib.sha256(data).hexdigest() != REMOVALS:
        raise ValueError("Missing or changed exclusion list")
    return set(data.decode("ascii").splitlines())


def fields(value):
    if isinstance(value, dict):
        for key, nested in value.items():
            if key == "includes_predicted_raster_id" and isinstance(nested, bool):
                continue
            if key == "scripts/localization/tile_index.py" and re.fullmatch("[0-9a-f]{64}", str(nested)):
                continue
            if key != "coordinate_serialization":
                yield key
            yield from fields(nested)
    elif isinstance(value, list):
        for nested in value:
            yield from fields(nested)


def withheld(name):
    """Only text code, reports and two non-positional producer receipts belong here."""
    original = name.as_posix()
    name = Path(original.casefold())
    if name.parts[0] == "results":
        return original not in {
            "results/stage5/pilot/run_manifest.json",
            "results/stage8/pilot_v3/run_manifest.json",
        }
    if name.parts[0] in {"tmp", "output", "paper_revision_v1", "datasets", "build",
                         "figures", "literature"}:
        return True
    if name.parts[0] == "paper":
        return original not in {
            "paper/analyze.py", "paper/frozen_inputs.py", "paper/p3/requirements.txt",
        }
    if name.parts[:2] == ("reports", "research_review_2026-11-18"):
        return True
    if "private" in name.parts or name.stem in ARTICLES:
        return True
    if name.suffix in {".py", ".cpp", ".sh"}:
        return False
    if name.stem in {
        "article", "declarations", "manuscript_text", "estimates", "predictions", "outcomes",
        "sample_frame_issues", "manuscript_tables", "fig2_groups_tracks",
    }:
        return True
    return (name.name not in {"license", "sha256sums", ".gitignore", ".gitattributes"}
            and name.suffix not in {
                ".yaml", ".toml", ".csv", ".md", ".json", ".sha256", ".txt",
            })


def unique_object(pairs):
    # Default JSON decoding can hide restricted fields behind a second copy of a key.
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return obj


def check_content(name, data):
    if name.suffix.lower() == ".csv":
        reader = csv.reader(io.StringIO(data.decode("utf-8-sig")), strict=True)
        keys = next(reader, [])
        if not keys or any(not k.strip() for k in keys):
            raise ValueError(f"Missing CSV header in {name}")
        if any(len(row) != len(keys) for row in reader if row):
            raise ValueError(f"Uneven CSV columns in {name}")
    else:
        record = json.loads(data, object_pairs_hook=unique_object)
        lower = Path(name.as_posix().casefold())
        if "crop_policy_v1" in lower.parts and lower.name == "run_manifest.json":
            if "frames" in record["experiment"] or "public_projection" not in record:
                raise ValueError(f"Unredacted frame manifest in {name}")
        keys = fields(record)
    blocked = sorted({k for k in keys if COORD.search(re.sub(r"[^A-Za-z0-9]+|(?<=[a-z0-9])(?=[A-Z])", "_", k))})
    if blocked:
        raise ValueError(f"Restricted fields in {name}: {blocked}")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def blobs(oids):
    """Read local Git objects without extracting historical files."""
    raw = subprocess.check_output(
        ["git", "cat-file", "--batch"], cwd=ROOT,
        input="".join(oid + "\n" for oid in oids).encode("ascii"),
    )
    stream = io.BytesIO(raw)
    for expected in oids:
        oid, kind, size = stream.readline().decode().split()
        data = stream.read(int(size))
        if oid != expected or stream.read(1) != b"\n":
            raise ValueError("Malformed Git object stream")
        if kind == "blob":
            yield oid, data


def check_blob(name, data, excluded):
    if hashlib.sha256(data).hexdigest() in excluded:
        raise ValueError(f"Withheld content in {name}")
    if name is not None:
        if b"\x00" in data:
            raise ValueError(f"Binary data in {name}")
        data.decode("utf-8")
        if name.suffix.lower() in (".csv", ".json"):
            check_content(name, data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--history", action="store_true", help="Also check reachable file digests")
    args = parser.parse_args()
    if Path(git("rev-parse", "--show-toplevel").decode().strip()).resolve() != ROOT:
        raise ValueError("Run in a checkout of this release")
    # Check staged bytes even if the working files have since changed.
    index = git("ls-files", "-s", "-z")
    entries = []
    for line in index.rstrip(b"\0").split(b"\0"):
        meta, filename = line.split(b"\t", 1)
        mode, oid, stage = meta.decode().split()
        name = Path(filename.decode())
        if stage != "0" or mode not in ("100644", "100755"):
            raise ValueError(f"Unmerged file or unsupported type in {name}")
        if withheld(name):
            raise ValueError(f"Restricted release path {name}")
        entries.append((name, oid))
    excluded = load_withheld(git("show", ":research/withheld.sha256"))
    count = 0
    for (_, data), (name, _) in zip(blobs([oid for _, oid in entries]), entries, strict=True):
        check_blob(name, data, excluded)
        count += name.suffix.lower() in (".csv", ".json")
    if not count:
        raise ValueError("No research files inspected")
    print(f"Verified {len(entries)} staged files including {count} CSV and JSON records.")
    if args.history:
        if git("rev-parse", "--is-shallow-repository").strip() != b"false":
            raise ValueError("Use a full clone for the historical scan")
        ids = git("rev-list", "--objects", "--no-object-names", "--all").decode().splitlines()
        checked = 0
        for start in range(0, len(ids), 100):
            for _, data in blobs(ids[start:start + 100]):
                check_blob(None, data, excluded)
                checked += 1
        if not checked:
            raise ValueError("No history to check")
        print(f"Checked {checked} reachable blobs against {len(excluded)} withheld file digests.")


if __name__ == "__main__":
    main()
