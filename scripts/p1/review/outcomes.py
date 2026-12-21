"""Read-only verification of a completed Swiss score. Never run on a partial study."""

from collections import Counter
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import re
import sys

import numpy as np
from pyproj import Transformer

from . import check_gate as gate

PIN = "895f4bc1a4a07ec9ec726531d5d114b9053770d2002eefa765f2e75e7c5ba968"
FORECAST = "af11b7fa85b4a9ff3e1e5a05d0066fc40c58a1dd690d763021576536ce60e610"
REVIEW = "65d508968ddf808443afc6979f54a5ecee688e270bed0ca38b99e9b24f2a2b9f"
REASONS = ("empty_window", "tile_center_fallback", "below_20")
LABELS = {(0,): "accepted_incorrect", (1,): "accepted_correct", (0, 1): "ambiguous"}
DISTANCE_ATOL_M = 1e-5


def inverse(lon1, lat1, lon2, lat2):
    """Vincenty inverse on WGS84. Fail on nonconvergence, including antipodal inputs."""
    for v, limit in ((lat1, 90), (lat2, 90), (lon1, 180), (lon2, 180)):
        assert type(v) in (int, float) and -limit <= v <= limit
    a, f = 6378137.0, 1 / 298.257223563
    b = a * (1 - f)
    u, v = (math.atan((1 - f) * math.tan(math.radians(t))) for t in (lat1, lat2))
    su, cu, sv, cv = math.sin(u), math.cos(u), math.sin(v), math.cos(v)
    L = math.radians(math.remainder(lon2 - lon1, 360))
    if lat1 == lat2 and L == 0:
        return 0.0, 0
    lam = L
    for iteration in range(1, 61):
        sl, cl = math.sin(lam), math.cos(lam)
        ss = math.hypot(cv * sl, cu * sv - su * cv * cl)
        cs = su * sv + cu * cv * cl
        if ss == 0:
            if cs > 0:  # Reduced latitudes can coincide after rounding.
                return 0.0, iteration
            raise ArithmeticError("Indeterminate antipodal geodesic")
        arc = math.atan2(ss, cs)
        sin_az = cu * cv * sl / ss
        cos2 = max(0.0, 1 - sin_az**2)
        mid = cs - 2 * su * sv / cos2 if cos2 else 0.0
        C = (f / 16) * cos2 * (4 + f * (4 - 3 * cos2))
        update = L + (1 - C) * f * sin_az * (
            arc + C * ss * (mid + C * cs * (2 * mid**2 - 1))
        )
        if abs(update - lam) <= 2e-16:
            break
        lam = update
    else:
        raise ArithmeticError("WGS84 series did not converge")
    q = cos2 * (a * a - b * b) / (b * b)
    A = 1 + q / 16384 * (4096 + q * (-768 + q * (320 - 175 * q)))
    B = q / 1024 * (256 + q * (-128 + q * (74 - 47 * q)))
    delta = (
        B
        * ss
        * (
            mid
            + B
            / 4
            * (
                cs * (2 * mid * mid - 1)
                - B / 6 * mid * (4 * ss * ss - 3) * (4 * mid * mid - 3)
            )
        )
    )
    distance = b * A * (arc - delta)
    assert math.isfinite(distance) and distance >= 0
    return distance, iteration


def sensitivity(row):
    if row["site"] == "yverdon":
        cols = (
            "marker_max_m",
            "leave_one_out_shift_m",
            "surface_shift_m",
            "ppk_error_m",
            "ref_error_m",
        )
        extra = 0.02
    else:
        assert row["site"] == "vufflens"
        cols = (
            "pose_stress_m",
            "independent_lens_gap_m",
            "surface_gap_m",
            "ppk_residual_m",
            "lever_residual_m",
        )
        extra = max(float(row["marker_max_m"]), float(row["marker_dem_max_m"]))
    pieces = [float(row[k]) for k in cols] + [extra]
    assert all(math.isfinite(x) and x >= 0 for x in pieces)
    radius = math.fsum(pieces)
    assert abs(radius - float(row["uncertainty_m"])) < 1e-12
    return max(5.0, radius + 1.5)


