"""Check the public paper replay or export its aggregate record from a verified run."""
import argparse
from collections import Counter
import csv
import hashlib
import io
import json
from math import isclose, sqrt
from pathlib import Path
from statistics import mean, stdev

HERE = Path(__file__).resolve().parent
REFERENCE = "bfe201455ee5c55e8a3670b1892dc990fe1b649787201bbc7f87cf76555cb852"
RUN_MATRIX = "7d6c7d027cf9bcf34af3c1891eb60aadd68e221377261a1846be77854a77f4b0"
RUN_RECEIPT = "7a9c67b5712d7a19396b36488d79bfedff5cee18f020da4ab8abe1bcbff81aa8"
SUBJECT = "3c8995a407da0cb734ac59f854f5e9cdcbb0aec8"
GROUPS = [f"G{i}" for i in range(1, 8)]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def read(file):
    return json.loads(file.read_bytes())


def rows(file):
    with file.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream, strict=True))


def baseline(root):
    registry = root / "reports/p3/reproduction.csv"
    receipt = registry.with_suffix(".json")
    require(sha(receipt) == "5b8e94f10b7f991e1042dda49b4121ccb0f843b48c203bdb231cc90172feebd5",
            "Reference receipt changed")
    ref = read(receipt)
    require(sha(registry) == ref["comparison_sha256"] == REFERENCE, "Reference registry changed")
    return ref, rows(registry)


def reconstruct(ref, prior, changes):
    """The new table differs from its reference only in twelve fresh digests."""
    require(len(prior) == len({r["project_file"] for r in prior}) == 180, "Incomplete registry")
    require(Counter(r["agreement"] for r in prior) == ref["comparisons"], "Agreement counts differ")
    expected = {str(i) for i, r in enumerate(prior, 1) if r["agreement"] != "byte-identical"}
    require(len(expected) == 12 and set(changes) == expected, "Changed comparison set")
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(prior[0]), lineterminator="\n")
    writer.writeheader()
    for i, r in enumerate(prior, 1):
        fresh = changes.get(str(i), r["fresh_sha256"])
        require((fresh == r["archived_sha256"]) == (str(i) not in changes), "Identity mismatch")
        writer.writerow(dict(r, fresh_sha256=fresh))
    require(hashlib.sha256(buffer.getvalue().encode()).hexdigest() == RUN_MATRIX,
            "Reconstructed replay registry differs")


def from_run(run, ref, prior):
    status = read(run / "status.json")
    clean = run / "reference/build/p3/clean"
    receipt = clean / "reproduction.json"
    require(status["status"] == "verified" and status["phase"] == "complete"
            and status["jobs_complete"] == status["expected_jobs"] == 45, "Replay incomplete")
    require(status["receipt_sha256"] == sha(receipt) == RUN_RECEIPT, "Unexpected replay receipt")
    require(read(run / "reference.json")["main"] == SUBJECT, "Wrong source revision")
    proof = read(receipt)
    for field in ("environment", "source", "frozen", "additional_inputs", "test_counts", "comparisons"):
        require(proof[field] == ref[field], f"Reference mismatch in {field}")
    require(set(proof["jobs"]) == set(ref["jobs"]) and len(ref["jobs"]) == 45, "Wrong job set")
    for job, meta in proof["jobs"].items():
        require(meta["exit"] == 0 and meta == read(clean / "logs" / (job + ".json")), job)
        require(sha(clean / "logs" / (job + ".log")) == meta["log_sha256"], job)
        for field in ("command", "threads"):
            require(meta[field] == ref["jobs"][job][field], job)
    registry = receipt.with_suffix(".csv")
    require(sha(registry) == proof["comparison_sha256"] == RUN_MATRIX, "Unexpected registry")
    return {str(i): b["fresh_sha256"] for i, (a, b) in
            enumerate(zip(prior, rows(registry), strict=True), 1) if a != b}


