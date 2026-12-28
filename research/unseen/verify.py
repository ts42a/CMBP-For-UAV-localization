"""Verify the public aggregate comparison, optionally against an original sealed run."""

import argparse
import csv
from datetime import datetime
from hashlib import sha256
from io import StringIO
import json
import math
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SITES = ("bellus", "caliterra", "waterbury")
SCOPES = (*SITES, "equal_region", *("without_" + s for s in SITES))
MODES = ("last20", "all_history", "lag0", "lag5")
PRIMARY = ("all", "first5", "later")
WINDOWS = [("last20", w) for w in (*PRIMARY, "cold")] + [
    (mode, "all") for mode in MODES[1:]
]
METRICS = (
    "n_mean",
    *("loss_" + j for j in "uhvgp"),
    *("gain_" + j for j in "hvg"),
)
COUNTS = ("count", "accepted", "correct", "ambiguous", "n_min", "n_max")
RESULTS = "77c3fc64d9d79e528b9f6225e78b4ddb90aa9e531cc0e577b8946ac4a520c1b8"
LOCK = "4fe849ff08da16bb4df815f8df20df89ef71789306ea5046389af28025a36f20"


def check(ok, why):
    if not ok:
        raise ValueError(why)


def near(a, b):
    check(math.isclose(a, b, abs_tol=5e-14, rel_tol=0), "aggregate mismatch")


def sha(f):
    return sha256(f.read_bytes()).hexdigest()


def read(f):
    return json.loads(f.read_bytes())


def files_from_run(run):
    """Strict projection. Expose only fixed numeric metrics from the sealed report."""
    check(sha(run / "results.json") == RESULTS, "unexpected run")
    data = read(run / "results.json")
    table = StringIO()
    writer = csv.writer(table, lineterminator="\n")
    writer.writerow(["regime", "window", "scope", *COUNTS, *METRICS])
    for m, w in WINDOWS:
        g = data[m][w]
        for s in SCOPES:
            r = (
                g["sites"][s]
                if s in SITES
                else (
                    g[s]
                    if s == "equal_region"
                    else g["omit"][s.removeprefix("without_")]
                )
            )
            if s in SITES:
                check(r["count"] >= 5, "individual data")
            writer.writerow([m, w, s, *[r.get(k, "") for k in COUNTS + METRICS]])
    return {"scores.csv": table.getvalue().encode()}


def evidence():
    receipt = read(HERE / "receipts.json")
    proof = read(HERE / "crosscheck.json")
    stages = receipt["stages"]
    check(
        sha(HERE / "kit/LOCK.json") == LOCK == stages["LOCK"]["sha256"], "method lock"
    )
    lock = read(HERE / "kit/LOCK.json")
    check(
        sha(HERE / "kit/PROTOCOL.md") == lock["method"] == receipt["method_sha256"],
        "method",
    )
    check(
        receipt["results_sha256"] == RESULTS == proof["score_sha256"], "score receipt"
    )
    check(stages["score-lock"]["sha256"] == proof["score_receipt_sha256"], "crosscheck")
    check(
        proof["strict_checks"] == "PASS"
        and proof["score_fields"] == 4870
        and max(proof["prediction_delta"], proof["max_score_delta"]) < 5e-14,
        "independent audit",
    )
    names = [
        "LOCK",
        "input-lock",
        "forecast-lock",
        "match-lock",
        "prediction-lock",
        "score-lock",
    ]
    dates = [datetime.fromisoformat(stages[name]["utc"]) for name in names]
    check(
        all(a < b for a, b in zip(dates, dates[1:]))
        and stages["LOCK"]["utc"] == lock["utc"],
        "phase order",
    )
    check(
        receipt["coverage"]["photos"] == receipt["coverage"]["unique"] == 180,
        "coverage count",
    )
    for name, h in lock["acquisition"].items():
        check(sha(HERE / "kit" / name) == h, name)
    for name, h in lock["model"].items():
        f = (
            HERE / "model" / Path(name).name
            if name.startswith("build/")
            else ROOT / name
        )
        check(sha(f) == h, name)
    for name, h in read(HERE / "code.json").items():
        if name in ("region_map.py", "frozen_matcher.py", "geo_utils.py"):
            p = ROOT / "scripts/localization" / name
        elif name == "inference.py":
            p = ROOT / "scripts/p1" / name
        else:
            p = HERE / "kit" / ("replay.sh" if name == "replay.command" else name)
        check(sha(p) == h, name)
    return stages