def references(photos, draws, surveys):
    """Check the survey joins and allowances independently of the custody implementation."""
    transform = Transformer.from_crs(2056, 4326, always_xy=True)
    sources = gate.keyed(surveys, "sha256", len(photos))
    assert {v["source_sha256"] for v in photos.values()} == sources.keys()
    refs = {}
    for key, photo in photos.items():
        row = sources[photo["source_sha256"]]
        assert (
            row["site"] == photo["site"]
            and row["eligible"] == "1"
            and not row["exclusions"]
        )
        assert row["flight"] == {"yverdon": "0045", "vufflens": "ign6"}[row["site"]]
        lon, lat = transform.transform(
            float(row["easting_m"]), float(row["northing_m"]), errcheck=True
        )
        assert (lon, lat) == (float(photo["longitude"]), float(photo["latitude"]))
        u = sensitivity(row)
        assert abs(float(photo["uncertainty_m"]) - u) < 1e-12
        refs[key] = (lon, lat, float(photo["uncertainty_m"]))
    for d in draws.values():
        name = d["photo"]
        lon, lat, _ = refs[name]
        row = sources[photos[name]["source_sha256"]]
        seed = "|".join(
            (
                "20260927",
                row["flight"],
                Path(row["member"]).name,
                d["radius"],
                d["draw"],
            )
        )
        entropy = int.from_bytes(hashlib.sha256(seed.encode()).digest()[:8], "little")
        east, north = np.random.default_rng(entropy).standard_normal(2) * (
            int(d["radius"]) / 2
        )
        assert abs(float(d["latitude"]) - (lat + north / 110574)) < 1e-12
        assert (
            abs(
                float(d["longitude"])
                - (lon + east / (111320 * math.cos(math.radians(lat))))
            )
            < 1e-12
        )
    return refs


def attempt(fix, prediction, ref):
    assert set(fix) == {
        "attempt",
        "n_candidates",
        "n_window_tiles",
        "pred_lat",
        "pred_lon",
        "geo_verify_status",
        "used_homography",
        "fine_inliers",
    }
    assert set(prediction) == {"attempt", "baseline", "texture", "n_window_tiles"}
    assert fix["attempt"] == prediction["attempt"]
    p = prediction["texture"]
    assert prediction["baseline"] == 0.5 and type(p) is float and 0 <= p <= 1
    n = prediction["n_window_tiles"]
    assert type(n) is int and n >= 0
    for k in ("n_candidates", "n_window_tiles", "fine_inliers", "used_homography"):
        assert type(fix[k]) is int
    assert fix["n_window_tiles"] == n and fix["n_candidates"] == min(n, 20)
    status = fix["geo_verify_status"]
    fitted = fix["used_homography"]
    matches = fix["fine_inliers"]
    lon, lat = fix["pred_lon"], fix["pred_lat"]
    if n == 0:
        assert fitted == matches == 0 and status == "empty_window" and lon == lat == ""
        return status, None, 0
    distance, steps = inverse(ref[0], ref[1], lon, lat)
    if status == "tile_center_fallback":
        assert fitted == matches == 0
        return status, distance, steps
    assert status == "patch_similarity" and fitted == 1 and 0 <= matches <= 1024
    return (None if matches >= 20 else "below_20"), distance, steps


def labels(reason, distance, u):
    """The endpoint is inclusive at exactly 100 metres."""
    assert math.isfinite(u) and u >= 5
    if reason in REASONS:
        return (0,)
    assert (
        reason is None
        and distance is not None
        and math.isfinite(distance)
        and distance >= 0
    )
    return tuple(sorted({int(distance - u <= 100), int(distance + u <= 100)}))


def bounds(p, ys):
    """Difference of squares evaluated at one shared label at a time."""
    prob = Fraction(p)
    half = Fraction(1, 2)
    choices = [(half - prob) * (half + prob - 2 * y) for y in ys]
    return min(choices), max(choices)