def results(root, ref, prior, changes):
    reconstruct(ref, prior, changes)
    pinned = {r["project_file"]: r["archived_sha256"] for r in prior
              if r["agreement"] == "byte-identical"}

    def source(name):
        path = "reports/" + name
        require(sha(root / path) == pinned[path], f"Changed public aggregate {path}")
        return root / path

    evaluation = read(source("p1/evaluation.json"))
    primary = evaluation["primary"]
    require(evaluation["forecast_support_labels"] == 0 and evaluation["endpoint_m"] == 100,
            "Changed Swiss protocol")
    swiss = {}
    for name, record in {**primary["sites"], "equal_site": primary["equal_site"]}.items():
        require(record["ambiguous"] == 0 and record["attempts"] == 9 * record["photos"], name)
        require(record["texture_brier_range"][0] == record["texture_brier_range"][1], name)
        swiss[name] = {k: record[k] for k in ("photos", "attempts", "accepted", "accepted_correct",
                                               "comparator_brier", "point_contrast")}
        swiss[name]["texture_brier"] = record["texture_brier_range"][0]
    require(primary["sites"] == evaluation["sensitivity"]["sites"], "Sensitivity changed")
    require(isclose(mean(swiss[s]["texture_brier"] for s in primary["sites"]),
                    swiss["equal_site"]["texture_brier"]), "Wrong Swiss weighting")

    intervals = {}
    for row in rows(source("p3/cohorts.reliability.csv")):
        if (row["cohort"], row["model"], row["variant"], row["bin"]) != (
                "quarantine", "M1_texture", "cal_v2_fe", "all"):
            continue
        group = row["group"]
        require(group not in intervals and int(row["boot_nonempty"]) == 2000, group)
        item = {k: int(row[k]) for k in ("frames", "attempts", "accepted_correct", "blocks",
                                          "positive_blocks")}
        for key in ("observed", "brier"):
            item[key] = float(row[key])
            item[key + "_ci95"] = [float(row[key + end]) for end in ("_lo", "_hi")]
        intervals[group] = item
    require(sorted(intervals) == GROUPS and sum(g["attempts"] for g in intervals.values()) == 58995,
            "Wrong development roster")

    crop = {}
    for row in rows(source("p2/operating_pairs.csv")):
        if (row["region"], row["x"], row["y"], row["tolerance_m"]) == ("06", "A1", "A0", "100"):
            crop[row["cohort"]] = {k: float(row[k]) for k in (
                "correct_delta", "correct_level", "correct_lower", "correct_upper",
                "wrong_delta", "wrong_one_sided_level", "wrong_one_sided_upper")}
    require(set(crop) == {"original", "quarantine"}, "Incomplete crop comparison")

    def half(row):
        return row["match"] == "site" and row["budget_pct"] == "50" and row["tolerance_m"] == "100"

    paired, = [r for r in rows(source("p1/dev_paired.csv")) if half(r)]
    curves = {(r["site"], r["policy"]): r for r in rows(source("p1/dev_curves.csv")) if half(r)}

    def difference(key):
        return [float(curves[g, "texture"][key]) - float(curves[g, "geometry"][key]) for g in GROUPS]

    wrong = difference("wrong_per_attempt")
    upper = mean(wrong) + 1.9431802805153022 * stdev(wrong) / sqrt(7)  # t(6) 95th percentile
    require(isclose(upper, float(paired["wrong_upper95"]), abs_tol=1e-11), "Wrong-fix limit differs")
    require(isclose(mean(difference("final_rate")), float(paired["final_delta"])), "Wrong effect")
    screen = {k: float(paired[k]) for k in ("final_delta", "wrong_delta", "wrong_upper95",
                                            "min_leave_one_out", "max_leave_one_out")}
    return {
        "source_commit": SUBJECT, "scope": "Frozen evidence replay only",
        "jobs_passed": len(ref["jobs"]), "test_counts": ref["test_counts"],
        "comparison_counts": ref["comparisons"], "reference_registry_sha256": REFERENCE,
        "replay_registry_sha256": RUN_MATRIX, "replay_receipt_sha256": RUN_RECEIPT,
        "changed_fresh_sha256_by_record": changes, "swiss": swiss,
        "group_intervals": intervals, "region_06_A1_minus_A0": crop,
        "half_budget_texture_minus_geometry": screen,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=HERE.parents[1], help="Repository root")
    cli.add_argument("--from-run", type=Path, help="Export from the completed private run to stdout")
    args = cli.parse_args()
    ref, prior = baseline(args.root)
    if args.from_run:
        changes = from_run(args.from_run, ref, prior)
    else:
        saved = read(HERE / "summary.json")
        changes = saved["changed_fresh_sha256_by_record"]
    product = results(args.root, ref, prior, changes)
    if args.from_run:
        print(json.dumps(product, indent=2, sort_keys=True, allow_nan=False))
    else:
        require(product == saved, "Report differs from replay evidence")
        print("Verified the 180-entry registry and published aggregate scores and intervals.")


if __name__ == "__main__":
    main()
