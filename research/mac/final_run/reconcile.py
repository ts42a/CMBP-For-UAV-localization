"""Verify development predictions against fresh labels, pilot exclusions and Brier scores.

--check exercises the identical checks on the archived quarantine with no receipt.
--verify reads only new outputs and prepared dependencies, then publishes a receipt.
Exact agreement with old predictions is a separate test performed by refit.py.
"""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

os.umask(0o077)
F = Path(__file__).resolve().parent
D = F / "development"
REFERENCE = F / "reference"
CHECKER = REFERENCE / "scripts/p0/diagnostic_check.py"


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def reconcile(check):
    require(sha(CHECKER) == "47243ada3c08b9a79e469a1b6ed98329dc41cc62438d0e17475cc2a1e4a9feeb",
            "Unexpected historical checker")
    sys.path.insert(0, str(REFERENCE))
    import scripts.p0.diagnostic_check as dc
    require(Path(dc.__file__).resolve() == CHECKER, "Unexpected checker import")
    if check:
        p0 = F.parents[2] / "build/p0"
        features = p0 / "quarantine"
        v4 = features / "predictions"
        context = p0 / "diagnostics/quarantine"
        v5 = context / "predictors"
        report = context / dc.SUMMARY
    else:
        features = D / "features_real"
        v4 = D / "v4/predictors"
        context = D / "fit_source"
        v5 = D / "v5/predictors"
        report = D / "v5" / dc.SUMMARY
    # Materialize the layout required by the archived routine. No symlinks or writes
    # to archived directories. The original checker reads paths relative to OUT and BASE.
    src = {
        "quarantine/features.csv": features / "features.csv",
        "diagnostics/quarantine/" + dc.PILOT: context / dc.PILOT,
        "diagnostics/quarantine/configs/splits_v1.json": context / "configs/splits_v1.json",
        "quality.csv": context / "datasets/manifests/frame_quality.csv",
        "summary.json": report,
        "protocol.yaml": context / "configs/predictor_protocol_v5.yaml",
    }
    for dest, folder, masks in (("quarantine/predictions/", v4, dc.MASKS[:2]),
                                ("diagnostics/quarantine/predictors/", v5, dc.MASKS)):
        src[dest + "predictions.csv"] = folder / "predictions.csv"
        for mask in masks:
            name = f"metrics_per_fold{mask}.csv"
            src[dest + name] = folder / name

    with TemporaryDirectory(prefix=".reconcile-", dir=F) as staging:
        stage = Path(staging)
        hashes = {}
        for rel, path in src.items():
            require(path.resolve() == path and path.is_file(), f"Invalid source {path}")
            dst = stage / rel
            dst.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(path, dst)
            hashes[rel] = sha(dst)
        for rel, expected in {
            "protocol.yaml": "e0a9132f8f58204148fc59aa64b295268d280ee4d7001ebf6943f7c443a2fb97",
            "quality.csv": "a8eca7a9c929d0ef95e8f11842c912e48dc3ed4f4440fe3c9a9dcfed923fbe99",
            "diagnostics/quarantine/configs/splits_v1.json": "b46407a738e649ed994c4fe6382110d065282f8ecc882ffddd4fad35875553b7",
            "diagnostics/quarantine/" + dc.PILOT: "381eeb513d3ba5ee3b014cfab869217bbc42f00087382d35147615cb45329dcc",
        }.items():
            require(hashes[rel] == expected, f"Changed input {rel}")

        summary = json.loads((stage / "summary.json").read_text())
        require(summary["protocol_sha256"] == hashes["protocol.yaml"], "Wrong v5 protocol")
        require((summary["n_rows"], summary["headline_rows"],
                 summary["sensitivity_quality_excluded"]["rows"]) == (59868, 58995, 58995),
                "Wrong evaluation populations")
        flagged = {r["filename"] for r in dc.read(stage / "quality.csv") if r["flagged"] == "1"}
        dc.OUT = stage
        dc.BASE = stage / "diagnostics"
        dc.reconcile_predictions("quarantine", flagged, hashes["protocol.yaml"], summary)
        for rel, path in src.items():
            require(sha(path) == hashes[rel], f"Source changed during reconciliation: {rel}")
    return dict(status="verified", checked_utc=datetime.now(timezone.utc).isoformat(),
                scope="Development label, fold, pilot mask, shared v4/v5 predictions, Brier and macro consistency",
                attempts=summary["n_rows"], headline_attempts=summary["headline_rows"],
                flagged_frames=len(flagged), v4_rows=4 * summary["n_rows"], v5_rows=6 * summary["n_rows"],
                checker_sha256=sha(CHECKER), input_sha256={str(src[k].relative_to(F.parents[2])): v
                                                         for k, v in hashes.items()})


if __name__ == "__main__":
    if sys.argv[1:] not in (["--check"], ["--verify"]):
        raise SystemExit("Use --check or --verify")
    check = sys.argv[1] == "--check"
    result = reconcile(check)
    if not check:
        target = D / "reconciliation.json"
        tmp = target.with_suffix(".partial")
        tmp.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
        os.replace(tmp, target)
    print("Archived" if check else "Fresh", "development reconciliation passed",
          result["v4_rows"], result["v5_rows"], result["headline_attempts"])