def aggregate(photos, draws, predictions, fixes, ledger, refs):
    assert (
        photos.keys() == refs.keys()
        and Counter(x["site"] for x in photos.values()) == gate.SITES
    )
    assert ledger.keys() == draws.keys() == fixes.keys() == predictions.keys()
    assert len(draws) == gate.N
    assert {(d["photo"], int(d["radius"]), int(d["draw"])) for d in draws.values()} == {
        (k, r, i) for k in refs for r in (100, 300, 1000) for i in range(3)
    }
    diagnostics = Counter()
    groups = {name: {s: [] for s in gate.SITES} for name in ("primary", "sensitivity")}
    for key, d in draws.items():
        photo = d["photo"]
        site = photos[photo]["site"]
        ref = refs[photo]
        fix, prediction, dec = fixes[key], predictions[key], ledger[key]
        assert set(dec) == {
            "attempt",
            "accepted",
            "distance_m",
            "rejection",
            "uncertainty_m",
            "primary_labels",
            "sensitivity_labels",
        }
        assert key == dec["attempt"] == fix["attempt"] == d["attempt"]
        reason, dist, iterations = attempt(fix, prediction, ref)
        assert dec["accepted"] is (reason is None) and dec["rejection"] == reason
        assert dec["uncertainty_m"] == ref[2]
        if dist is None:
            assert dec["distance_m"] is None
        else:
            diff = abs(dist - dec["distance_m"])
            assert diff < DISTANCE_ATOL_M
            diagnostics["distances"] += 1
            diagnostics["max_difference_m"] = max(diagnostics["max_difference_m"], diff)
            diagnostics["max_iterations"] = max(
                diagnostics["max_iterations"], iterations
            )
            if reason is None:
                margin = min(
                    abs(dist - cut)
                    for cut in [100 + mult * ref[2] for mult in [-2, -1, 1, 2]]
                )
                diagnostics["closest_boundary_m"] = min(
                    diagnostics.get("closest_boundary_m", math.inf), margin
                )
        for factor, (name, sites) in enumerate(groups.items(), 1):
            ys = labels(reason, dist, ref[2] * factor)
            assert list(ys) == dec[name + "_labels"]
            low, high = bounds(prediction["texture"], ys)
            sites[site].append((reason or LABELS[ys], low, high))
    return groups, dict(diagnostics)


def summarize(groups, sites):
    # Complete roster means each attempt in site s has weight 1/(9*n_s*#sites).
    c = Counter()
    lo = hi = Fraction(0)
    for site in sites:
        data = groups[site]
        weight = Fraction(1, len(sites) * 9 * gate.SITES[site])
        for category, a, b in data:
            c[category] += 1
            lo += weight * a
            hi += weight * b
    n = sum(gate.SITES[s] for s in sites)
    assert c.total() == 9 * n
    reasons = {k: c[k] for k in REASONS}
    rejected = sum(reasons.values())
    return dict(
        photos=n,
        attempts=9 * n,
        accepted=9 * n - rejected,
        rejections=rejected,
        rejection_reasons=reasons,
        ambiguous=c["ambiguous"],
        accepted_correct=c["accepted_correct"],
        accepted_incorrect=c["accepted_incorrect"],
        software_failures=0,
        comparator_brier=0.25,
        texture_brier_range=[float(Fraction(1, 4) - v) for v in (hi, lo)],
        contrast_range=[float(lo), float(hi)],
        point_contrast=float(lo) if not c["ambiguous"] else None,
        direction="indeterminate"
        if lo <= 0 <= hi
        else "texture"
        if lo > 0
        else "comparator",
    )


def expected(groups, refs):
    radii = [v[2] for v in refs.values()]
    out = {}
    for factor, (name, rows) in enumerate(groups.items(), 1):
        sites = {s: summarize(rows, [s]) for s in rows}
        omission = {}
        for keep in rows:
            (other,) = rows.keys() - {keep}
            omission[other] = dict(
                retained=keep,
                direction=sites[keep]["direction"],
                contrast_range=sites[keep]["contrast_range"],
            )
        out[name] = dict(
            sites=sites,
            equal_site=summarize(rows, list(rows)),
            leave_one_site_out=omission,
            radius_multiplier=factor,
            radius_range_m=[factor * min(radii), factor * max(radii)],
        )
    return out


