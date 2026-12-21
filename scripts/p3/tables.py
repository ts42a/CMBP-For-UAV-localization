"""Produce the five editable article tables from the portable, aggregate evidence."""

import argparse
import csv
import json
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "reports/p3"
P1 = ROOT / "reports/p1"


def rows(path, **filters):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return [
            row
            for row in csv.DictReader(f)
            if all(row[key] == str(value) for key, value in filters.items())
        ]


def one(path, **filters):
    (row,) = rows(path, **filters)
    return row


def comparison():
    headers = [
        "Study",
        "Inputs",
        "Timing",
        "Reference",
        "Separation",
        "Labels used",
        "Output",
    ]
    data = rows(REPORT / "comparison.csv")
    return [headers] + [
        [
            row[k]
            for k in (
                "method",
                "inputs",
                "timing",
                "reference",
                "geography",
                "labels",
                "outcome",
            )
        ]
        for row in data
    ]


def transfer():
    v = json.loads((P1 / "evaluation.json").read_text())["primary"]
    out = [
        [
            "Site",
            "Trials",
            "Rejected",
            "Correct",
            "Wrong",
            "Mean p",
            "Brier",
            "Reduction",
        ]
    ]
    probs = []
    for site in ("yverdon", "vufflens", "equal_site"):
        item = v[site] if site == "equal_site" else v["sites"][site]
        if site != "equal_site":
            cells = rows(REPORT / "calibration.csv", site=site.title())
            n = sum(int(t["n"]) for t in cells)
            if (
                n != item["attempts"]
                or sum(int(t["success"]) for t in cells) != item["accepted_correct"]
            ):
                raise ValueError(site)
            p = sum(int(t["n"]) * float(t["mean_probability"]) for t in cells) / n
            probs.append(p)
        else:
            p = mean(probs)
        b = item["texture_brier_range"]
        if (
            b[0] != b[1]
            or item["ambiguous"]
            or abs(0.25 - b[0] - item["point_contrast"]) > 1e-12
        ):
            raise ValueError("Cannot report point contrast")
        out.append(
            [
                site.title() if site != "equal_site" else "Both",
                *[
                    f"{item[k]:,}"
                    for k in (
                        "attempts",
                        "rejections",
                        "accepted_correct",
                        "accepted_incorrect",
                    )
                ],
                f"{p:.4f}",
                f"{b[0]:.6f}",
                f"{item['point_contrast']:.6f}",
            ]
        )
    return out


def groups():
    path = P1 / "dev_metrics.csv"
    out = [
        [
            "Group",
            "Trials",
            "Observed",
            "Raw p",
            "Cal. p",
            "Raw loss",
            "Cal. loss",
            "AUROC",
        ]
    ]
    for i in range(1, 8):
        g = f"G{i}"
        raw, fe = (
            one(path, unit="group_7", id=g, model="lr_texture_" + suffix)
            for suffix in ("raw", "fe")
        )
        if raw["n"] != fe["n"] or raw["prevalence"] != fe["prevalence"]:
            raise ValueError("Unpaired group")
        out.append(
            [
                g,
                f"{int(fe['n']):,}",
                *[
                    f"{float(v):.4f}"
                    for v in (
                        raw["prevalence"],
                        raw["forecast"],
                        fe["forecast"],
                        raw["brier"],
                        fe["brier"],
                        fe["auroc"],
                    )
                ],
            ]
        )
    return out


def window():
    out = [["Population", "Radius", "Trials", "Empty", "Correct", "Wrong", "Rejected"]]
    for name in ("original", "quarantine"):
        for relation in ("inside", "outside", "all"):
            x = one(
                REPORT / "cohorts.radius.csv",
                region="all",
                radius_m="all",
                cohort=name,
                radius_relation=relation,
            )
            fields = [
                "attempts",
                "empty",
                "accepted_correct",
                "accepted_wrong",
                "rejected",
            ]
            n, e, c, w, r = [int(x[k]) for k in fields]
            if c + w + r != n or e > r:
                raise ValueError("Bad counts")
            out.append(
                [
                    {"original": "Original", "quarantine": "Retained"}[name],
                    relation.title(),
                    *[f"{v:,}" for v in (n, e, c, w, r)],
                ]
            )
    return out


def crops():
    out = [
        [
            "Region",
            "Policy",
            "Trials",
            "Correct",
            "Correct %",
            "Wrong",
            "Over 500 m",
            "Precision %",
        ]
    ]
    for region, cohort, arms in [
        ("06", "original", ("A0", "S1.33", "A1")),
        ("06", "quarantine", ("A0", "A1")),
        ("11", "shared", ("A0", "A1", "A2")),
    ]:
        for arm in arms:
            x = one(
                ROOT / "reports/p2/operating.csv",
                cohort=cohort,
                region=region,
                arm=arm,
                tolerance_m=100,
            )
            n, c, w, s = (
                int(x[k]) for k in ("attempts", "correct", "wrong", "accepted_over500")
            )
            if s > w or c + w != int(x["accepted"]):
                raise ValueError("Bad operating counts")
            out.append(
                [
                    region + (" retained" if cohort == "quarantine" else ""),
                    arm,
                    f"{n:,}",
                    f"{c:,}",
                    f"{100 * c / n:.1f}",
                    f"{w:,}",
                    str(s),
                    f"{100 * c / (w + c):.2f}",
                ]
            )
    return out


def build():
    return [fn() for fn in (comparison, transfer, groups, window, crops)]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, default=REPORT / "tables.json")
    args = cli.parse_args()
    args.output.write_text(json.dumps(build(), ensure_ascii=False, indent=2) + "\n")
