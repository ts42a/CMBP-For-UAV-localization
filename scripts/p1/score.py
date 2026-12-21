"""Private Swiss P1 adjudication after all forecasts and all fixes have been sealed."""

import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timedelta
from fractions import Fraction
import hashlib
from io import StringIO
import json
import math
from pathlib import Path

from pyproj import Geod

from scripts.label_windowed import is_accepted
from scripts.p0_next.adjudication import contrast, possible_labels


ROOT = Path(__file__).resolve().parents[2]
P0 = "1cf658f72d1dc8e5c25e87f68b666c71c2ff116615f74577803282471aa1f4e7"
ATTEMPTS = "1b5c96719853666ab7a080a2a3a4c05ac4ed540e468b9d4b849ac0c587b7ec9e"
PHOTOS = "8515744d12ecca91e11d5fc448d62f43779a5e9e54390c39102cdf9945dd6e08"
SITES = {"yverdon": 25, "vufflens": 110}
DRAWS = {(r, k) for r in (100, 300, 1000) for k in range(3)}
N = sum(SITES.values()) * len(DRAWS)
GEOD = Geod(ellps="WGS84")
FORECAST = {"attempt", "baseline", "texture", "n_window_tiles"}
FIX = {
    "attempt",
    "geo_verify_status",
    "used_homography",
    "fine_inliers",
    "pred_lat",
    "pred_lon",
    "n_window_tiles",
    "n_candidates",
}
RECEIPT = {"sha256", "count", "p0_lock_sha256", "input_sha256", "completed_utc"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verified(path, expected):
    data = path.read_bytes()
    require(digest(data) == expected, f"Digest mismatch for {path.name}")
    return data


def decode(data):
    def unique(pairs):
        row = dict(pairs)
        require(len(row) == len(pairs), "Duplicate JSON key")
        return row

    def invalid(_):
        raise ValueError("Nonfinite JSON value")

    row = json.loads(data, object_pairs_hook=unique, parse_constant=invalid)
    require(type(row) is dict, "Expected a JSON object")
    return row


def number(x):
    return type(x) in (int, float) and math.isfinite(x)


def coordinates(lon, lat):
    require(
        number(lon) and number(lat) and -180 <= lon <= 180 and -90 <= lat <= 90,
        "Missing or invalid coordinates",
    )
    return lon, lat


def roster(photos, attempts):
    """Check the independent P0 inventory before reading the two result streams."""
    references = {}
    for row in photos:
        key, site = row["photo"], row["site"]
        require(key and key not in references and site in SITES, "Invalid photo")
        centre = coordinates(float(row["longitude"]), float(row["latitude"]))
        # P0 custody already added both allowances and applied the 5 m floor.
        u = float(row["uncertainty_m"])
        require(math.isfinite(u) and u >= 5, "Invalid sensitivity radius")
        references[key] = site, centre, u
    require(Counter(v[0] for v in references.values()) == SITES, "Wrong cohorts")

    plan, centres = {}, {}
    draws = defaultdict(set)
    for row in attempts:
        key, photo = row["attempt"], row["photo"]
        require(key and key not in plan and photo in references, "Invalid attempt")
        site, centres[key], u = references[photo]
        r, k = int(row["radius"]), int(row["draw"])
        plan[key] = site, photo, r, k, u
        draws[photo].add((r, k))
    require(
        len(plan) == N and all(draws[p] == DRAWS for p in references),
        "Incomplete draws",
    )
    return plan, centres


def inputs(root):
    p0 = decode(verified(root / "configs/p0_next_lock.json", P0))
    require(
        p0["forecast_support_labels"] == 0
        and p0["outcome_access"] is False
        and p0["attempts"] == N
        and p0["photos"] == SITES,
        "P0 terms differ",
    )
    implementation = (root / "configs/p1_execution.json").read_bytes()
    pin = decode(implementation)
    require(
        pin["p0_lock_sha256"] == P0
        and pin["attempts_sha256"] == ATTEMPTS
        and pin["photos_sha256"] == PHOTOS
        and pin["attempts"] == N
        and pin["sites"] == list(SITES)
        and type(pin["label_budget"]) is int
        and pin["label_budget"] == 0
        and pin["endpoint_m"] == 100
        and pin["accept_rule"] == "patch_20",
        "Wrong Swiss inputs",
    )
    verified(root / "build/p1/static/receipt.json", pin["map_receipt_sha256"])
    verified(root / "reports/p1/procedure.md", pin["procedure_sha256"])
    for name in ("scripts/p0_next/adjudication.py", "scripts/label_windowed.py"):
        verified(root / name, p0["software_sha256"][name])
    require("scripts/p1/score.py" in pin["code_sha256"], "Unpinned scorer")
    for name, sha in pin["code_sha256"].items():
        verified(root / name, sha)

    def inventory(name, sha):
        data = verified(root / "build/p0_next/custody" / name, sha)
        return csv.DictReader(StringIO(data.decode(), newline=""), strict=True)

    plan, centres = roster(
        inventory("photos.csv", PHOTOS), inventory("attempts.csv", ATTEMPTS)
    )
    return plan, centres, digest(implementation)


def instant(value):
    t = datetime.fromisoformat(value)
    require(t.utcoffset() == timedelta(0), "Expected UTC timestamp")
    return t


def results(folder, plan, implementation, forecasts_sha256, pinned_utc):
    """Bind both ledgers to the independently recorded pre-localization digest."""
    require(not (folder / "FAILED.json").exists(), "Execution failure invalidates pair")
    tables, receipts = {}, {}
    previous = instant(pinned_utc)
    for name, schema in (("forecasts", FORECAST), ("fixes", FIX)):
        start = decode((folder / (name + ".start.json")).read_bytes())
        require(
            start.keys() == {"started_utc", "input_sha256", "forecasts_sha256"}
            and start["input_sha256"] == implementation
            and start["forecasts_sha256"]
            == (forecasts_sha256 if name == "fixes" else None),
            f"Invalid {name} start record",
        )
        receipt = decode((folder / (name + ".json")).read_bytes())
        extra = {"forecasts_sha256"} if name == "fixes" else set()
        require(
            receipt.keys() == RECEIPT | extra
            and type(receipt["count"]) is int
            and receipt["count"] == len(plan) == N
            and receipt["p0_lock_sha256"] == P0
            and receipt["input_sha256"] == implementation
            and receipt.get("forecasts_sha256", receipt["sha256"]) == forecasts_sha256,
            f"Invalid {name} receipt",
        )
        completed = instant(receipt["completed_utc"])
        require(
            previous < instant(start["started_utc"]) < completed, "Invalid phase order"
        )
        previous = completed
        receipts[name + "_start"] = start
        receipts[name] = receipt
        data = verified(folder / (name + ".jsonl"), receipt["sha256"])
        table = {}
        for line in data.splitlines():
            row = decode(line)
            require(row.keys() == schema, f"Unexpected {name} fields")
            key = row["attempt"]
            require(
                type(key) is str and key in plan and key not in table,
                f"Duplicate or unknown ID in {name}",
            )
            table[key] = row
        require(table.keys() == plan.keys(), f"Incomplete {name}")
        tables[name] = table
    return tables["forecasts"], tables["fixes"], receipts


def adjudicate(centre, forecast, fix):
    a, p = forecast["baseline"], forecast["texture"]
    require(a == 0.5 and number(p) and 0 <= p <= 1, "Invalid probability")
    n = fix["n_window_tiles"]
    require(
        type(n) is int
        and n >= 0
        and type(forecast["n_window_tiles"]) is int
        and forecast["n_window_tiles"] == n
        and type(fix["n_candidates"]) is int
        and fix["n_candidates"] == min(20, n),
        "Inconsistent search windows",
    )
    status = fix["geo_verify_status"]
    used, inliers = fix["used_homography"], fix["fine_inliers"]
    require(
        type(used) is int
        and type(inliers) is int
        and 0 <= inliers <= 1024
        and status in ("patch_similarity", "tile_center_fallback", "empty_window")
        and (status == "empty_window") == (n == 0)
        and used == int(status == "patch_similarity")
        and (used or inliers == 0),
        "Invalid matcher output",
    )
    lon, lat = fix["pred_lon"], fix["pred_lat"]
    if n == 0:
        require(lon == lat == "", "Nonempty prediction for empty search")
        error = None
    else:
        _, _, error = GEOD.inv(*centre, *coordinates(lon, lat))
        require(math.isfinite(error) and error >= 0, "Invalid WGS84 distance")
    accepted = is_accepted("patch_20", fix)
    reason = None if accepted else ("below_20" if used else status)
    return (a, p), (accepted, error), reason


def summary(counts, bounds):
    lower, upper = bounds
    direction = (
        "texture" if lower > 0 else "comparator" if upper < 0 else "indeterminate"
    )
    rejected = {
        k: counts[k] for k in ("empty_window", "tile_center_fallback", "below_20")
    }
    return dict(
        photos=counts.total() // 9,
        attempts=counts.total(),
        accepted=counts.total() - sum(rejected.values()),
        rejections=sum(rejected.values()),
        rejection_reasons=rejected,
        ambiguous=counts["ambiguous"],
        accepted_correct=counts["accepted_correct"],
        accepted_incorrect=counts["accepted_incorrect"],
        software_failures=0,  # Missing outputs and execution errors abort the entire run.
        comparator_brier=0.25,
        texture_brier_range=[float(Fraction(1, 4) - x) for x in (upper, lower)],
        contrast_range=list(map(float, bounds)),
        point_contrast=None if counts["ambiguous"] else float(lower),
        direction=direction,
    )


def analysis(plan, predictions, fixes, details, multiplier):
    frozen = contrast(plan, predictions, fixes, sensitivity=multiplier)
    counts = {site: Counter() for site in SITES}
    photos = {site: defaultdict(list) for site in SITES}
    for key, (site, photo, _, _, u) in plan.items():
        labels = possible_labels(*fixes[key], multiplier * u)
        reason = details[key]["rejection"]
        if reason is None:
            reason = {
                (0,): "accepted_incorrect",
                (1,): "accepted_correct",
                (0, 1): "ambiguous",
            }[labels]
        counts[site][reason] += 1
        details[key]["primary_labels" if multiplier == 1 else "sensitivity_labels"] = (
            labels
        )
        # Use identical labels for both predictions. Exact arithmetic on the input
        # floats avoids deciding the direction from roundoff at the zero boundary.
        a, p = map(Fraction, predictions[key])
        diffs = [(a - y) ** 2 - (p - y) ** 2 for y in labels]
        photos[site][photo].append((min(diffs), max(diffs)))

    def means(rows):
        return tuple(sum(column) / len(column) for column in zip(*rows, strict=True))

    bounds = {
        site: means(means(rows) for rows in images.values())
        for site, images in photos.items()
    }
    sites = {s: summary(counts[s], bounds[s]) for s in SITES}
    pair = summary(sum(counts.values(), Counter()), means(bounds.values()))
    for site, row in sites.items():
        check = frozen[site]
        require(
            row["photos"] == check["frames"]
            and row["rejections"] == check["rejections"]
            and row["ambiguous"] == check["ambiguous"],
            "Count mismatch against frozen adjudicator",
        )
        compare(row["contrast_range"], (check["lower"], check["upper"]))
    compare(pair["contrast_range"], frozen["equal_site_range"])
    return dict(
        radius_multiplier=multiplier,
        radius_range_m=[
            multiplier * f(v[4] for v in plan.values()) for f in (min, max)
        ],
        sites=sites,
        equal_site=pair,
        leave_one_site_out={
            omit: dict(
                retained=keep,
                contrast_range=sites[keep]["contrast_range"],
                direction=sites[keep]["direction"],
            )
            for omit in SITES
            for keep in SITES
            if keep != omit
        },
    )


def compare(bounds, expected):
    require(
        all(
            math.isclose(x, y, rel_tol=0, abs_tol=1e-13)
            for x, y in zip(bounds, expected, strict=True)
        ),
        "Contrast mismatch against frozen adjudicator",
    )


def evaluate(plan, centres, forecasts, locations):
    require(
        plan.keys() == centres.keys() == forecasts.keys() == locations.keys(),
        "Incomplete inputs",
    )
    predictions, fixes, details = {}, {}, {}
    for key in plan:
        predictions[key], fixes[key], reason = adjudicate(
            centres[key], forecasts[key], locations[key]
        )
        accepted, distance = fixes[key]
        details[key] = dict(
            attempt=key,
            accepted=accepted,
            rejection=reason,
            distance_m=distance,
            uncertainty_m=plan[key][4],
        )
    return dict(
        primary=analysis(plan, predictions, fixes, details, 1),
        sensitivity=analysis(plan, predictions, fixes, details, 2),
    ), details


def store(path, data):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.exists():
        require(path.read_bytes() == data, "Refusing to replace " + path.name)
    else:
        with path.open("xb") as f:
            f.write(data)


def run(root, forecasts_sha256):
    plan, centres, implementation = inputs(root)
    folder = root / "build/p1"
    pin = decode(verified(root / "configs/p1_execution.json", implementation))
    forecasts, locations, receipts = results(
        folder / "run", plan, implementation, forecasts_sha256, pin["pinned_utc"]
    )
    report, details = evaluate(plan, centres, forecasts, locations)
    ledger = "".join(
        json.dumps(row, allow_nan=False, sort_keys=True) + "\n"
        for row in details.values()
    ).encode()
    report.update(
        receipts=receipts,
        private_ledger_sha256=digest(ledger),
        forecast_support_labels=0,
        endpoint_m=100,
        accept_rule="patch_20",
        distance="WGS84",
    )
    store(folder / "evaluation/adjudication.jsonl", ledger)
    public = (
        json.dumps(report, allow_nan=False, sort_keys=True, indent=2) + "\n"
    ).encode()
    store(root / "reports/p1/evaluation.json", public)
    return digest(public)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--forecasts-sha256", required=True, help="Digest recorded before fixing"
    )
    print(
        "Verified Swiss evaluation SHA-256",
        run(ROOT, parser.parse_args().forecasts_sha256),
    )


if __name__ == "__main__":
    main()
