"""Audit public delayed-feedback aggregates. Optionally rerun the controlled calculations."""

import argparse
import csv
import hashlib
import json
import math
import sys
from fractions import Fraction
from pathlib import Path
from statistics import fmean

import baseline
import decision
import swiss

HERE = Path(__file__).resolve().parent
GROUPS = decision.GROUPS
SITES = swiss.SITES


def require(value, field):
    if not value:
        raise ValueError(field)


def check(actual, expected, field):
    """Compare all nested fields, allowing only absolute floating point roundoff."""
    if isinstance(expected, dict):
        require(isinstance(actual, dict) and actual.keys() == expected.keys(), field)
        for k, v in expected.items():
            check(actual[k], v, f"{field}.{k}")
    elif isinstance(expected, list):
        require(isinstance(actual, list) and len(expected) == len(actual), field)
        for i, v in enumerate(expected):
            check(actual[i], v, f"{field}[{i}]")
    elif type(expected) in (float, int, Fraction):
        require(
            type(actual) in (float, int, Fraction)
            and math.isclose(actual, expected, rel_tol=0, abs_tol=1e-12),
            field,
        )
    else:
        require(type(expected) is type(actual) and expected == actual, field)


def read(name):
    return json.loads((HERE / name).read_bytes())


def pinned(path, expected, name):
    require(
        path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == expected,
        f"Missing or changed input {name}",
    )
    return path


def public_inputs(root):
    for row in (HERE / "SHA256SUMS").read_text(encoding="ascii").splitlines():
        digest, name = row.split()
        pinned(HERE / name, digest, name)
    pins = read("inputs.json")
    for name, digest in pins["methods"].items():
        pinned(HERE / name, digest, name)
    return {Path(k).name: pinned(root / k, digest, k) for k, digest in pins["public"].items()}


def china_scores(files, base, data, controls, geography):
    counts = {g: v["total"] for g, v in base["inputs"]["groups"].items()}
    check(
        [data["photos"], data["episodes"], data["attempts"]],
        [6555, 11, sum(counts.values())],
        "cohort",
    )
    check(data["accepted"], data["correct"] + data["false_accepts"], "Chinese acceptances")
    check(
        data["correct"], sum(v["correct"] for v in base["inputs"]["groups"].values()), "successes"
    )
    check(data["accepted"] + data["rejected"], data["attempts"], "attempts")
    check(data["success"]["macro"], base["swiss"]["equal_source"]["probability"], "source rate")
    scores = data["scores"]
    with files["dev_metrics.csv"].open(encoding="utf-8") as rows:
        old = {
            r["id"]: float(r["brier"])
            for r in csv.DictReader(rows)
            if r["unit"] == "group_7" and r["model"] == "lr_texture_fe"
        }
    require(
        old.keys() == counts.keys()
        and all(abs(old[g] - scores["map"]["by_group"][g]) < 1e-9 for g in GROUPS),
        "published map scores",
    )
    for k, v in base["china"].items():
        check({field: scores[k][field] for field in v}, v, k)

    def aggregate(row):
        values = row["by_group"]
        require(
            values.keys() == counts.keys() and all(0 <= v <= 1 for v in values.values()),
            "group rates",
        )
        check(row["macro"], fmean(values.values()), "equal groups")
        check(
            row["pooled"],
            math.fsum(values[g] * counts[g] for g in values) / sum(counts.values()),
            "pooled",
        )

    for row in [
        data["success"],
        data["acceptance"],
        *scores.values(),
        *data["proxy_scores"].values(),
        *controls["scores"].values(),
    ]:
        aggregate(row)
    for setting in data["sensitivity"].values():
        for size in ("5", "20", "50"):
            for row in setting[size].values():
                aggregate(row)
    check(data["sensitivity"]["fixed_60"]["20"]["update"], scores["update"], "fixed primary")
    check(controls["scores"]["update"], scores["update"], "follow-up primary")
    for g, row in geography["by_group"].items():
        check(row["attempts"], counts[g], g)
        for method, stats in row["scores"].items():
            check(stats["brier"], scores[method]["by_group"][g], g)
            check(stats["brier"], (stats["mean_p"] - row["event_rate"]) ** 2 + stats["within"], g)
    for table, rows, sep, omitted in [
        (scores, data["comparisons"], "_vs_", "omitted"),
        (controls["scores"], controls["contrasts"], "_minus_", "omission"),
    ]:
        for name, result in rows.items():
            a, b = (table[k]["by_group"] for k in name.split(sep))
            gains = {g: a[g] - b[g] for g in GROUPS}
            leave = {g: fmean(v for j, v in gains.items() if g != j) for g in GROUPS}
            check(result["by_group"], gains, name)
            check(result[omitted], leave, name)
            check(result["wins"], sum(x > 0 for x in gains.values()), name)
            check(result.get("gain", result.get("macro")), fmean(gains.values()), name)
            if "stable" in result:
                check(
                    result["stable"],
                    result["gain"] > 0 and result["wins"] >= 5 and min(leave.values()) > 0,
                    name,
                )