def scores():
    with (HERE / "scores.csv").open(newline="") as src:
        reader = csv.DictReader(src)
        check(
            reader.fieldnames == ["regime", "window", "scope", *COUNTS, *METRICS],
            "columns",
        )
        out = {}
        for r in reader:
            key = r["regime"], r["window"], r["scope"]
            check(key not in out and None not in r, "duplicate or malformed row")
            val = {k: float(r[k]) for k in METRICS}
            check(all(math.isfinite(x) for x in val.values()), "invalid number")
            if key[-1] in SITES:
                val.update({k: int(r[k]) for k in COUNTS})
                check(
                    5 <= val["count"] <= 60
                    and 0 <= val["correct"] <= val["accepted"] <= val["count"],
                    "counts",
                )
                check(0 <= val["ambiguous"] <= val["accepted"], "ambiguity")
                check(
                    0
                    <= val["n_min"]
                    <= val["n_mean"]
                    <= val["n_max"]
                    <= (59 if key[0] == "all_history" else 20),
                    "history length",
                )
            else:
                check(all(r[k] == "" for k in COUNTS), "unexpected counts")
            out[key] = val
    check(set(out) == {(m, w, s) for m, w in WINDOWS for s in SCOPES}, "coverage")
    return out


def all_positive(rows, j):
    return all(r["gain_" + j] > 0 for r in rows)


def verify(d):
    for m, w in WINDOWS:
        for s in SCOPES:
            r = d[m, w, s]
            check(all(0 <= r["loss_" + j] <= 1 for j in "uhvgp"), "loss")
            for j in "hvg":
                near(r["gain_" + j], r["loss_" + j] - r["loss_u"])
            if s not in SITES:
                included = [d[m, w, t] for t in SITES if "without_" + t != s]
                for k in METRICS:
                    near(r[k], mean(a[k] for a in included))
    for s in SITES:
        base = d["last20", "all", s]
        for m in MODES:
            full = d[m, "all", s]
            for k in ("count", "accepted", "correct", "ambiguous", "loss_p"):
                near(full[k], base[k])
        for w, total in zip(PRIMARY, (60, 5, 55), strict=True):
            check(d["last20", w, s]["count"] == total, "window size")
        rows = [d["last20", w, s] for w in ("first5", "later")]
        for k in COUNTS[:4]:
            near(sum(r[k] for r in rows), base[k])
        for k in METRICS:
            near(sum(r[k] * r["count"] for r in rows) / 60, base[k])
        for w in ("cold", "first5"):
            r = d["last20", w, s]
            near(r["n_mean"], 0)
            near(r["loss_u"], r["loss_p"])
            near(r["loss_h"], 0.25)
    for m, w in WINDOWS:
        group = [d[m, w, s] for s in SITES]
        v = d[m, w, "equal_region"]
        ok = all_positive(group, "h")
        stronger = all(all_positive(group, j) for j in "hvg")
        print(
            f"{m:12} {w:16} map+feedback={v['loss_u']:.6f} feedback={v['loss_h']:.6f} gain={v['gain_h']:+.6f} win={ok} stronger={stronger}"
        )
    early = all_positive([d["last20", "first5", s] for s in SITES], "h")
    print(
        "Helps most at the start:",
        early
        and all(
            d["last20", "first5", s]["gain_h"] > d["last20", "later", s]["gain_h"]
            for s in SITES
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--run", type=Path, help="Optional private directory with the sealed records"
    )
    args = parser.parse_args()
    seals = evidence()
    verify(scores())
    if args.run:
        for label, stage in seals.items():
            if label != "LOCK":
                check(sha(args.run / (label + ".json")) == stage["sha256"], label)
        for name, b in files_from_run(args.run).items():
            check((HERE / name).read_bytes() == b, name)
        print("The CSV export agrees byte for byte with the sealed run.")
