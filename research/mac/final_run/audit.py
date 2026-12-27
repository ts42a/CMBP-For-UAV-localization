"""Check the Mac development release offline, optionally against the private run."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REPLAY = ROOT / "research/replay"
WORKFLOW = "e06ea6edbc0dc6f8ddf4fee525d04246a6c2d7e03cc59077715a37fbf1932c83"
QUARANTINE = "build/p0/quarantine/"
ARCHIVE = {"v4": QUARANTINE + "predictions/", "v5": "build/p0/diagnostics/quarantine/predictors/"}
HEADLINE = "metrics_per_fold.csv"
ALL = "metrics_per_fold_all_frames.csv"
QUALITY = "metrics_per_fold_quality_excluded.csv"
PRED = "predictions.csv"


def check(ok, label):
    if not ok:
        raise ValueError(label)


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream, strict=True))


def from_run(run):
    """Extract only counts, times, receipts and hashes from the pinned run."""
    dev = run / "development"
    check(sha(run / "workflow.json") == WORKFLOW, "Unexpected workflow")
    w = read(run / "workflow.json")
    for name, digest in {**w["pins"], **w["receipts"]}.items():
        check(sha(run / name) == digest, name)
        if name.endswith(".py"):
            check(sha(HERE / name) == digest, name)
    check(w["pins"]["benchmark/acceptance.json"] == read(HERE / "benchmark.json")["receipt_sha256"],
          "Benchmark")
    c = read(dev / "comparison.json")
    r = read(dev / "reconciliation.json")
    for base, hashes in [(dev, c["generated_sha256"]), (run.parents[2], r["input_sha256"])]:
        for name, digest in hashes.items():
            check(sha(base / name) == digest, name)
    check(sha(dev / "mismatches.csv") == c["mismatch_file_sha256"] and not rows(dev / "mismatches.csv"),
          "Changed attempts")
    check(w["analysis_matches"] and r["status"] == "verified" and c["result"] == "agreement"
          and c["fresh_outcomes"] == c["retained_outcomes"] and c["prior_mismatches"] == 0
          and c["keys_checked"] == c["identities_checked"] == c["prior_centers_verified"] == r["attempts"],
          "Incomplete development comparison")
    tables = {}
    for v, report in [("v4", "quarantine_summary.json"), ("v5", "rq12_v5_summary.json")]:
        fit = read(dev / v / "comparison.json")
        folder = dev / v / "predictors"
        check(fit["all_table_values_match"] and sha(folder / "run_manifest.json") == fit["manifest_sha256"]
              and sha(dev / v / "reports" / report) == fit["summary_sha256"]
              and fit["development_comparison_sha256"] == sha(dev / "comparison.json"), v)
        tables[v] = {}
        for name, table in fit["tables"].items():
            check(table["byte_identical"] and sha(folder / name) == table["sha256"], name)
            tables[v][name] = {k: table[k] for k in ("rows", "sha256")}
        check(tables[v][PRED]["rows"] == r[v + "_rows"], v)
    return {
        "workflow_sha256": WORKFLOW, "run_id": run.name, "source_commit": read(run / "reference.json")["main"],
        "started_utc": w["started_utc"], "completed_utc": w["completed_utc"], "status": w["status"],
        "receipts_sha256": w["receipts"], "replay_receipt_sha256": read(run / "status.json")["receipt_sha256"],
        "all": {"attempts": r["attempts"], **c["fresh_outcomes"]},
        "scored": {"attempts": r["headline_attempts"], **c["fresh_headline_outcomes"]},
        "changed_attempts": c["changed_attempts"], "changed_scored_attempts": c["changed_headline_attempts"],
        "prior_centers_verified": c["prior_centers_verified"], "flagged_frames": r["flagged_frames"],
        "fresh_outcomes_sha256": c["generated_sha256"]["labels_real/outcomes.csv"],
        "retained_outcomes_sha256": c["retained_sha256"]["outcomes.csv"],
        "features_sha256": c["generated_sha256"]["features_real/features.csv"],
        "embeddings_sha256": c["generated_sha256"]["features_real/embeddings.npz"], "tables": tables,
    }


def verify(summary, replay):
    check(summary["workflow_sha256"] == WORKFLOW and summary["status"] == "matched"
          and summary["source_commit"] == replay["source_commit"]
          and summary["replay_receipt_sha256"] == replay["replay_receipt_sha256"], "Wrong study")
    check(summary["changed_attempts"] == summary["changed_scored_attempts"] == summary["flagged_frames"] == 0
          and summary["prior_centers_verified"] == 59868, "Development disagreement")
    registry = ROOT / "reports/p3/reproduction.csv"
    check(sha(registry) == replay["reference_registry_sha256"], "Reference registry")
    pinned = {r["project_file"]: r["archived_sha256"] for r in rows(registry)
              if r["agreement"] == "byte-identical"}
    for name, key in [("outcomes.csv", "retained_outcomes"), ("features.csv", "features"),
                      ("embeddings.npz", "embeddings")]:
        check(pinned[QUARANTINE + name] == summary[key + "_sha256"], name)
    path = "reports/p3/cohorts.csv"
    check(sha(ROOT / path) == pinned[path], path)
    cohorts = {r["cohort"]: r for r in rows(ROOT / path) if r["region"] == "all"}
    for scope, cohort in [("all", "quarantine_full"), ("scored", "quarantine")]:
        reference = cohorts[cohort]
        check(summary[scope] == {k: int(reference[k.replace("incorrect", "wrong")])
                                 for k in ("attempts", "accepted_correct", "accepted_incorrect", "rejected")}, scope)
        check(summary[scope]["attempts"] == 9 * int(reference["frames"]), cohort)
    metrics = {}
    for version, prefix in ARCHIVE.items():
        tables = summary["tables"][version]
        check(set(tables) == {HEADLINE, ALL, PRED} | ({QUALITY} if version == "v5" else set()), version)
        for name, item in tables.items():
            check(item["sha256"] == pinned[prefix + name], version + "/" + name)
            if name == PRED:
                check(item["rows"] == summary["all"]["attempts"] * (4 if version == "v4" else 6), version)
                continue
            file = HERE / version / (HEADLINE if name == QUALITY else name)
            check(sha(file) == item["sha256"] and len(rows(file)) == item["rows"], file)
            metrics[version, name] = {(r["fold"], r["model"], r["variant"]): r for r in rows(file)}
    for name, scope in [(HEADLINE, "scored"), (ALL, "all")]:
        v4, v5 = metrics["v4", name], metrics["v5", name]
        check(all(v5[key] == row for key, row in v4.items()), "Shared v4/v5 metrics")
        n = correct = 0
        for group, ref in replay["group_intervals"].items():
            row = v5[group, "M1_texture", "cal_v2_fe"]
            n += int(row["n"])
            correct += round(float(row["prevalence"]) * int(row["n"]))
            if name == HEADLINE:
                check(int(row["n"]) == ref["attempts"] and abs(float(row["brier"]) - ref["brier"]) < 1e-9
                      and abs(float(row["prevalence"]) - ref["observed"]) < 1e-9, group)
        check((n, correct) == (summary[scope]["attempts"], summary[scope]["accepted_correct"]), scope)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, help="Also rehash private outputs in the original run directory")
    run = parser.parse_args().run
    expected = {"README.md", "audit.py", "benchmark.json", "completion.json", "development/fresh.py",
                "benchmark_launch.py", "launch.py", "reconcile.py", "refit.py", "replay.py", "stage.py",
                "workflow.py"} | {v + "/" + name for v in ARCHIVE for name in (HEADLINE, ALL)}
    for line in (HERE / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split("  ")
        expected.remove(name)
        check(sha(HERE / name) == digest, name)
    check(not expected, "Incomplete release manifest")
    subprocess.run([sys.executable, "-B", REPLAY / "audit.py"], check=True)
    summary = read(HERE / "completion.json")
    verify(summary, read(REPLAY / "summary.json"))
    print("Verified aggregate counts, five metric tables and recorded hashes of two prediction tables.")
    if run:
        check(from_run(run.resolve()) == summary, "Private output differs from the release")
        print("Verified private development receipts and output hashes.")