def swiss_scores(base, data):
    for delay, table in data["forecast"].items():
        for site in SITES:
            cells = table[site]
            total = cells["all"]["count"]
            check(total, base["inputs"]["sites"][site]["total"], site)
            subsets = [cells[k] for k in ("cold", "partial", "full") if cells[k]["count"]]
            check(sum(r["count"] for r in subsets), total, site)
            losses = cells["all"]["loss"]
            for k, v in losses.items():
                check(v, sum(r["count"] * r["loss"][k] for r in subsets) / total, k)
            for k, original in [
                ("source", "equal_source"),
                ("pooled", "pooled_with_pilots"),
                ("map", "texture"),
                ("half", "half"),
            ]:
                check(losses[k], base["swiss"][original]["by_site"][site], site)
            check(losses["zero"], base["inputs"]["sites"][site]["correct"] / total, site)
        for k, v in table["equal_site"].items():
            check(v, fmean(table[s]["all"]["loss"][k] for s in SITES), delay)
    primary = data["forecast"]["60"]
    for k, rows in data["diagnostics"].items():
        a, b = k.split("_minus_")
        for s in (*SITES, "equal_site"):
            loss = primary[s] if s == "equal_site" else primary[s]["all"]["loss"]
            check(rows[s]["gap"], loss[a] - loss[b], k)
            lo, hi = rows[s]["label_bounds"]
            require(lo - 1e-12 <= rows[s]["gap"] <= hi + 1e-12, k)
        omitted = [
            (v + rows[other]["gap"]) / 2
            for site, other in (SITES, SITES[::-1])
            for v in rows[site]["omit_one"]
        ]
        check(rows["equal_site"]["omit_one"], [min(omitted), max(omitted)], k)
        check(
            rows["equal_site"]["without_both"],
            fmean(rows[site]["without_positive"] for site in SITES),
            k,
        )
        if b == "update":
            check(data["improved_both"][a], all(rows[s]["gap"] > 0 for s in SITES), k)


def decisions():
    rows = {}
    with (HERE / "china_decisions.csv").open(encoding="utf-8", newline="") as data:
        for r in csv.DictReader(data):
            run, group, method = (r.pop(k) for k in ("run", "group", "policy"))
            cell = rows.setdefault(run, {}).setdefault(group, {})
            require(method not in cell, "duplicate policy")
            cell[method] = {
                k: float(v) if v else None for k, v in r.items() if v or k == "wrong_rate"
            }
    require(set(rows) == {"fixed_60", "fixed_5", "mixed_60", "mixed_5"}, "decision settings")
    return rows


