"""Render the retrospective matcher table from the released summary, without images."""
import csv
import json
from math import isclose
from pathlib import Path
from statistics import mean
import sys


def table():
    data = json.loads(Path(__file__).with_name("summary.json").read_bytes())["results"]
    regions = ["01", "05", "11"]
    if set(data) != {*regions, "equal_regions"}:
        raise ValueError("Unexpected region set")
    matchers = ("dino", "rootsift")
    rows = [["Region", "Mean p", "DINOv2 accepted", "DINOv2 correct", "DINOv2 Δ",
             "RootSIFT accepted", "RootSIFT correct", "RootSIFT Δ"]]
    for key in [*regions, "equal_regions"]:
        combined = key == "equal_regions"
        group = data[key]
        if group["attempts"] != (432 if combined else 144):
            raise ValueError(f"Unexpected sample size in {key}")
        row = ["All" if combined else key, f'{group["mean_forecast"]:.4f}']
        for matcher in matchers:
            counts = group[matcher]
            metric = matcher + "_brier_reduction"
            reduction = group["estimates"][metric]["value"]
            if combined:
                for name in ("accepted", "correct"):
                    if counts[name] != sum(data[g][matcher][name] for g in regions):
                        raise ValueError(f"Inconsistent {matcher} {name} total")
                for result, expected in (
                    (reduction, mean(data[g]["estimates"][metric]["value"] for g in regions)),
                    (group["mean_forecast"], mean(data[g]["mean_forecast"] for g in regions)),
                ):
                    if not isclose(result, expected, abs_tol=1e-14, rel_tol=0):
                        raise ValueError(f"Inconsistent equal-region mean for {matcher}")
            row.extend([str(counts["accepted"]), str(counts["correct"]),
                        f"{reduction:+.5f}".replace("-", "−")])
        rows.append(row)
    return rows


if __name__ == "__main__":
    csv.writer(sys.stdout, lineterminator="\n").writerows(table())
