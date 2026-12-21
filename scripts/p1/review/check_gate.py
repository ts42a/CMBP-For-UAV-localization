"""Independent custody audit, no imports of study code or loading of query/map imagery."""

import csv
from collections import Counter
import datetime
import hashlib
import io
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
RUN = ROOT / "build/p1/run"
STATIC = ROOT / "build/p1/static"
OLD = ROOT / "build/p0_next"
FROZEN = "1cf658f72d1dc8e5c25e87f68b666c71c2ff116615f74577803282471aa1f4e7"
A = "1b5c96719853666ab7a080a2a3a4c05ac4ed540e468b9d4b849ac0c587b7ec9e"
P = "8515744d12ecca91e11d5fc448d62f43779a5e9e54390c39102cdf9945dd6e08"
SITES = {"yverdon": 25, "vufflens": 110}
N = 1215


def now():
    return datetime.datetime.now(datetime.UTC).isoformat()


def timestamp(value):
    d = datetime.datetime.fromisoformat(value)
    assert d.utcoffset() == datetime.timedelta(0)
    return d


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path, expected=None):
    b = path.read_bytes()
    if expected is not None:
        assert hashlib.sha256(b).hexdigest() == expected
    return b


def unique(pairs):
    d = dict(pairs)
    assert len(pairs) == len(d)
    return d


def strict(raw):
    return json.loads(raw, object_pairs_hook=unique, parse_constant=lambda _: 1 / 0)


def load(path, expected=None):
    return strict(read(path, expected))


def rows(path, expected):
    return list(
        csv.DictReader(
            io.StringIO(read(path, expected).decode(), newline=""), strict=True
        )
    )


def keyed(items, key, count):
    by_id = {r[key]: r for r in items}
    assert len(items) == len(by_id) == count
    assert all(re.fullmatch("[0-9a-f]{64}", s) for s in by_id)
    return by_id


def phase(name, digest, pin, predictions, keys):
    start = load(RUN / (name + ".start.json"))
    receipt = load(RUN / (name + ".json"))
    assert start["input_sha256"] == receipt["input_sha256"] == pin
    assert start["forecasts_sha256"] == receipt.get("forecasts_sha256") == predictions
    assert receipt["p0_lock_sha256"] == FROZEN
    assert receipt["count"] == N and receipt["sha256"] == digest
    assert timestamp(start["started_utc"]) < timestamp(receipt["completed_utc"])
    raw = read(RUN / (name + ".jsonl"), digest)
    tab = keyed([strict(line) for line in raw.splitlines()], "attempt", N)
    assert set(tab) == set(keys)
    return start, receipt, tab


