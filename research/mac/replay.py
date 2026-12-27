"""Reconcile the retained Mac development run and exercise three pilot protocols."""

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys

FULL = Path("results/full/mac_cpu_run_100pct_seed20261014")
FEATURES = FULL / "features_real"
LABELS = FULL / "labels_real"
PUBLIC = Path("results/stage8/pilot_v3/predictions.csv")
SUMMARY = Path("reports/stage6_8_pilot_v3_summary.json")
PINS = Path("reports/p3/reproduction.source.json")
BASE = Path("build/mac-audit")
KEY = ("region", "filename", "radius_m", "offset_k")


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load(path):
    return Path(path).read_text(encoding="utf-8")


def read(path):
    return json.loads(load(path))


def save(path, data):
    with path.open("x") as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
        stream.write("\n")


def rows(path):
    with path.open(newline="") as stream:
        yield from csv.DictReader(stream, strict=True)


def write_rows(path, records):
    with path.open("x", newline="") as stream:
        writer = csv.DictWriter(stream, list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def key(row):
    return tuple(row[k] for k in KEY)


def verify_inputs():
    check(
        sha(PINS) == "59e4cd7ddf5fd85698339c42260620b49ef6cdfa5694dc4fc3445d774b97f8cb",
        "Snapshot",
    )
    pins = read(PINS)
    for name, wanted in pins.items():
        check(sha(name) == wanted, name)
    manifest = FEATURES / "run_manifest.json"
    check(
        sha(manifest)
        == "3571ae0cf7b85362529fc118c668f5868439ca30a9fda05ca538a0e41b883fbf",
        "Mac source",
    )
    meta = read(manifest)
    for path, field in (
        (FEATURES / "features.csv", "features_csv_sha256"),
        (FEATURES / "embeddings.npz", "embeddings_npz_sha256"),
        (LABELS / "outcomes.csv", "outcomes_sha256"),
        (LABELS / "run_manifest.json", "outcome_manifest_sha256"),
    ):
        check(sha(path) == meta[field], path)
    for region, pair in meta["cache_identities"].items():
        cache = Path(f"datasets/cache/embeddings/region{region}_dinov2_vits14_224.npz")
        check(
            sha(cache) == pair["data"]
            and sha(cache.with_suffix(".meta.json")) == pair["metadata"],
            cache,
        )
    check(
        sha(PUBLIC) == read("configs/mac_cpu_execution_v1.json")["reference"]["sha256"],
        "Pilot key reference",
    )
    check(
        sha(SUMMARY)
        == "6083fa74e55625d2ab9c6b8f7ac670bef1968450da6ebb4fbb649a8e67478ca4",
        "Pilot summary",
    )
    check(
        sha("datasets/manifests/frame_agl.csv")
        == "a85f960816dfc9364dc427df6d30325c5b5be094d22751aa5a9811ff4f3ce3f5",
        "Height",
    )
    check(
        sha("datasets/manifests/frame_quality.csv")
        == "8219d41b76cb42933d6842d3c15915116316daa47eb5458528f7b53feedbb0e7",
        "Quality",
    )
    return meta


def ledger(meta, features):
    """Independently replay the priors and acceptance rule against the recorded poses."""
    import numpy as np
    from pyproj import Geod
    from integrity import validate_outcomes

    settings = read(LABELS / "run_manifest.json")["experiment"]
    poses = {
        (r["region_folder"], r["filename"]): (float(r["lon"]), float(r["lat"]))
        for r in rows(Path("datasets/manifests/manifest.csv"))
        if r["region_folder"] != "07"
    }
    expected = {
        (*frame, "prior", str(radius), str(k))
        for frame in poses
        for radius in (100, 300, 1000)
        for k in range(3)
    }
    records = list(rows(LABELS / "outcomes.csv"))
    identity = dict(
        config_sha256=sha("configs/matcher_stage4_frozen.yaml"),
        prereg_sha256=sha("configs/preregistration_v1.yaml"),
        accept_rule="patch_20",
    )
    check(
        len(poses) == 6744 and validate_outcomes(records, identity) == expected,
        "Full attempt grid",
    )
    outcomes = {key(row): row for row in records}
    geod, counts = Geod(ellps="WGS84"), Counter()
    max_error = max_centre = 0.0
    for feat in features:
        r = outcomes.pop(key(feat))
        lon, lat = poses[key(r)[:2]]
        radius = int(r["radius_m"])
        seed = "|".join((str(settings["offset_seed"]), *key(r))).encode()
        rng = np.random.default_rng(
            int.from_bytes(hashlib.sha256(seed).digest()[:8], "little")
        )
        east, north = rng.normal(0.0, radius / 2, size=2)
        x = lon + east / (111320 * np.cos(np.radians(lat)))
        y = lat + north / 110574
        check(
            (round(east, 3), round(north, 3))
            == (float(r["offset_east_m"]), float(r["offset_north_m"])),
            "Offset",
        )
        check(
            (x, y) == (float(feat["center_lon"]), float(feat["center_lat"])),
            "Feature centre",
        )
        check(
            (round(x, 8), round(y, 8))
            == (float(r["center_lon"]), float(r["center_lat"])),
            "Label centre",
        )
        dist = geod.inv(lon, lat, x, y)[2]
        max_centre = max(max_centre, abs(dist - float(r["truth_dist_to_center_m"])))
        check((dist <= radius) == bool(int(r["truth_within_radius"])), "Radius")
        check(
            r["n_window_tiles"] == feat["n_window_tiles"]
            and feat["variant"] == "prior",
            "Feature key",
        )
        check(feat["protocol_sha256"] == meta["protocol_sha256"], "Feature protocol")
        accepted = (
            bool(r["pred_lat"])
            and r["geo_verify_status"] == "patch_similarity"
            and r["used_homography"] == "1"
            and int(r["fine_inliers"]) >= 20
        )
        outcome = "rejected"
        if r["pred_lat"]:
            error = geod.inv(lon, lat, float(r["pred_lon"]), float(r["pred_lat"]))[2]
            recorded = float(r["geodesic_error_m"])
            max_error = max(max_error, abs(error - recorded))
            counts["predictions"] += 1
            counts["unrounded_boundary_changes"] += int(
                accepted and (error <= 100) != (recorded <= 100)
            )
            if accepted:
                outcome = (
                    "accepted_correct" if recorded <= 100 else "accepted_incorrect"
                )
        check(
            r["outcome_primary"] == outcome
            and int(feat["label"]) == (outcome == "accepted_correct"),
            "Decision",
        )
        counts[outcome] += 1
        counts["attempts"] += 1
    check(not outcomes and len(features) == 60696, "Incomplete feature coverage")
    check(max_centre <= 0.00051 and max_error <= 0.00051, "Distance rounding")
    save(
        BASE / "geometry.json",
        dict(
            scope="Retained development ledger against recorded poses and priors. Absolute reference accuracy remains unknown.",
            frames=len(poses),
            counts=dict(counts),
            max_recorded_error_rounding_m=max_error,
            max_centre_distance_rounding_m=max_centre,
            cache_pairs=len(meta["cache_identities"]),
        ),
    )


def subset(meta, features):
    import numpy as np
    from integrity import encoded_keys

    labels = {}
    for row in rows(PUBLIC):
        check(
            labels.setdefault(key(row), row["label"]) == row["label"],
            "Conflicting pilot labels",
        )
    frames = sorted({k[:2] for k in labels})
    idx = [i for i, r in enumerate(features) if key(r) in labels]
    pilot = [features[i] for i in idx]
    check(len(pilot) == len(labels) == 900 and len(frames) == 100, "Pilot grid")
    check(all(r["label"] == labels[key(r)] for r in pilot), "Public labels")
    folder = BASE / "features"
    folder.mkdir()
    write_rows(folder / "features.csv", pilot)
    with np.load(FEATURES / "embeddings.npz", allow_pickle=False) as emb:
        check(list(emb["attempt_keys"]) == encoded_keys(features), "Row order")
        np.savez_compressed(
            folder / "embeddings.npz",
            **{k: emb[k][idx] for k in ("near", "window", "attempt_keys")},
        )
    info = dict(
        scope="Mac feature subset for functional checks, distinct from the frozen GPU pilot",
        n_rows=len(pilot),
        parent_manifest_sha256=sha(FEATURES / "run_manifest.json"),
        protocol_sha256=meta["protocol_sha256"],
        public_reference_sha256=sha(PUBLIC),
        full_mac_grid=len(features),
        pilot_primary_disagreements=0,
        features_csv_sha256=sha(folder / "features.csv"),
        embeddings_npz_sha256=sha(folder / "embeddings.npz"),
    )
    save(folder / "run_manifest.json", info)
    half = [dict(region=r, filename=f) for r, f in frames[::2]]
    check(
        set(Counter(row["region"] for row in half).values()) == {5},
        "Half-frame balance",
    )
    write_rows(BASE / "half.csv", half)
    return info


def fit(version):
    import yaml

    proto = Path(f"configs/predictor_protocol_{version}.yaml")
    if version != "v3":
        settings = yaml.safe_load(load(proto))
        if version == "v4":
            settings["evaluation"]["headline_exclude_frames"] = str(BASE / "half.csv")
        else:
            del settings["evaluation"]["headline_exclude_frames"]
        proto = BASE / (version + ".yaml")
        proto.write_text(yaml.safe_dump(settings, sort_keys=False))
    with (BASE / (version + ".log")).open("x") as log:
        subprocess.run(
            [
                sys.executable,
                "-B",
                "scripts/predictor/evaluate_predictors.py",
                "--protocol",
                proto,
                "--features",
                BASE / "features",
                "--out",
                BASE / version,
                "--name",
                version,
                "--figures-dir",
                BASE / "art",
                "--reports-dir",
                BASE,
            ],
            check=True,
            stdout=log,
            stderr=subprocess.STDOUT,
        )


def metrics(records, reference):
    groups = defaultdict(list)
    for row in records:
        groups[row["fold"], row["model"]].append(row)
    targets = {(r["fold"], r["model"]): r for r in reference if r["variant"] == "raw"}
    check(groups.keys() == targets.keys(), "Missing fold or model")
    for group, data in groups.items():
        ref = targets[group]
        pairs = [(float(r["p_raw"]), int(r["label"])) for r in data]
        brier = sum((p - y) ** 2 for p, y in pairs) / len(data)
        check(
            int(ref["n"]) == len(data) and abs(float(ref["brier"]) - brier) < 1e-12,
            "Raw Brier",
        )
        hits, misses = ([p for p, y in pairs if y == value] for value in (1, 0))
        if hits and misses:
            auc = sum((a > b) + 0.5 * (a == b) for a in hits for b in misses) / (
                len(hits) * len(misses)
            )
            check(abs(float(ref["auroc"]) - auc) < 1e-12, "Raw AUROC")
        else:
            check(not ref["auroc"], "Single-class AUROC")


def compare(info):
    historic = {(*key(r), r["model"]): r for r in rows(PUBLIC)}
    half = {(r["region"], r["filename"]) for r in rows(BASE / "half.csv")}
    results = {}
    for version in ("v3", "v4", "v5"):
        folder = BASE / version
        summary = read(BASE / (version + "_summary.json"))
        preds = list(rows(folder / "predictions.csv"))
        control = summary["leakage_control_auroc"]
        check(
            summary["features_manifest"] == info and len(summary["folds"]) == 7,
            "Input identity",
        )
        check(
            control["permutations"] == 20
            and control["pass"]
            and abs(control["macro_mean"] - 0.5) <= 0.05,
            "Permutation",
        )
        check(
            all(r["protocol_sha256"] == summary["protocol_sha256"] for r in preds),
            "Protocol identity",
        )
        unique = {(*key(r), r["model"]): r for r in preds}
        check(
            len(preds) == len(unique) == (5400 if version == "v5" else 3600),
            "Prediction coverage",
        )
        registered = {
            k: {
                field: v
                for field, v in unique[k].items()
                if field not in ("protocol_sha256", "in_headline")
            }
            for k in historic
        }
        check(len(registered) == 3600, "Registered models")
        if version == "v3":
            baseline, s3 = registered, summary
            check(
                all(historic[k]["label"] == r["label"] for k, r in baseline.items()),
                "Historical labels",
            )
            prior = read(SUMMARY)["models"]
            pins = read("configs/legacy_artifacts_v1.json")["feature_pairs"][0]
            results["historical_v3_comparison"] = dict(
                same_primary_labels=900,
                same_input_bytes=all(info[k] == v for k, v in pins.items()),
                same_prediction_bytes=sha(folder / "predictions.csv") == sha(PUBLIC),
                max_prediction_delta_by_model={
                    model: max(
                        abs(float(r["p_raw"]) - float(historic[k]["p_raw"]))
                        for k, r in baseline.items()
                        if k[-1] == model
                    )
                    for model in sorted({k[-1] for k in historic})
                },
                macro_brier_change={
                    m: summary["models"][m]["macro"]["brier"] - r["macro"]["brier"]
                    for m, r in prior.items()
                },
            )
        else:
            check(
                registered == baseline,
                "Protocol change affected registered predictions",
            )
        headline = preds
        if version == "v4":
            check(
                all(
                    ((r["region"], r["filename"]) in half)
                    == (r["in_headline"] == "False")
                    for r in preds
                ),
                "Half flags",
            )
            headline = [r for r in preds if r["in_headline"] == "True"]
            check(
                summary["headline_rows"] == 450 and len(headline) == 1800, "Half count"
            )
            metrics(preds, rows(folder / "metrics_per_fold_all_frames.csv"))
            for model, data in s3["models"].items():
                for name, value in data["macro"].items():
                    other = summary["sensitivity_all_frames"][model][name]
                    check(
                        value == other
                        or math.isclose(value, other, abs_tol=1e-12, rel_tol=0),
                        "All-frame sensitivity",
                    )
        if version == "v5":
            check(
                {k[-1] for k in unique.keys() - historic.keys()}
                == {"M4_flight_diag", "M5_dino_flight_diag"},
                "Diagnostics",
            )
        metrics(headline, rows(folder / "metrics_per_fold.csv"))
        results[version] = dict(
            distinct_predictions=len(preds),
            leakage_macro_auroc=control["macro_mean"],
            leakage_pass=True,
            raw_fold_n_brier_auc=True,
            headline_attempts=summary.get("headline_rows", 900),
            registered_prediction_rows=len(registered),
            same_registered_predictions_across_mac_protocols=True,
            prediction_sha256=sha(folder / "predictions.csv"),
        )
    results.update(
        source=info,
        scope="Development Mac pilot function checks only. These do not recover the missing historical GPU artifacts or their positions.",
    )
    save(BASE / "checks.json", results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "root", type=Path, help="Isolated, populated copy of the frozen project"
    )
    root = parser.parse_args().root.resolve(strict=True)
    check(root not in Path(__file__).resolve().parents, "Use a separate copy")
    os.chdir(root)
    check(BASE.resolve().is_relative_to(root), "Output escapes workspace")
    os.umask(0o077)
    BASE.mkdir(parents=True)
    for name in (
        "OMP_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "MKL_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
        "VECLIB_MAXIMUM_THREADS",
    ):
        os.environ[name] = "1"
    os.environ.update(
        MPLCONFIGDIR=str(BASE.resolve() / "mpl"),
        GIT_CEILING_DIRECTORIES=str(root.parent),
    )
    meta = verify_inputs()
    sys.path.insert(0, str(root / "scripts/localization"))
    features = list(rows(FEATURES / "features.csv"))
    ledger(meta, features)
    info = subset(meta, features)
    del features
    for version in ("v3", "v4", "v5"):
        fit(version)
    compare(info)
    print("Verified development ledger and Mac pilot controls in", BASE.resolve())


if __name__ == "__main__":
    main()
