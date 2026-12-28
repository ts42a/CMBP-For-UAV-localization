"""Replay a frozen test of delayed acceptance, using the sealed Mac and P0 evidence."""

from __future__ import annotations

from collections import Counter
from math import fsum
import hashlib
import json
import os

for name in (
    "OPENBLAS_NUM_THREADS",
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ[name] = "1"

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

GROUPS = tuple(f"G{i}" for i in range(1, 8))
KEY = ["region", "filename", "radius_m", "offset_k"]
RADII = (100, 300, 1000)


def check(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def receipts(result):
    mac = json.loads(result["agreement"].read_bytes())
    check(
        mac["result"] == "agreement"
        and mac["keys_checked"] == 59868
        and mac["generated_sha256"]["labels_real/outcomes.csv"] == sha(result["fresh"]),
        "Mac receipt",
    )
    check(
        json.loads(result["dev_manifest"].read_bytes())["outputs"]["locked.csv"]
        == sha(result["scores"]),
        "P1 receipt",
    )


def read(path, cols):
    return pd.read_csv(
        path,
        usecols=cols,
        dtype={k: str for k in ("region", "region_folder", "flight_id", "map_id")},
        float_precision="round_trip",
    )


def ingest(files):
    roster = read(
        files["manifest"], ["region_folder", "map_id", "flight_id", "filename", "num", "date"]
    )
    roster = roster.rename(columns={"region_folder": "region"})
    check(len(roster) == 6774 and not roster.duplicated(KEY[:2]).any(), "Roster")
    feature = read(
        files["predictions"], KEY + ["group_7", "fold", "model", "in_headline", "label", "p_cal_fe"]
    )
    feature = feature.loc[feature.model == "M1_texture"].copy()
    check(len(feature) == 59868 and (feature.group_7 == feature.fold).all(), "Source holdout")
    check(feature.in_headline.isin([True, False]).all(), "Missing pilot flags")
    feature = feature.merge(roster, on=KEY[:2], validate="m:1")
    check(
        len(feature) == 59868
        and (feature.region == feature.flight_id).all()
        and (feature.region == feature.map_id).all(),
        "Flight join",
    )
    check(
        not (
            feature.region.eq("07") | (feature.region.eq("06") & feature.num.between(93, 184))
        ).any(),
        "Quarantine failure",
    )
    for version in ("fresh", "original"):
        cols = KEY + ["group_7", "accepted", "accept_rule", "outcome_primary", "geodesic_error_m"]
        extra = ["runtime_s", "frame_setup_s"] if version == "fresh" else []
        tab = read(files[version], cols + extra)
        check(
            tab.accept_rule.eq("patch_20").all() and tab.accepted.isin([0, 1]).all(), "Acceptance"
        )
        a = tab.accepted.eq(1)
        check(tab.geodesic_error_m[a].ge(0).all(), "Accepted without distance")
        y = a & tab.geodesic_error_m.le(100)
        check(
            tab.outcome_primary.eq("accepted_correct").equals(y)
            and tab.outcome_primary.eq("rejected").equals(~a),
            "Outcome mismatch",
        )
        tab[version] = tab.accepted
        tab[version + "_y"] = y.astype(int)
        feature = feature.merge(
            tab[KEY + ["group_7", version, version + "_y"] + extra],
            on=KEY + ["group_7"],
            validate="1:1",
        )
        check(len(feature) == len(tab) == 59868, "Key coverage")
    check(
        (feature.fresh == feature.original).all()
        and (feature.fresh_y == feature.original_y).all()
        and (feature.fresh_y == feature.label).all(),
        "Rerun disagrees with locked labels",
    )
    scores = read(files["scores"], KEY + ["label", "texture", "geometry"])
    tab = feature[feature.in_headline].merge(scores, on=KEY + ["label"], validate="1:1")
    check(
        len(tab) == len(scores) == 58995
        and tab.groupby(KEY[:2]).ngroups == 6555
        and tab.groupby(KEY[:2]).size().eq(9).all(),
        "Cohort",
    )
    check(
        tab.radius_m.isin(RADII).all()
        and tab.offset_k.isin(range(3)).all()
        and tab.texture.between(0, 1).all()
        and tab.geometry.between(0, 1).all()
        and (tab.texture - tab.p_cal_fe).abs().max() <= 1e-6,
        "Map score provenance",
    )
    check((tab.runtime_s >= 0).all() and (tab.frame_setup_s >= 0).all(), "Timing unavailable")
    tab["t"] = (
        pd.to_datetime(tab.date, format="%Y-%m-%dT%H:%M:%S") - pd.Timestamp("2000-01-01")
    ).dt.total_seconds()
    check(tab.t.notna().all(), "Missing clock")
    tab["side"] = tab.region.eq("06") & tab.num.ge(185)
    tab.sort_values(
        ["region", "side", "t", "filename", "radius_m", "offset_k"], inplace=True, ignore_index=True
    )
    check(tab.label.sum() == 28492 and tab.fresh.sum() == 29303, "Counts")
    return tab


def groups_for_photos(d):
    photos = d.iloc[::9]
    check(
        np.array_equal(d.filename.to_numpy(), np.repeat(photos.filename.to_numpy(), 9)),
        "Photo layout",
    )
    check(
        np.array_equal(d.radius_m.to_numpy(), np.tile(np.repeat(RADII, 3), len(photos)))
        and np.array_equal(d.offset_k.to_numpy(), np.tile(np.arange(3), len(d) // 3)),
        "Order",
    )
    change = (
        photos.region.ne(photos.region.shift())
        | photos.side.ne(photos.side.shift())
        | (photos.t.diff() > 600)
    )
    ep = np.cumsum(change.to_numpy())
    rotations = [
        int.from_bytes(hashlib.sha256(f"{r}/{f}".encode()).digest(), "big") % 9
        for r, f in zip(photos.region, photos.filename)
    ]
    return ep, np.array(rotations)


def stream_indices(episodes, rotations, mixed):
    for episode in np.unique(episodes):
        photos = np.flatnonzero(episodes == episode)
        for j in range(9):
            yield photos * 9 + ((j + rotations[photos]) % 9 if mixed else j)


def windows(t, status, lag, work):
    """Return the exclusive right edge at every forecast, plus cumulative counts.
    A serial processor completes in order. The left insertion point excludes exact ties.
    """
    check(np.all(np.diff(t) >= 0), "Capture order")
    if lag == "queue":
        end = -np.inf
        ready = []
        for ts, charge in zip(t, work):
            end = max(end, ts) + charge
            ready.append(end)
        ready = np.asarray(ready)
    else:
        ready = t + lag
    stop = np.searchsorted(ready, t - 1, side="left")
    check((stop <= np.arange(len(t))).all(), "Future result")
    return stop, np.r_[0, status.cumsum()]


def history(t, status, elapsed, stream, lag, sizes):
    seen = np.full(len(t), -1, dtype=int)
    prefix, last = np.zeros(len(t)), np.zeros(len(t))
    sums = {w: np.zeros(len(t)) for w in sizes}
    for ids in stream:
        n, cum = windows(t[ids], status[ids], lag, elapsed[ids])
        seen[ids] = n
        prefix[ids] = cum[n]
        last[ids] = np.where(n > 0, cum[n] - cum[np.maximum(n - 1, 0)], 0.5)
        for w in sizes:
            sums[w][ids] = cum[n] - cum[np.maximum(0, n - w)]
    check(np.all(seen >= 0), "Missing forecasts")
    return seen, prefix, last, sums


def forecasts(p, n, s):
    return {"update": (2 * p + s) / (n + 2), "recent": (1 + s) / (n + 2)}


def averages(groups, v):
    vec = np.array([np.mean(v[groups == g]) for g in GROUPS])
    return {
        "macro": float(vec.mean()),
        "pooled": float(v.mean()),
        "by_group": dict(zip(GROUPS, vec.tolist())),
    }


def brier(groups, y, methods):
    return {key: averages(groups, (p - y) ** 2) for key, p in methods.items()}


def sources(groups, y, accepted, radius, n, s):
    """Uses only training side outcomes to fit each held-out group's controls."""
    result = {
        k: np.zeros(len(y))
        for k in ("other_groups", "other_pooled", "precision_adjusted", "source_logit")
    }
    recent = (1 + s) / (2 + n)
    x = np.column_stack([np.log((1 + s) / (1 + n - s)), np.log(radius), n / 20])
    for g in GROUPS:
        test = groups == g
        train = ~test
        result["other_groups"][test] = np.mean([y[groups == k].mean() for k in GROUPS if k != g])
        result["other_pooled"][test] = y[train].mean()
        for r in RADII:
            pool, apply = (radius == r) & train, (radius == r) & test
            precision = (y[pool].sum() + 1) / (accepted[pool].sum() + 2)
            result["precision_adjusted"][apply] = recent[apply] * precision
        scaler = StandardScaler().fit(x[train])
        model = LogisticRegression(C=1, max_iter=2000, tol=1e-9, solver="lbfgs")
        model.fit(scaler.transform(x[train]), y[train])
        check(model.n_iter_.max() < 2000, "Solver did not converge")
        result["source_logit"][test] = model.predict_proba(scaler.transform(x[test]))[:, 1]
    return result


def paired(scores, left, right, draws):
    diff = np.array([scores[left]["by_group"][g] - scores[right]["by_group"][g] for g in GROUPS])
    omit = (diff.sum() - diff) / 6
    return dict(
        gain=float(diff.mean()),
        wins=int((diff > 0).sum()),
        stable=bool(diff.mean() > 0 and (diff > 0).sum() >= 5 and omit.min() > 0),
        omitted=dict(zip(GROUPS, omit.tolist())),
        by_group=dict(zip(GROUPS, diff.tolist())),
        percentile=np.quantile(diff[draws].mean(axis=1), [0.025, 0.975]).tolist(),
    )


def attribution(groups, a, y, p, u):
    counts = Counter(groups)
    weights = np.array([1 / (7 * counts[k]) for k in groups])
    loss = lambda z: (p - z) ** 2 - (u - z) ** 2
    wrong = 2 * (p - u) * (a - y)
    check(np.allclose(loss(a) + wrong, loss(y), rtol=0, atol=2e-15), "False accept identity")
    gain = fsum(weights * loss(a))
    harm = 2 * weights * a * np.maximum(u - p, 0)
    benefit = 2 * weights * a * np.maximum(p - u, 0)
    ordered = np.sort(harm)[::-1]
    minimum = 1 + np.searchsorted(np.cumsum(ordered), gain)
    # Guard exact ties against cumulative floating point roundoff.
    while minimum > 1 and fsum(ordered[: minimum - 1]) >= gain and gain > 0:
        minimum -= 1
    while minimum <= len(ordered) and fsum(ordered[:minimum]) < gain:
        minimum += 1
    return dict(
        acceptance_gain=gain,
        correction=float(weights @ wrong),
        true_gain=float(weights @ loss(y)),
        bounds=[gain - float(harm.sum()), gain + float(benefit.sum())],
        wrong_to_erase=(int(minimum) if minimum <= len(groups) else None) if gain > 0 else 0,
    )


def subset(g, y, methods, mask):
    keys = sorted(set(g[mask]))
    return dict(
        attempts=int(mask.sum()),
        groups={k: int((mask & (g == k)).sum()) for k in keys},
        pooled={k: float(((v[mask] - y[mask]) ** 2).mean()) for k, v in methods.items()},
        macro={
            k: float(
                np.mean([((v[ix] - y[ix]) ** 2).mean() for j in keys for ix in [mask & (g == j)]])
            )
            for k, v in methods.items()
        },
    )


def run(d):
    ep, rot = groups_for_photos(d)
    t, a, g, p, y, r, draw = [
        d[key].to_numpy()
        for key in ["t", "fresh", "group_7", "texture", "label", "radius_m", "offset_k"]
    ]
    work = (d.frame_setup_s + d.runtime_s).to_numpy()
    out = dict(
        photos=len(ep),
        episodes=len(set(ep)),
        attempts=len(g),
        accepted=int(a.sum()),
        correct=int(y.sum()),
        false_accepts=int(a.sum() - y.sum()),
        rejected=int(len(g) - a.sum()),
        success=averages(g, y),
        acceptance=averages(g, a),
        sensitivity={},
    )
    sizes = (5, 20, 50)
    for mixed in (False, True):
        for lag in (0, 5, 60, 300, "queue"):
            seen, cum, last, sums = history(t, a, work, stream_indices(ep, rot, mixed), lag, sizes)
            key = ("mixed_" if mixed else "fixed_") + str(lag)
            branch = out["sensitivity"][key] = {"cold": int((seen == 0).sum())}
            for w in sizes:
                n = np.minimum(seen, w)
                preds = forecasts(p, n, sums[w])
                branch[str(w)] = brier(g, y, preds)
                if key != "fixed_60" or w != 20:
                    continue
                core = {
                    "map": p,
                    **preds,
                    "cumulative": (1 + cum) / (seen + 2),
                    "expanding_map": (2 * p + cum) / (seen + 2),
                }
                methods = {
                    **core,
                    "half": np.full(len(g), 0.5),
                    "geometry": d.geometry.to_numpy(),
                    "last": last,
                    **sources(g, y, a, r, n, sums[w]),
                }
                check(all(np.all((v >= 0) & (v <= 1)) for v in methods.values()), "Forecast range")
                scores = out["scores"] = brier(g, y, methods)
                out["proxy_scores"] = brier(g, a, core)
                out["accounting"] = attribution(g, a, y, p, preds["update"])
                bootstrap = np.random.default_rng(20261227).integers(7, size=(10000, 7))
                out["comparisons"] = {
                    left + "_vs_" + right: paired(scores, left, right, bootstrap)
                    for left, right in [
                        ("map", "update"),
                        ("recent", "update"),
                        ("cumulative", "update"),
                        ("cumulative", "recent"),
                        ("map", "recent"),
                        ("map", "other_groups"),
                        ("map", "other_pooled"),
                    ]
                }
                out["windows"] = {
                    name: subset(g, y, core, mask)
                    for name, mask in [
                        ("cold", n == 0),
                        ("partial", (n > 0) & (n < 20)),
                        ("full", n == 20),
                    ]
                }
                out["radii"] = {str(z): subset(g, y, core, r == z) for z in RADII}
                out["streams"] = {
                    f"{z}_{j}": subset(g, y, core, (r == z) & (draw == j))
                    for z in RADII
                    for j in range(3)
                }
    return out


def control(d, original):
    """Follow-up after the Swiss replay. Use only other groups for the source rate."""
    from statistics import fmean

    ep, rot = groups_for_photos(d)
    t, bit, g, p, y = [d[key].to_numpy() for key in ("t", "fresh", "group_7", "texture", "label")]
    count, _, _, sums = history(t, bit, np.zeros_like(t), stream_indices(ep, rot, False), 60, [20])
    n = np.minimum(count, 20)
    s = sums[20]
    source = np.zeros_like(p)
    for target in GROUPS:
        source[g == target] = fmean(y[g == k].mean() for k in GROUPS if k != target)
    result = brier(
        g,
        y,
        dict(
            update=(2 * p + s) / (2 + n),
            elapsed=2 * p / (2 + n),
            source_update=(2 * source + s) / (2 + n),
        ),
    )
    check(result["update"] == original["update"], "Different primary replay")
    check(
        abs(averages(g, (source - y) ** 2)["macro"] - original["other_groups"]["macro"]) < 1e-14,
        "Different source rate",
    )
    contrasts = {}
    for key in ("elapsed", "source_update"):
        gain = {j: result[key]["by_group"][j] - result["update"]["by_group"][j] for j in GROUPS}
        contrasts[key + "_minus_update"] = dict(
            macro=fmean(gain.values()),
            wins=sum(z > 0 for z in gain.values()),
            by_group=gain,
            omission={j: fmean(v for k, v in gain.items() if k != j) for j in gain},
        )
    return dict(scores=result, contrasts=contrasts)
