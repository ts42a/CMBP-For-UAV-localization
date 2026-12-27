"""Emit only aggregate results after rechecking the Mac benchmark and verifier outputs."""

import argparse
import json
import os
from pathlib import Path
import re
import sys

from replay import BASE, LABELS, PINS, check, key, read, rows, sha, verify_inputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Isolated copy used by replay.py")
    root = parser.parse_args().root.resolve(strict=True)
    check(root not in Path(__file__).resolve().parents, "Use a separate copy")
    os.chdir(root)
    verify_inputs()
    sys.path.insert(0, str(root / "scripts/protocol"))
    from mac_cpu_gate import check as verify_benchmark

    directory = root / "build/validation"
    benchmark = verify_benchmark(directory)
    check(benchmark["pass"], benchmark.get("blocker", "Benchmark failed"))
    archived = {key(r): r for r in rows(LABELS / "outcomes.csv")}
    for run in ("first", "repeat"):
        for row in rows(directory / run / "outcomes.csv"):
            ref = archived[key(row)]
            # Old priors were rounded before writing. Compare all other scientific fields.
            for field in set(ref) - {
                "center_lat",
                "center_lon",
                "frame_cpu_s",
                "frame_setup_s",
                "runtime_s",
            }:
                check(
                    row[field] == ref[field], "Mismatch against retained Mac " + field
                )
            for field in ("center_lat", "center_lon"):
                check(
                    round(float(row[field]), 8) == float(ref[field]),
                    "Rounded Mac prior",
                )
    verifier = read("build/verify/last_verify.json")
    statuses = {r["check"]: r["status"] for r in verifier["results"]}
    check(
        len(statuses) == 10 and set(statuses.values()) <= {"PASS", "SKIP"},
        "Incomplete verifier log or failure",
    )
    scratch = Path(verifier["scratch"]).resolve()
    check(scratch.is_relative_to(root / "build/verify"), "Verifier path")
    suite = (scratch / "contracts.log").read_text()
    match = re.search(r"^Ran (\d+) tests in [\d.]+s\s+OK\s*\Z", suite, re.MULTILINE)
    check(match and int(match[1]) == 631, "Unexpected test count, skip or failure")
    fields = (
        "attempts_per_run",
        "independent_runs",
        "primary_label_disagreements",
        "repeat_outcome_disagreements",
        "both_accepted",
        "repeat_positions_within_5m",
        "repeat_position_max_difference_m",
        "threads",
    )
    receipt = {
        "source_manifest_sha256": sha(PINS),
        "source_files_verified": len(read(PINS)),
        "original_verifier": statuses,
        "original_checks_complete": all(s == "PASS" for s in statuses.values()),
        "tests_passed": int(match[1]),
        "tests_skipped": 0,
        "fresh_mac_benchmark": {k: benchmark[k] for k in fields},
        "retained_mac_scientific_field_disagreements": 0,
        "historical_gpu_position_agreement": "unknown",
        "aggregate_sha256": {
            name: sha(BASE / name) for name in ("checks.json", "geometry.json")
        },
    }
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