def inputs(pin):
    p0 = load(ROOT / "configs/p0_next_lock.json", FROZEN)
    assert (
        p0["photos"] == SITES
        and p0["attempts"] == N
        and p0["forecast_support_labels"] == 0
    )
    assert p0["outcome_access"] is False
    plan = load(ROOT / "configs/p1_execution.json", pin)
    assert plan["p0_lock_sha256"] == FROZEN
    assert (
        plan["label_budget"] == 0
        and plan["attempts"] == N
        and plan["sites"] == list(SITES)
    )
    assert plan["endpoint_m"] == 100 and plan["accept_rule"] == "patch_20"
    assert plan["attempts_sha256"] == A and plan["photos_sha256"] == P
    assert sha(ROOT / "reports/p1/procedure.md") == plan["procedure_sha256"]
    assert set(plan["code_sha256"]) == {
        "scripts/p1/" + m + ".py"
        for m in ("broker", "isolate", "worker", "inference", "prepare", "score")
    }
    assert all(sha(ROOT / k) == value for k, value in plan["code_sha256"].items())
    static = load(STATIC / "receipt.json", plan["map_receipt_sha256"])
    assert static["p0_lock_sha256"] == FROZEN
    assert all(sha(ROOT / k) == value for k, value in static["inputs"].items())
    assert (
        timestamp(static["started_utc"])
        < timestamp(static["completed_utc"])
        < timestamp(plan["pinned_utc"])
    )
    assert set(static["sites"]) == set(SITES)
    grids = {}
    for site, meta in static["sites"].items():
        g = grids[site] = load(OLD / f"maps/{site}.json")["grid"]
        assert (g["height"] // 512 - 1) * (g["width"] // 512 - 1) == meta["tiles"]
        assert meta["map_sha256"] == load(OLD / f"maps/{site}.check.json")["map_sha256"]
        for k in ("texture", "embedding"):
            assert sha(STATIC / f"{site}.{k}.npy") == meta[k + "_sha256"]
    photos = keyed(rows(OLD / "custody/photos.csv", P), "photo", 135)
    assert Counter(r["site"] for r in photos.values()) == SITES
    for col in ["source_sha256", "pixels_sha256"]:
        assert len({r[col] for r in photos.values()}) == 135
    draws = keyed(rows(OLD / "custody/attempts.csv", A), "attempt", N)
    assert {(r["photo"], int(r["radius"]), int(r["draw"])) for r in draws.values()} == {
        (p, r, j) for p in photos for r in (100, 300, 1000) for j in range(3)
    }
    return plan, grids, photos, draws


def engine(mode="--sealed"):
    # Child sees the interpreter, two locked JSON files and 12-field single requests.
    rules = [
        "(version 1)",
        "(allow default)",
        "(deny network*)",
        "(deny file-write*)",
        '(deny file-read* (subpath "/Volumes") (subpath "/Users") (subpath "/private"))',
        '(allow file-read* (subpath "/private/etc"))',
        "(allow file-read* (literal " + json.dumps(str(ROOT)) + "))",
    ]
    for path in [
        "build/python",
        ".venv",
        "build/p0/transfer/frozen_model.json",
        "build/p0/transfer/selection.json",
    ]:
        target = ROOT / path
        rules.append("(allow file-read* (subpath " + json.dumps(str(target)) + "))")
        for p in target.parents:
            if p != Path("/"):
                rules.append(
                    "(allow file-read-metadata (literal " + json.dumps(str(p)) + "))"
                )
    return subprocess.Popen(
        [
            "/usr/bin/sandbox-exec",
            "-p",
            "\n".join(dict.fromkeys(rules)),
            sys.executable,
            "-I",
            "-B",
            "-S",
            "-c",
            (HERE / "scalar.py").read_text(),
            mode,
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        close_fds=True,
        env={"PATH": "/usr/bin:/bin", "LANG": "en_US.UTF-8"},
        cwd=ROOT,
    )


def dispatch(child, fields):
    child.stdin.write(json.dumps(fields, allow_nan=False) + "\n")
    child.stdin.flush()
    val = float(child.stdout.readline())
    assert 0 <= val <= 1
    return val


class Grid:
    def __init__(self, grid, table):
        self.y = grid["north"] - grid["sy"] * np.arange(512, grid["height"], 512)
        self.x = grid["west"] + grid["sx"] * np.arange(512, grid["width"], 512)
        assert (
            table.shape == (self.x.size * self.y.size, 5) and table.dtype == np.float64
        )
        assert np.isfinite(table).all()
        self.data = table

    def features(self, lat, lon, radius):
        # Factor the Cartesian search lattice into two independent axis distances.
        dy = 110574.0 * (self.y - lat)
        dx = 111320.0 * (self.x - lon) * math.cos(math.radians(lat))
        nearest = int(np.abs(dy).argmin() * len(dx) + np.abs(dx).argmin())
        window = np.nonzero(
            (np.square(dy[:, None]) + np.square(dx)).ravel() <= radius**2
        )[0]
        near = self.data[nearest].tolist()
        mean = (
            [math.fsum(col) / len(window) for col in self.data[window].T]
            if len(window)
            else near
        )
        return [*near, *mean, math.log(radius), len(window)]


def closed():
    assert {x.name for x in RUN.iterdir()} == {
        "forecasts.start.json",
        "forecasts.jsonl",
        "forecasts.json",
    }
    assert (
        not (ROOT / "build/p1/evaluation").exists()
        and not (ROOT / "reports/p1/evaluation.json").exists()
    )


def gate(pin, digest, prior=None):
    dest = ROOT / "build/p1/qa/forecast-verified.json"
    if prior is None:
        closed()
        assert not dest.exists()
    else:
        old = load(dest, prior)
        assert (
            old["forecasts"]["sha256"] == digest
            and old["forecasts"]["input_sha256"] == pin
        )
    plan, grids, photos, draws = inputs(pin)
    started, sealed, tab = phase("forecasts", digest, pin, None, draws)
    assert timestamp(plan["pinned_utc"]) < timestamp(started["started_utc"])
    assert timestamp(sealed["completed_utc"]) < timestamp(now())
    counts = Counter()
    largest = 0.0
    with engine() as child:
        assert child.stdout.readline().strip() == "ready"
        for site, grid in grids.items():
            obj = Grid(
                grid,
                np.load(
                    STATIC / f"{site}.texture.npy", allow_pickle=False, mmap_mode="r"
                ),
            )
            for key, row in draws.items():
                if photos[row["photo"]]["site"] != site:
                    continue
                fields = obj.features(
                    float(row["latitude"]), float(row["longitude"]), int(row["radius"])
                )
                val = dispatch(child, fields)
                got = tab[key]
                assert set(got) == {"attempt", "texture", "baseline", "n_window_tiles"}
                assert (
                    got["baseline"] == 0.5
                    and type(got["texture"]) is float
                    and 0 <= got["texture"] <= 1
                )
                assert (
                    type(got["n_window_tiles"]) is int
                    and got["n_window_tiles"] == fields[-1]
                )
                error = abs(got["texture"] - val)
                assert error < 1e-11
                largest = max(largest, error)
                counts[site] += 1
        child.stdin.close()
        assert not child.stdout.read() and child.wait() == 0
    assert counts == {k: 9 * v for k, v in SITES.items()}
    if prior is None:
        closed()
    assert (
        sha(RUN / "forecasts.jsonl") == digest
        and sha(ROOT / "configs/p1_execution.json") == pin
    )
    receipt = dict(
        verified_utc=now(),
        forecasts=sealed,
        forecasts_start=started,
        counts=counts,
        maximum_absolute_probability_difference=largest,
        scripts={p.name: sha(p) for p in (Path(__file__), HERE / "scalar.py")},
    )
    if prior is None:
        dest.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with dest.open("x") as f:
            json.dump(receipt, f, indent=2, sort_keys=True, allow_nan=False)
    else:
        assert timestamp(sealed["completed_utc"]) < timestamp(old["verified_utc"])
        assert old == dict(receipt, verified_utc=old["verified_utc"])
    print("PASS", counts, "maximum difference", largest, "receipt SHA256", sha(dest))


def dry():
    g = Grid(
        dict(north=1.0, west=0.0, height=2048, width=1536, sx=0.00001, sy=0.00001),
        np.tile(np.array([6.0, 0.1, 100.0, 500.0, 1.0]), (6, 1)),
    )
    assert g.features(1.0, 0.0, 100)[-1] == 0
    assert g.features(float(g.y[0]), float(g.x[0]), 100)[-1] == 1
    with engine("--mock") as child:
        assert child.stdout.readline().strip() == "ready"
        a = dispatch(child, g.features(1.0, 0.0, 100))
        b = dispatch(child, g.features(float(g.y[0]), float(g.x[0]), 300))
        c = dispatch(child, g.features(1.0, 0.0, 100))
        assert a == c and b != c
        child.stdin.close()
        assert not child.stdout.read() and child.wait() == 0
    print("PASS synthetic only")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions disabled")
    assert Path.cwd().resolve() == ROOT
    if sys.argv[1:] == ["--mock"]:
        dry()
    else:
        assert len(sys.argv) in (3, 4) and all(
            re.fullmatch("[0-9a-f]{64}", s) for s in sys.argv[1:]
        )
        gate(*sys.argv[1:])
