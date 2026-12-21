"""Descriptive displays from existing, completed forecasts. No model runs or changes to the test."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
P1 = ROOT / "reports/p1"
HERE = ROOT / "reports/p3"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def checked(rel, expected):
    path = ROOT / rel
    with path.open("rb") as f:
        require(hashlib.file_digest(f, "sha256").hexdigest() == expected, rel)
    return path


def series(path, field):
    pairs = {}
    for line in path.read_text().splitlines():
        item = json.loads(line)
        key = item["attempt"]
        require(key not in pairs, "Repeated attempt")
        pairs[key] = item[field]
    return pairs


def swiss():
    meta = json.loads((P1 / "evaluation.json").read_text())
    pin = json.loads((ROOT / "configs/p1_execution.json").read_text())
    photos = pd.read_csv(
        checked("build/p0_next/custody/photos.csv", pin["photos_sha256"]),
        usecols=["photo", "site"],
    )
    attempts = pd.read_csv(
        checked("build/p0_next/custody/attempts.csv", pin["attempts_sha256"]),
        usecols=["photo", "attempt", "radius", "draw"],
    )
    scores = series(
        checked(
            "build/p1/run/forecasts.jsonl", meta["receipts"]["forecasts"]["sha256"]
        ),
        "texture",
    )
    labels = series(
        checked(
            "build/p1/evaluation/adjudication.jsonl", meta["private_ledger_sha256"]
        ),
        "primary_labels",
    )
    require(
        len(attempts) == len(scores) == len(labels) == 1215
        and set(attempts.attempt) == scores.keys() == labels.keys(),
        "Unmatched Swiss inputs",
    )
    d = attempts.merge(photos, on="photo", how="left", validate="many_to_one")
    require(
        len(photos) == 135
        and d.site.notna().all()
        and d.groupby("photo").size().eq(9).all(),
        "Swiss roster",
    )
    require(
        all(v in ([0], [1]) for v in labels.values()),
        "Ambiguous, withhold point results",
    )
    d["p"] = d.attempt.map(scores)
    d["y"] = d.attempt.map({k: v[0] for k, v in labels.items()})
    for site, a in d.groupby("site"):
        v = meta["primary"]["sites"][site]
        require(
            len(a) == v["attempts"] and a.y.sum() == v["accepted_correct"],
            "Swiss counts",
        )
        score = (a.p - a.y).pow(2).groupby(a.photo).mean().mean()
        require(abs(score - v["texture_brier_range"][0]) < 1e-12, "Swiss Brier")
    d.site = d.site.str.title()
    return d[["site", "p", "y"]]


def development():
    x = pd.read_csv(
        checked(
            "build/p1/dev/predictions.csv",
            "dd2acfa1d3b32d3c868fdbdb781f930b921b513b8b3e6742ce51486b908e2705",
        ),
        usecols=["group_7", "label", "lr_texture_fe", "filename"],
    )
    require(
        len(x) == 58995
        and x.filename.nunique() == 6555
        and x.groupby("filename").size().eq(9).all(),
        "Development roster",
    )
    return x.rename(columns={"group_7": "site", "lr_texture_fe": "p", "label": "y"})[
        ["site", "p", "y"]
    ]


def bands(x):
    require(
        x.p.between(0, 1).all() and x.y.isin((0, 1)).all(),
        "Invalid probability or event",
    )
    rows = []
    for site, d in x.groupby("site"):
        # Stable order for equal probabilities. The bands are descriptive, not a forecast rule.
        d = d.sort_values("p", kind="stable")
        for i, j in enumerate(np.array_split(np.arange(len(d)), 5), 1):
            part = d.iloc[j]
            require(len(part) >= 45, "Small cell")
            rows.append(
                dict(
                    site=site,
                    band=i,
                    n=len(part),
                    success=int(part.y.sum()),
                    mean_probability=part.p.mean(),
                    observed=part.y.mean(),
                    minimum=part.p.min(),
                    maximum=part.p.max(),
                )
            )
    return pd.DataFrame(rows)


def regions():
    led = pd.read_csv(
        checked(
            "build/p0/reference_v1/ledger.csv",
            json.loads((ROOT / "reports/p0/benchmark.json").read_text())[
                "ledger_sha256"
            ],
        ),
        dtype={"region": str},
        usecols=["region", "original_lon", "original_lat", "decision"],
    )
    groups = json.loads((ROOT / "configs/splits_v1.json").read_text())["schemes"][
        "primary_7group"
    ]["groups"]
    rows = []
    for group, item in sorted(groups.items()):
        ids = [r for r in item["regions"] if r != "07"]
        part = led[led.region.isin(ids) & led.decision.eq("original_unverified")]
        require(set(ids) == set(part.region), "Flight missing")
        rows.append(
            dict(
                group=group,
                flights="/".join(ids),
                east_deg=round(part.original_lon.mean(), 1),
                north_deg=round(part.original_lat.mean(), 1),
                photos=len(part),
            )
        )
    require(sum(x["photos"] for x in rows) == 6652, "Wrong groups")
    return pd.DataFrame(rows)


def run(target):
    target.mkdir(parents=True, exist_ok=True)
    display = bands(pd.concat([development(), swiss()], ignore_index=True))
    display.to_csv(target / "calibration.csv", index=False, float_format="%.10f")
    regions().to_csv(target / "regions.csv", index=False)
    cases = pd.read_csv(ROOT / "build/p3/cases.csv")
    require(
        cases.case.tolist() == ["success", "failure"]
        and cases.cohort.eq("quarantine").all(),
        "Expected two development examples",
    )
    rows = []
    for case in cases.itertuples():
        sample = {
            "case": case.case,
            "inliers": case.inliers,
            "radius": case.radius_m,
            "p": round(case.forecast_calibrated, 3),
        }
        for obj in ["prior", "fix"]:
            xy = [getattr(case, f"{obj}_{axis}_m") for axis in ["east", "north"]]
            err = getattr(case, f"{obj}_error_m")
            require(abs(np.linalg.norm(xy) - err) < 0.1, "Invalid illustrative offset")
            sample[obj] = [round(z) for z in xy]
            sample[obj + "_m"] = round(err, 1)
        rows.append(sample)
    (target / "examples.json").write_text(json.dumps(rows, indent=2) + "\n")
    print(
        display.groupby("site")
        .apply(
            lambda g: pd.Series(
                [
                    g.n.sum(),
                    g.success.sum(),
                    np.average(g.mean_probability, weights=g.n),
                    g.success.sum() / g.n.sum(),
                ]
            ),
            include_groups=False,
        )
        .round(6)
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, default=HERE)
    run(cli.parse_args().output)
