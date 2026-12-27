"""Check the 500-photo extension aggregates and print its table without images."""
from collections import Counter
import csv
import hashlib
import json
from math import isclose, isfinite
from pathlib import Path
from statistics import mean
import sys

SOURCE = Path(__file__).resolve().parent
GROUPS = ("01", "05", "08", "10", "11")
MATCHERS = ("dino", "rootsift")
METRICS = ("dino_success_rate", "rootsift_success_rate", "success_delta",
           "dino_brier_reduction", "rootsift_brier_reduction", "reduction_delta")
INITIAL = "1bc11abcfde348fc644b321bd13fcfb36baa803f03dd028ec10dbeae51d8ae62"
FUNCTIONS = "4285e7fcfa708224dd94adff1149109a0043abe3a6312ddc229e513fa9aa3b43"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def close(a, b, label):
    require(isclose(a, b, abs_tol=1e-12, rel_tol=0), "Unexpected " + label)


def verify_files(run):
    pairs = [line.split("  ") for line in (SOURCE/"PREMATCH.sha256").read_text().splitlines()]
    names = {"match.py": "code", "score.py": "scorer", "protocol.md": "protocol"}
    require(len(pairs) == len(names) and {name for _, name in pairs} == names.keys(),
            "Missing or extra protocol files")
    for digest, name in pairs:
        require(digest == run[names[name]] == hashlib.sha256((SOURCE/name).read_bytes()).hexdigest(),
                "Changed protocol file " + name)
    program = (SOURCE/"match.py").read_text()
    core = program[program.index("def prior("):program.index("def main(")]
    require(hashlib.sha256(core.encode()).hexdigest() == FUNCTIONS,
            "Changed prior, search, matching or control code")
    require(run["initial_selection"] == INITIAL, "Wrong initial exclusion list")


def verify(data):
    charts = data["results"]
    require(set(charts) == {*GROUPS, "equal_regions"} and set(data["omit_region"]) == set(GROUPS),
            "Unexpected region set")
    overall = charts["equal_regions"]
    decisions = Counter()
    for key in (*GROUPS, "equal_regions"):
        combined = key == "equal_regions"
        row = charts[key]
        n = 4500 if combined else 900
        require(row["attempts"] == n == row["photographs"] * 9, "Unexpected sample size")
        require(0 <= row["mean_forecast"] <= 1, "Invalid mean forecast")
        if combined:
            require(dict(decisions) == data["decisions"], "Decision totals")
            close(row["mean_forecast"], mean(charts[g]["mean_forecast"] for g in GROUPS), "mean forecast")
        else:
            decisions.update(row["decisions"])
            require(sum(row["decisions"].values()) == n and
                    row["decisions"].get("accepted", 0) == row["rootsift"]["accepted"],
                    "Inconsistent decisions")
        joint = row["joint_correct"]
        require(set(joint) == {"both", "dino_only", "rootsift_only", "neither"}
                and sum(joint.values()) == n and min(joint.values()) >= 0, "Invalid joint outcomes")
        est = row["estimates"]
        require(set(est) == set(METRICS), "Invalid metric names")
        for matcher in MATCHERS:
            counts = row[matcher]
            require(counts["accepted"] + counts["rejected"] == n and
                    counts["accepted"] == counts["correct"] + counts["wrong"] and
                    min(counts.values()) >= 0, "Invalid acceptance count")
            require(counts["correct"] == joint["both"] + joint[matcher + "_only"], "Invalid success count")
            require(counts["photos_with_success"] <= counts["photos_with_accept"] <= n//9, "Photo counts")
            for field, total in (("photos_with_success", "correct"), ("photos_with_accept", "accepted")):
                require(counts[field] <= counts[total] <= 9*counts[field], "Photo and attempt mismatch")
            close(counts["correct"]/n, est[matcher + "_success_rate"]["value"], "success rate")
        for field in ("success_rate", "brier_reduction"):
            delta = "success_delta" if field == "success_rate" else "reduction_delta"
            close(est[delta]["value"], est["rootsift_" + field]["value"] - est["dino_" + field]["value"],
                  delta)
        for name, metric in est.items():
            require(set(metric) == {"low95", "value", "high95"} and all(map(isfinite, metric.values()))
                    and metric["low95"] <= metric["high95"], "Invalid interval")
            if combined:
                close(metric["value"], mean(charts[g]["estimates"][name]["value"] for g in GROUPS),
                      name + " average")
            else:
                close(data["omit_region"][key][name],
                      mean(charts[g]["estimates"][name]["value"] for g in GROUPS if g != key),
                      name + " omission")
    for category in (*MATCHERS, "joint_correct"):
        for name, total in overall[category].items():
            require(total == sum(charts[g][category][name] for g in GROUPS), "Inconsistent total " + name)


def table():
    data = json.loads((SOURCE/"summary.json").read_bytes())
    verify_files(data["run"])
    verify(data)
    rows = [["Region", "Mean p", "DINOv2 accepted", "DINOv2 correct", "DINOv2 Δ",
             "RootSIFT accepted", "RootSIFT correct", "RootSIFT Δ"]]
    for key in (*GROUPS, "equal_regions"):
        region = data["results"][key]
        row = ["All" if key == "equal_regions" else key, f'{region["mean_forecast"]:.4f}']
        for matcher in MATCHERS:
            counts = region[matcher]
            reduction = region["estimates"][matcher + "_brier_reduction"]["value"]
            row.extend([str(counts["accepted"]), str(counts["correct"]),
                        f"{reduction:+.5f}".replace("-", "−")])
        rows.append(row)
    return rows


if __name__ == "__main__":
    csv.writer(sys.stdout, lineterminator="\n").writerows(table())
