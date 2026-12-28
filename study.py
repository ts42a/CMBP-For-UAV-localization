"""Verify the public study or compare it with a separate, local source archive."""

import argparse
import csv
from hashlib import sha256
import io
from itertools import chain
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile

from research import robustness, utility
from scripts.localization.integrity import sha256 as digest
from scripts.p3.tables import build

ROOT = Path(__file__).resolve().parent
FULL = "e4b34f5eab4acdcfe543a0f562c120b8a93f3a0e"
INPUTS = "92dcce85f9d91fc287d1a26f21c304cd5afd8ae7d5fb5f0580dd0532407a8063"
SUPPLEMENTS = {
    "feedback": "bf1a065e09ce12ff2781ccf03a2f600a4f6d022d2d8fab015e18768017d7e342",
    "unseen": "097251948f0995aa31b14ad5b75ae2197b393d680ce79a0be56c53a72aede2c5",
}
CODE = (".py", ".cpp", ".sh")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def verify(root, name, expected):
    check(not Path(name).is_absolute(), f"Unsafe absolute path {name}")
    path = root / name
    check(path.is_relative_to(root) and path.resolve() == path, f"Unsafe path {name}")
    check(
        path.is_file() and digest(path) == expected, f"Missing or changed file {name}"
    )


def manifest(name):
    rows = (ROOT / name).read_text(encoding="utf-8").splitlines()
    pairs = dict(line.split("  ", 1)[::-1] for line in rows)
    check(pairs and len(pairs) == len(rows), f"Empty or duplicate entries in {name}")
    return pairs


def checked_public_files():
    # P2's original checksum list includes software retired to the full edition.
    # Verify that software against the snapshot only in history mode.
    verify(ROOT, "research/inputs.sha256", INPUTS)
    for folder, pin in SUPPLEMENTS.items():
        base = ROOT / "research" / folder
        listing = f"research/{folder}/SHA256SUMS"
        verify(ROOT, listing, pin)
        for name, expected in manifest(listing).items():
            verify(base, name, expected)
    historical = {}
    for entry in ("research/inputs.sha256", "reports/p1/SHA256SUMS", "reports/p2/SHA256SUMS"):
        for name, expected in manifest(entry).items():
            if entry == "reports/p2/SHA256SUMS" and name.endswith(CODE):
                historical[name] = expected
            else:
                verify(ROOT, name, expected)
    print(
        f"Verified public evidence and active inputs. {len(historical)} P2 source pins require the separate archive."
    )
    return historical


def article_tables():
    """Rebuild the eight manuscript tables from public aggregates."""
    from research.extension500.table import table as extension
    from research.second_matcher.table import table as initial
    from research.regional.audit import render

    data = json.loads(render(ROOT))
    rows = [["Comparison", "Units", "Mean gain", "Extra gain", "Total Δ"]]
    for key, name, unit in [
        ("swiss", "Swiss surveys · DINOv2", "sites"),
        ("development", "Chinese development · DINOv2", "groups"),
        ("dino", "500 photographs · DINOv2", "regions"),
        ("rootsift", "500 photographs · RootSIFT", "regions"),
    ]:
        group = data[key]
        gains = [f"{v:+.5f}".replace("-", "−") for v in group["equal_weights"]]
        rows.append([name, f"{len(group['units'])} {unit}", *gains])
    return [*build(), initial(), extension(), rows]


def publication():
    tables = json.loads((ROOT / "reports/p3/tables.json").read_bytes())
    check(tables == build(), "Regenerated tables differ from P3")
    check(
        robustness.study() == json.loads((ROOT / "research/results.json").read_bytes()),
        "Swiss bounds changed",
    )
    stream = io.StringIO()
    csv.writer(stream, lineterminator="\n").writerows(utility.table())
    check(
        stream.getvalue().encode() == (ROOT / "research/utility.csv").read_bytes(),
        "Development decision intervals changed",
    )
    print(
        f"Reproduced {len(tables)} tables, the Swiss sensitivity bounds and development utility intervals."
    )


def private_root(path):
    root = path.resolve(strict=True)
    check(root.is_dir() and root != ROOT, "Provide a separate private archive directory")
    return root