def policy_checks(rows, swiss_run=False):
    groups = SITES if swiss_run else GROUPS
    require(set(rows) == set(groups), "policy groups")
    for group, methods in rows.items():
        require(set(methods) == set(swiss.PAIRS if swiss_run else decision.POLICIES), group)
        for method, row in methods.items():
            total = row["positions"] if swiss_run else row["pairs"] * 2
            start, end, calls = [
                row[k]
                for k in (
                    ("prior", "within", "calls")
                    if swiss_run
                    else ("within_prior", "within_final", "attempts")
                )
            ]
            check(calls, 0 if method in ("retain", "keep") else total / 2, method)
            check(end, start + row["rescues"] - row["spoils"], method)
            check(row["final_rate"], end / total, method)
            check(row["wrong_rate"], row["wrong"] / calls if calls else None, method)
            require(0 <= row["spoils"] <= row["wrong"] <= calls, method)
            if method == "random":
                for k, v in row.items():
                    check(v, (methods["first"][k] + methods["second"][k]) / 2, k)

    # Chinese comparisons must hold overall and under each whole-group omission.
    # Swiss comparisons must hold overall and individually at both sites.
    parts = [groups] + (
        [(s,) for s in groups]
        if swiss_run
        else [tuple(k for k in groups if k != g) for g in groups]
    )
    results = {}
    for candidate in ("update",) if swiss_run else decision.CANDIDATES:

        def passes(part, base):
            def rate(k, field):
                return fmean(rows[g][k][field] for g in part)

            return rate(candidate, "final_rate") > rate(base, "final_rate") and rate(
                candidate, "wrong_rate"
            ) <= rate(base, "wrong_rate")

        comparisons = [passes(part, b) for part in parts for b in ("map", "random")]
        results[candidate] = all(comparisons)
    return results


def controlled(mapping, public, base, china, controls, geo, surveys, policies):
    import replay
    import decompose

    if mapping == "-":
        directory, paths = Path.cwd(), json.load(sys.stdin)
    else:
        config = Path(mapping)
        directory, paths = config.parent, json.loads(config.read_bytes())
    expected = read("inputs.json")["controlled"]
    require(paths.keys() == expected.keys(), "Expected exactly the 13 controlled input roles")
    inputs = {**public, **{k: pinned(directory / paths[k], d, k) for k, d in expected.items()}}
    replay.receipts(inputs)
    data = replay.ingest(inputs)
    primary = replay.run(data)
    check(primary, china, "Chinese replay")
    check(decompose.run(data), geo, "geography")
    budget = decision.run(inputs)
    for design, groups in policies.items():
        for g, values in groups.items():
            check(budget["runs"][design]["groups"][g]["policies"], values, design)
    check(swiss.run(inputs, base["swiss"]), surveys, "Swiss replay")
    check(replay.control(data, primary["scores"]), controls, "follow-up")
    print("Controlled replay matches the released scores and policy rows.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE.parents[1], help="Public checkout root")
    parser.add_argument("--controlled", help="Private JSON input mapping, or - for standard input")
    args = parser.parse_args()
    files = public_inputs(args.root)
    base = baseline.rates(baseline.public(files))
    check(base, read("baseline.json"), "source rates")
    china, controls = read("china.json"), read("control.json")
    surveys, geo = read("swiss.json"), read("geography.json")
    china_scores(files, base, china, controls, geo)
    swiss_scores(base, surveys)
    policies = decisions()
    for design, group in policies.items():
        check(policy_checks(group), {"update": False, "history": False}, design)
    swiss_policies = {s: surveys["decisions"][s] for s in SITES}
    check(policy_checks(swiss_policies, True)["update"], surveys["decisions"]["pass"], "Swiss rule")
    for m, rates in surveys["decisions"]["equal_site"].items():
        for k, v in rates.items():
            check(
                v,
                None
                if m == "keep" and k == "wrong_rate"
                else fmean(swiss_policies[s][m][k] for s in SITES),
                m,
            )
    for country, rows, field in (
        ("China", policies["fixed_60"], "within_final"),
        ("Switzerland", swiss_policies, "within"),
    ):
        change = sum(v["update"][field] - v["map"][field] for v in rows.values())
        check(change, -86 if country == "China" else -5, country)
        losses = (
            {k: v["macro"] for k, v in {**china["scores"], **controls["scores"]}.items()}
            if country == "China"
            else surveys["forecast"]["60"]["equal_site"]
        )
        print(
            f"{country}  map {losses['map']:.5f}  update {losses['update']:.5f}  "
            f"elapsed {losses['elapsed']:.5f}  cumulative {losses['cumulative']:.5f}  "
            f"change within 100 m {change:+.0f}"
        )
    print("Public aggregate checks passed.")
    if args.controlled is not None:
        controlled(args.controlled, files, base, china, controls, geo, surveys, policies)


if __name__ == "__main__":
    main()