def chronology(plan, qa, archived, receipts):
    assert archived["fixes_started"] is False
    for k in ("forecasts", "forecasts_start"):
        assert qa[k] == archived[k] == receipts[k]
    times = list(
        map(
            gate.timestamp,
            [
                plan["pinned_utc"],
                receipts["forecasts_start"]["started_utc"],
                receipts["forecasts"]["completed_utc"],
                archived["verified_utc"],
                qa["verified_utc"],
                receipts["fixes_start"]["started_utc"],
                receipts["fixes"]["completed_utc"],
                gate.now(),
            ],
        )
    )
    assert all(a < b for a, b in zip(times, times[1:]))
    return dict(
        forecast_seconds=(times[2] - times[1]).total_seconds(),
        gap_to_matching_seconds=(times[5] - times[4]).total_seconds(),
        matching_seconds=(times[6] - times[5]).total_seconds(),
    )


def verify(fixes_digest, score_digest):
    # Require an authenticated completed report before opening any matching records.
    report = gate.load(gate.ROOT / "reports/p1/evaluation.json", score_digest)
    assert report["receipts"]["fixes"]["count"] == gate.N
    assert report["receipts"]["fixes"]["sha256"] == fixes_digest
    assert not (gate.RUN / "FAILED.json").exists()
    plan, _, photos, draws = gate.inputs(PIN)
    assert plan["matcher_workers"] == 5 and plan["threads_per_matcher"] == 2
    qa = gate.load(gate.ROOT / "build/p1/qa/forecast-verified.json", REVIEW)
    assert qa["scripts"] == {
        k: gate.sha(gate.HERE / k) for k in ("check_gate.py", "scalar.py")
    }
    assert qa["counts"] == {k: 9 * n for k, n in gate.SITES.items()}
    archive = gate.load(gate.ROOT / "reports/p1/forecast_receipt.json")
    receipts = {}
    receipts["forecasts_start"], receipts["forecasts"], predictions = gate.phase(
        "forecasts", FORECAST, PIN, None, draws
    )
    receipts["fixes_start"], receipts["fixes"], fixes = gate.phase(
        "fixes", fixes_digest, PIN, FORECAST, draws
    )
    elapsed = chronology(plan, qa, archive, receipts)
    private = gate.ROOT / "build/p1/evaluation/adjudication.jsonl"
    data = gate.read(private, report["private_ledger_sha256"])
    ledger = gate.keyed([gate.strict(b) for b in data.splitlines()], "attempt", gate.N)
    surveys = [
        r
        for sub, flag in (("yverdon", "eligible"), ("navigation", "strict_holdout"))
        for r in gate.rows(gate.OLD / sub / "ledger.csv", None)
        if r[flag] == "1"
    ]
    refs = references(photos, draws, surveys)
    groups, checks = aggregate(photos, draws, predictions, fixes, ledger, refs)
    wanted = expected(groups, refs)
    wanted.update(
        receipts=receipts,
        private_ledger_sha256=gate.sha(private),
        forecast_support_labels=0,
        endpoint_m=100,
        accept_rule="patch_20",
        distance="WGS84",
    )
    assert json.dumps(wanted, sort_keys=True, allow_nan=False) == json.dumps(
        report, sort_keys=True, allow_nan=False
    )
    print(
        json.dumps(
            dict(
                result="PASS",
                photos=len(photos),
                attempts=len(draws),
                timing=elapsed,
                vincenty=checks,
                score_sha256=score_digest,
            ),
            sort_keys=True,
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions disabled")
    assert len(sys.argv) == 3 and all(
        re.fullmatch("[0-9a-f]{64}", x) for x in sys.argv[1:]
    )
    verify(*sys.argv[1:])
