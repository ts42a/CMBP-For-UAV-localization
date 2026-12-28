"""Reconstruct the source-rate comparisons from published aggregates, with no target fitting."""

from statistics import mean
from collections import defaultdict
import csv, json


def public(files):
    def read(key):
        return files[key].read_bytes().decode()

    group_for = {
        region: r["group"]
        for r in csv.DictReader(read("regions.csv").splitlines())
        for region in r["flights"].split("/")
    }
    groups = defaultdict(lambda: dict(correct=0, total=0))
    for r in csv.DictReader(read("cohorts.csv").splitlines()):
        if r["cohort"] == "quarantine" and r["region"] != "all":
            g = group_for[r["region"]]
            groups[g]["correct"] += int(r["accepted_correct"])
            groups[g]["total"] += int(r["attempts"])
        if r["cohort"] == "quarantine_full" and r["region"] == "all":
            full = dict(correct=int(r["accepted_correct"]), total=int(r["attempts"]))
    sites = json.loads(read("evaluation.json"))["primary"]["sites"]
    return dict(
        groups=dict(groups),
        full=full,
        sites={
            s: dict(
                correct=x["accepted_correct"], total=x["attempts"], map=x["texture_brier_range"][0]
            )
            for s, x in sites.items()
        },
    )


def rates(data):
    def rate(x):
        return x["correct"] / x["total"]

    def score(p, r):
        return p * p + (1 - 2 * p) * r

    groups = data["groups"]
    result = dict(inputs=data, swiss={}, china={})
    for name, p in (
        ("equal_source", mean(map(rate, groups.values()))),
        ("pooled_with_pilots", rate(data["full"])),
        ("half", 0.5),
        ("texture", None),
    ):
        scores = {
            s: site["map"] if p is None else score(p, rate(site))
            for s, site in data["sites"].items()
        }
        overall = sum(scores[s] * v["total"] for s, v in data["sites"].items()) / sum(
            v["total"] for v in data["sites"].values()
        )
        result["swiss"][name] = dict(
            probability=p, by_site=scores, equal_site=mean(scores.values()), pooled=overall
        )
    for k in ("other_groups", "other_pooled"):
        losses = {}
        for g, r in groups.items():
            train = [v for j, v in groups.items() if j != g]
            p = (
                mean(map(rate, train))
                if k == "other_groups"
                else sum(v["correct"] for v in train) / sum(v["total"] for v in train)
            )
            losses[g] = score(p, rate(r))
        result["china"][k] = dict(by_group=losses, macro=mean(losses.values()))
    return result