def source_snapshot(repository, revision=FULL):
    # Do not fall back to an ancestor repository or fetch historical objects.
    root = repository.resolve(strict=True)
    env = {**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": ""}
    top = subprocess.check_output(
        ["git", "rev-parse", "--show-toplevel"], cwd=root, env=env, text=True
    ).strip()
    check(Path(top).resolve() == root, "Use the local repository root")
    # Read only tracked source blobs, without executing or extracting them.
    tree = subprocess.run(
        ["git", "ls-tree", "-r", "--name-only", "-z", revision],
        cwd=root, env=env,
        capture_output=True,
    )
    check(
        tree.returncode == 0,
        "The requested revision is unavailable in the specified local archive.",
    )
    # Git rejects a pathspec that matches nothing in that revision.
    names = tree.stdout.decode().split("\0")
    patterns = ["*" + ext for ext in CODE if any(n.endswith(ext) for n in names)]
    check(patterns, f"No study sources at {revision}")
    data = subprocess.check_output(
        ["git", "archive", "--format=tar", revision, "--", *patterns], cwd=root, env=env
    )
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        return {m.name: archive.extractfile(m).read() for m in archive if m.isfile()}


def size(files, include_tests=True):
    sources = [
        data for name, data in files.items()
        if include_tests or not (name.startswith("tests/") or Path(name).name.startswith("test_"))
    ]
    return {
        "files": len(sources),
        "lines": sum(len(data.splitlines()) for data in sources),
        "bytes": sum(map(len, sources)),
    }


def compare_size(repository):
    """Measure committed files, excluding data, generated artifacts and local tools."""
    full, current = source_snapshot(private_root(repository)), source_snapshot(ROOT, "HEAD")
    for include_tests in (True, False):
        before, after = size(full, include_tests), size(current, include_tests)
        print("All sources and tests" if include_tests else "Excluding tests")
        for key, count in before.items():
            print(
                f"  {key} {count:,} -> {after[key]:,} ({1 - after[key] / count:.2%} smaller)"
            )


def history(p2, repository):
    files = source_snapshot(private_root(repository))
    fingerprints = {name: sha256(data).hexdigest() for name, data in files.items()}
    catalog = json.dumps(fingerprints, sort_keys=True).encode()
    check(
        sha256(catalog).hexdigest()
        == "bfe3b697d3959d40fef9cb8017dd4d7c3902a15152bb61f2e4d1236157fecef3",
        "Incomplete frozen source snapshot",
    )
    inputs = json.loads((ROOT / "reports/p3/reproduction.source.json").read_bytes())
    for name, expected in chain(inputs.items(), p2.items()):
        if name.endswith(CODE):
            check(fingerprints.get(name) == expected, f"Frozen source changed at {name}")
        else:
            verify(ROOT, name, expected)
            files[name] = (ROOT / name).read_bytes()
    print(
        f"Verified all {len(fingerprints)} historical source files, {len(inputs)} original inputs and {len(p2)} P2 source pins."
    )
    return files


def restore(dest, repository):
    """Materialize verified source and supporting inputs, without Git history or outputs."""
    check(not dest.exists() and not dest.is_symlink(), "Choose a new, unused directory")
    target = dest.resolve()
    check(not target.is_relative_to(ROOT), "Restore outside the public release")
    files = history(checked_public_files(), repository)
    target.mkdir(mode=0o700, parents=True)
    for name, data in files.items():
        path = target / name
        check(path.resolve() == path and target in path.parents, "Unsafe source path")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            f.write(data)
        verify(target, name, sha256(data).hexdigest())
    print(f"Verified {len(files)} files in {target}. Keep the restored source private.")


def local_replay(directory):
    """Verify the existing controlled 180-file comparison without a new evaluation."""
    private = private_root(directory)
    replay = private / "build/p3/clean/src"
    with (ROOT / "reports/p3/reproduction.csv").open(encoding="utf-8", newline="") as f:
        pairs = list(csv.DictReader(f))
    check(
        len({r["project_file"] for r in pairs}) == len(pairs) == 180,
        "Incomplete or duplicate comparison",
    )
    for row in pairs:
        rel = Path(row["project_file"])
        where = replay
        if rel.parent == Path("paper/results") and not rel.name.startswith(
            ("outcomes_", "paper_v5_label_")
        ):
            where = replay / "legacy"
        verify(private, rel, row["archived_sha256"])
        verify(where, rel, row["fresh_sha256"])
    print(
        f"Rechecked both recorded digests of {len(pairs)} original and replayed files."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="command", required=True)
    actions.add_parser("tables", help="Print all eight article tables as JSON")
    size_parser = actions.add_parser("size", help="Compare public and archived source sizes")
    audit = actions.add_parser("check", help="Verify public evidence using Python alone")
    recover = actions.add_parser("restore", help="Restore verified private source and inputs")
    recover.add_argument("directory", type=Path)
    for action in (size_parser, audit, recover):
        action.add_argument(
            "--history", type=Path, metavar="LOCAL_ARCHIVE", required=action is not audit,
            help="Check the original source in a separate private Git checkout",
        )
    audit.add_argument(
        "--ssd", type=Path, metavar="PRIVATE_STUDY", help="Check 180 private file pairs"
    )
    args = parser.parse_args()
    if args.command == "tables":
        print(json.dumps(article_tables(), ensure_ascii=False, indent=2))
        return
    if args.command == "size":
        compare_size(args.history)
        return
    if args.command == "restore":
        restore(args.directory, args.history)
        return
    p2 = checked_public_files()
    publication()
    if args.history:
        history(p2, args.history)
    if args.ssd:
        local_replay(args.ssd)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Study check failed. {exc}")
