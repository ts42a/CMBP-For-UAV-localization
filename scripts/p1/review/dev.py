"""Independent Chinese-development QA. Run under .venv/bin/python from checkout root."""

import csv, json, os, math, hashlib
from pathlib import Path as P

if not __debug__:
    raise RuntimeError("Assertions disabled")

for env in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ[env] = "1"
import numpy as np
import pandas as pd
from scipy.special import expit, logit
from scipy.optimize import brentq
from scipy.stats import t, rankdata
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier


def js(name):
    return json.loads(P(name).read_text())


def sha(name):
    return hashlib.sha256(P(name).read_bytes()).hexdigest()


def read(name, **kw):
    return pd.read_csv(name, dtype={"region": str, "id": str}, **kw)


def near(a, b, eps=1e-9):
    np.testing.assert_allclose(a, b, atol=eps, rtol=0, equal_nan=True)


q = P("build/p0/quarantine")
p = P("build/p1/dev")
s = P("build/p1/dev_navigation")
r = P("reports/p1")
manifest = js(p / "manifest.json")
lock = js("configs/p0_transfer_lock.json")["sha256"]
for path, digest in lock.items():
    assert path.startswith(
        (
            "reports/p0/transfer",
            "configs/",
            "scripts/",
            "build/p0/quarantine/",
            "build/p0/transfer/",
        )
    )
    assert sha(path) == digest, path
for path, digest in manifest["inputs"].items():
    assert path.startswith(("build/p0/quarantine/", "build/p0/transfer/", "configs/"))
    assert sha(path) == digest, path
assert sha("scripts/p1/dev_models.py") == manifest["script"]
for path, digest in manifest["outputs"].items():
    assert path in ("predictions.csv", "locked.csv", "new_calibrators.csv")
    assert sha(p / path) == digest, path
for line in (s / "inputs.sha256").read_text().splitlines():
    digest, path = line.split()
    assert path.startswith(("build/p1/dev/", "build/p0/quarantine/"))
    assert sha(path) == digest
assert sha(q / "outcomes.csv") == js(q / "run_manifest.json")["outcomes_sha256"]
fold = js("configs/splits_v1.json")["schemes"]["primary_7group"]
assignment = {rr: gg for gg, gr in fold["groups"].items() for rr in gr["regions"]}
with open("datasets/manifests/manifest.csv") as f:
    all_rows = sorted(
        [
            {k: v for k, v in rr.items() if k != "image_path"}
            for rr in csv.DictReader(f)
        ],
        key=lambda rr: (rr["region_folder"], rr["filename"]),
    )
identity = hashlib.sha256(
    json.dumps(all_rows, sort_keys=True, separators=(",", ":")).encode()
).hexdigest()
assert (
    identity
    == js("configs/legacy_artifacts_v1.json")["dataset_manifest"]["semantic_sha256"]
)
expected = {
    (row["region_folder"], row["filename"])
    for row in all_rows
    if row["region_folder"] != "07"
    and not (row["region_folder"] == "06" and 93 <= int(row["num"]) <= 184)
}
pilot = set(
    read(
        "results/stage8/pilot_v3/predictions.csv", usecols=["region", "filename"]
    ).itertuples(index=False, name=None)
)
assert (len(all_rows), len(expected), len(pilot), len(expected & pilot)) == (
    6774,
    6652,
    100,
    97,
)
keys = ["region", "filename", "radius_m", "offset_k"]
x = read(q / "features.csv")
z = read(q / "outcomes.csv")
assert len(x) == len(z) == 59868
assert x[keys + ["group_7", "num", "n_window_tiles", "variant"]].equals(
    z[keys + ["group_7", "num", "n_window_tiles", "variant"]]
)
assert set(zip(x.region, x.filename)) == expected
assert x.variant.eq("prior").all() and (x.region.map(assignment) == x.group_7).all()
assert (
    not x.duplicated(keys).any()
    and x.radius_m.isin([100, 300, 1000]).all()
    and x.offset_k.isin([0, 1, 2]).all()
)
assert x.groupby(keys[:2]).size().eq(9).all()
assert z.config_sha256.eq(lock["configs/matcher_stage4_frozen.yaml"]).all()
assert z.prereg_sha256.eq(lock["configs/preregistration_v1.yaml"]).all()
assert z.accept_rule.eq("patch_20").all() and z.accepted.isin([0, 1]).all()
assert not z.loc[z.accepted.eq(1), "geodesic_error_m"].isna().any()
assert (z.loc[z.n_window_tiles.eq(0), "accepted"] == 0).all()
assert z.groupby(keys[:2]).frame_setup_s.nunique().eq(1).all()
assert (z[["frame_setup_s", "runtime_s", "truth_dist_to_center_m"]] >= 0).all().all()
y = (z.accepted.eq(1) & z.geodesic_error_m.le(100)).to_numpy().astype(int)
near(y, x.label)
assert np.array_equal(
    z.outcome_primary,
    np.where(
        y, "accepted_correct", np.where(z.accepted, "accepted_incorrect", "rejected")
    ),
)
mask = np.array([k not in pilot for k in zip(x.region, x.filename)])
d = read(p / "predictions.csv")
assert len(d) == 58995 and x.loc[mask, keys + ["group_7", "label"]].reset_index(
    drop=True
).equals(d[keys + ["group_7", "label"]])
scores = read(p / "locked.csv")
assert scores[keys + ["label"]].equals(d[keys + ["label"]])
near(scores.geometry, d.lr_geometry_fe)
near(scores.texture, d.lr_texture_fe)
near(d.half, 0.5)
archive = read(q / "predictions/predictions.csv")
for old, new in [
    ("M0_constant", "prevalence"),
    ("M1_texture", "lr_texture"),
    ("M2_dino", "lr_embedding"),
    ("M3_dino_distinct", "lr_embedding_distinct"),
]:
    a = d[keys].merge(
        archive.loc[archive.model.eq(old) & archive.in_headline],
        on=keys,
        validate="one_to_one",
    )
    assert a.fold.equals(a.group_7) and a[keys + ["group_7", "label"]].equals(
        d[keys + ["group_7", "label"]]
    )
    near(a.p_raw, d[new if new == "prevalence" else new + "_raw"])
    if new != "prevalence":
        near(a.p_cal_fe, d[new + "_fe"])
print(
    "PASS frozen identities, 6,652 photos, 97 pilot exclusions, 58,995 scored draws, archived outputs",
    flush=True,
)
selection = js("build/p0/transfer/selection.json")
assert selection["comparator"] == "half"
names = ["log_radius", "n_window_tiles"]
texture = [
    f"tex_{w}_{k}"
    for w in ("near", "win")
    for k in ("entropy", "edge_density", "grad_mean", "lap_var", "valid_frac")
]
assert selection["inputs"] == {"geometry": names, "texture": texture + names}
assert np.allclose(x.log_radius, np.log(x.radius_m))
g = x.group_7.to_numpy()
err = 0
for f in fold["outer_folds"]:
    test = f["test_group"]
    train = np.isin(g, f["source_groups"])
    keep = d.group_7.eq(test)
    target = (g == test) & mask
    assert np.array_equal(train, g != test)
    near(d.loc[keep, "prevalence"], y[train].mean())
    for arm, cols in selection["inputs"].items():
        data = x[cols].to_numpy(float)

        def score(tr, te):
            transform = StandardScaler().fit(data[tr])
            lr = LogisticRegression(
                C=1, max_iter=2000, random_state=0, tol=1e-4, solver="lbfgs"
            ).fit(transform.transform(data[tr]), y[tr])
            return lr.predict_proba(transform.transform(data[te]))[:, 1]

        raw = score(train, target)
        near(raw, d.loc[keep, "lr_" + arm + "_raw"], 1e-7)
        oof = np.full(len(g), np.nan)
        for j in f["inner_folds"]:
            tr = np.isin(g, j["train_groups"])
            va = g == j["val_group"]
            assert not (tr & va).any() and np.array_equal(tr | va, train)
            oof[va] = score(tr, va)
        assert np.array_equal(np.isfinite(oof), train)
        inside = logit(np.clip(oof[train], 1e-6, 1 - 1e-6))
        group_mat = pd.get_dummies(g[train], dtype=float).to_numpy()
        fit = LogisticRegression(
            C=10,
            max_iter=5000,
            fit_intercept=False,
            random_state=0,
            tol=1e-4,
            solver="lbfgs",
        ).fit(np.c_[inside, group_mat], y[train])
        slope = max(0.0, fit.coef_[0, 0])
        # Solve the pooled intercept score equation independently of P0's bounded optimizer.
        bias = brentq(
            lambda b: expit(slope * inside + b).mean() - y[train].mean(), -20, 20
        )
        calibrated = expit(slope * logit(np.clip(raw, 1e-6, 1 - 1e-6)) + bias)
        err = max(
            err, np.max(abs(calibrated - d.loc[keep, "lr_" + arm + "_fe"].to_numpy()))
        )
        near(calibrated, d.loc[keep, "lr_" + arm + "_fe"], 1e-6)
    ext = x[names + ["n_competitors", "no_competitor"] + texture].to_numpy(float)
    boosted = HistGradientBoostingClassifier(
        max_iter=80,
        learning_rate=0.07,
        max_leaf_nodes=15,
        min_samples_leaf=50,
        l2_regularization=1.0,
        early_stopping=False,
        random_state=0,
    ).fit(ext[train], y[train])
    near(
        boosted.predict_proba(ext[target])[:, 1],
        d.loc[keep, "gb_extended_texture_raw"],
        1e-9,
    )
print(
    "PASS seven nested logistic refits for both arms, maximum calibrated discrepancy",
    err,
    "and 7 raw boosted refits for best post hoc arm",
    flush=True,
)
models = list(d.columns[6:])
assert len(models) == 42 and d[models].ge(0).all().all() and d[models].le(1).all().all()
for cal in read(p / "new_calibrators.csv").itertuples():
    rows = d.loc[d.group_7.eq(cal.group)]
    assert cal.slope >= 0
    near(
        expit(
            cal.slope * logit(np.clip(rows[cal.model + "_raw"], 1e-6, 1 - 1e-6))
            + cal.intercept
        ),
        rows[cal.model + "_fe"],
    )
all_metrics = read(r / "dev_metrics.csv").set_index(["unit", "id", "model"])
assert all_metrics.index.is_unique and len(all_metrics) == 714
for unit in ["group_7", "region"]:
    for name, block in d.groupby(unit):
        labels = block.label.to_numpy()
        n = len(labels)
        pos = labels.sum()
        count = (
            block.loc[block.label == 1, ["region", "filename"]]
            .drop_duplicates()
            .shape[0]
        )
        for model in models:
            values = block[model].to_numpy()
            square = np.square(labels - values).mean()
            clip = np.clip(values, 1e-6, 1 - 1e-6)
            ll = -np.log(np.where(labels, clip, 1 - clip)).mean()
            ece = (
                np.abs(
                    np.bincount(
                        np.minimum((10 * values).astype(int), 9),
                        weights=labels - values,
                    )
                ).sum()
                / n
            )
            auc = (rankdata(values)[labels == 1].sum() - pos * (pos + 1) / 2) / (
                pos * (n - pos)
            )
            order = np.argsort(-values)
            ends = np.r_[np.diff(values[order]) != 0, True]
            tp = labels[order].cumsum()[ends]
            prec = tp / (np.flatnonzero(ends) + 1)
            ap = np.dot(prec, np.diff(tp, prepend=0)) / pos
            actual = all_metrics.loc[unit, name, model]
            near(
                actual,
                [n / 9, count, values.mean(), n, pos / n, auc, ap, square, ll, ece],
            )
summary = read(r / "dev_models.csv").set_index("model")
b = read(r / "dev_group_brier.csv").set_index("id")
omit = read(r / "dev_omit_vs_half.csv").set_index("id")
labels = d.label.to_numpy()
photo_loss = (
    d[models]
    .sub(d.label, axis=0)
    .pow(2)
    .groupby([d.group_7, d.region, d.filename])
    .mean()
)
group_loss = photo_loss.groupby(level=0).mean()
assert set(models) == set(b.columns) == set(omit.columns) == set(summary.index)
near(group_loss[b.columns], b)
for group in group_loss.index:
    near(group_loss.drop(group)[omit.columns].mean() - 0.25, omit.loc[group])
    for old, new in [
        ("geometry", "lr_geometry_fe"),
        ("texture", "lr_texture_fe"),
        ("half", "half"),
        ("prevalence", "prevalence"),
    ]:
        near(group_loss.at[group, new], selection["brier_by_group"][group][old], 1e-7)
for m in models:
    ma = all_metrics.loc["group_7"].xs(m, level="model")
    own = summary.loc[m]
    names = ["brier", "auroc", "pr_auc", "log_loss", "ece"]
    near(own[names], ma[names].mean())
    near(own.rankable_groups, 7)
    near(own.difference_vs_half, group_loss[m].mean() - 0.25)
    near(own.groups_beating_half, (group_loss[m] < 0.25).sum())
    near(own.min_leave_one_out_vs_half, omit[m].min())
    near(own.max_leave_one_out_vs_half, omit[m].max())
    if m not in ("half", "prevalence"):
        k = m.split("_")
        base = k[0] + ("_extended_" if k[1] == "extended" else "_geometry_") + k[-1]
        near(
            own.difference_vs_matched_geometry,
            (group_loss[m] - group_loss[base]).mean(),
        )
        near(
            own.groups_beating_matched_geometry,
            (group_loss[m] < group_loss[base]).sum(),
        )
assert group_loss.mean().idxmin() == "gb_extended_texture_raw"
print(
    "PASS 714 group and flight metric rows, 42 summaries, 294 group and omitted-group losses. Macro Briers:",
    group_loss.mean()[
        [
            "half",
            "prevalence",
            "lr_geometry_fe",
            "lr_texture_fe",
            "gb_extended_texture_raw",
        ]
    ].to_dict(),
    flush=True,
)
data = z[mask].reset_index(drop=True)
delta = pd.DataFrame(
    {
        "texture_minus_half": photo_loss.lr_texture_fe - 0.25,
        "texture_minus_geometry": photo_loss.lr_texture_fe - photo_loss.lr_geometry_fe,
    }
)
delta["wrong_fraction"] = (
    data.outcome_primary.eq("accepted_incorrect")
    .groupby([data.group_7, data.region, data.filename])
    .mean()
)
flights = delta.groupby(level=[0, 1]).mean()
sites = delta.groupby(level=0).mean()
near(flights, read(r / "dev_flights.csv").set_index(["group_7", "region"]).sort_index())
influence = read(r / "dev_influence.csv").set_index("group_7")
near(sites, influence[sites.columns])
for site in sites.index:
    near(
        sites.drop(site).mean(), influence.loc[site, ["omit_" + name for name in sites]]
    )
plans = js(r / "dev_precision.json")
for variable in sites.columns:
    plan = plans[variable]
    sv = sites[variable].var()
    fv = flights[variable].groupby(level=0).var().dropna()
    pv = delta[variable].groupby(level=[0, 1]).var().mean()
    assert len(fv) == 3 == plan["paired_flight_groups"]
    near(
        [plan["site_sd"], plan["flight_rms_sd"], plan["photo_rms_sd"]],
        np.sqrt([sv, fv.mean(), pv]),
    )
    for trial, (k, m) in zip(
        plan["plans"], [(None, None), (1, 100), (2, 100), (4, 500)], strict=True
    ):
        assert (trial["flights"], trial["photos_per_flight"]) == (k, m)
        sd = np.sqrt(sv if k is None else sv + (fv.mean() + pv * (0.05 + 0.95 / m)) / k)
        near(sd, trial["planning_sd"])
        for h, N in trial["size"].items():
            assert (
                t.ppf(0.975, N - 1) * sd / np.sqrt(N)
                <= float(h)
                < t.ppf(0.975, N - 2) * sd / np.sqrt(N - 1)
            )
for prob, N in plans["all_zero_site_event_design"].items():
    assert (1 - float(prob)) ** N <= 0.05 < (1 - float(prob)) ** (N - 1)
timings = read(r / "dev_timing.csv").set_index(["region", "radius_m"])
assert timings.index.is_unique and len(timings) == 30
for k, window in x[mask].groupby(["region", "radius_m"]):
    assert timings.at[k, "tiles"] == window.iloc[len(window) // 2].n_window_tiles
medians = timings.groupby(level=1)[
    ["geometry_ms", "texture_cached_ms", "texture_uncached_ms"]
].median()
for radius, (geo, cache, cold) in medians.iterrows():
    assert (
        f"| {radius:,} m | {geo:.4f} | {cache:.4f} | {cold:.2f} |"
        in (r / "dev_models.md").read_text()
    )
print(
    "PASS influence and precision scenarios, all window count checks and timing medians",
    flush=True,
)
curves = read(s / "curves.csv").set_index(
    ["match", "budget_pct", "policy", "site", "tolerance_m"]
)
pairs = read(s / "paired.csv").set_index(["match", "budget_pct", "tolerance_m"])
random_ref = read(s / "random.csv").set_index(["budget_pct", "tolerance_m"])
assert curves.index.is_unique and pairs.index.is_unique and random_ref.index.is_unique
assert (len(curves), len(pairs), len(random_ref)) == (552, 18, 9)
frame = (
    data.merge(scores, on=keys, validate="1:1").sort_values(keys).reset_index(drop=True)
)
frame["random"] = np.random.default_rng(20261220).permutation(len(frame))
frame["radius"] = frame.radius_m
assert frame.groupby("group_7").geometry.nunique().eq(1).loc[
    lambda a: a
].index.tolist() == ["G2", "G6", "G7"]
assert [
    (frame.accepted.eq(1) & frame.geodesic_error_m.eq(limit)).sum()
    for limit in (25, 50, 100)
] == [5, 0, 0]
idx = ["group_7", "radius_m", "offset_k"]
decisions = {
    ("site", 0, "never"): np.zeros(len(frame), bool),
    ("site", 100, "always"): np.ones(len(frame), bool),
}
for match, group_keys in [("site", idx[:1]), ("scenario", idx)]:
    for rule in ["geometry", "texture", "random"] + (
        ["radius"] if match == "site" else []
    ):
        sort_cols = [rule, "random"] if rule != "random" else ["random"]
        sorted_rows = frame.sort_values(
            sort_cols, ascending=[False, True] if rule != "random" else [True]
        )
        grouped = sorted_rows.groupby(group_keys)
        ordinal = grouped.cumcount().sort_index()
        size = grouped.filename.transform("size").sort_index()
        for k in (25, 50, 75):
            decisions[match, k, rule] = (ordinal + 1 <= size * k / 100).to_numpy()
for (match, k, rule), choice in decisions.items():
    for site, part in [("pooled", frame)] + list(frame.groupby("group_7")):
        tr = choice[part.index]
        matched = part[tr]
        n = len(part)
        attempted = len(matched)
        update = tr & part.accepted.eq(1).to_numpy()
        count = update.sum()
        prior = part.truth_dist_to_center_m.to_numpy()
        result = prior.copy()
        result[update] = part.geodesic_error_m.to_numpy()[update]
        increased = result > prior
        cost = (
            matched.runtime_s.sum()
            + matched.groupby(["region", "filename"]).frame_setup_s.mean().sum()
        ) / n
        separate = (matched.runtime_s + matched.frame_setup_s).sum() / n
        for limit in (25, 50, 100):
            correct = (result <= limit) & update
            wrong = count - correct.sum()
            before = prior <= limit
            after = result <= limit
            radius100 = part.radius.eq(100).to_numpy()
            expected = [
                n,
                attempted,
                count,
                attempted / n,
                count / n,
                before.mean(),
                after.mean(),
                (~before & after).sum(),
                (before & ~after).sum(),
                wrong,
                wrong / attempted if attempted else np.nan,
                correct.sum() / count if count else np.nan,
                increased.sum(),
                (correct & increased).sum(),
                (correct & radius100).sum(),
                (correct & increased & radius100).sum(),
                np.median(result),
                np.percentile(result, 95),
                cost,
                separate,
            ]
            expected += (
                [cost + 0.001, cost + 0.010, cost + 0.100]
                if rule in {"geometry", "texture"}
                else [np.nan] * 3
            )
            near(curves.loc[match, k, rule, site, limit], expected)
for (match, k, limit), row in pairs.iterrows():
    tt = curves.xs((match, k, "texture", limit), level=[0, 1, 2, 4]).drop("pooled")
    gg = curves.xs((match, k, "geometry", limit), level=[0, 1, 2, 4]).drop("pooled")
    assert (tt.attempts == gg.attempts).all()
    w = (tt.wrong - gg.wrong) / tt.attempts
    gain = (tt.rescues - tt.spoiled - gg.rescues + gg.spoiled) / tt.opportunities
    loo = [gain.drop(c).mean() for c in sorted(gain.index)]
    upper = w.mean() + t.ppf(0.95, 6) * w.std() / math.sqrt(7)
    assert upper > 0
    near(row, [gain.mean(), w.mean(), upper, 0, min(loo), max(loo)] + loo)
for (k, limit), row in random_ref.iterrows():
    means, variances, sizes = [], [], []
    for site, part in frame.groupby("group_7"):
        before = part.truth_dist_to_center_m.le(limit)
        after = part.geodesic_error_m.le(limit).where(part.accepted.eq(1), before)
        diff = after.astype(int) - before.astype(int)
        N = len(diff)
        a = int(N * k / 100)
        means.append(before.mean() + a / N * diff.mean())
        variances.append(diff.var(ddof=0) * a * (N - a) / (N - 1) / N**2)
        sizes.append(N)
    vals = []
    for weights in [np.array(sizes) / sum(sizes), np.ones(7) / 7]:
        vals.extend([np.dot(means, weights), np.sqrt(np.dot(variances, weights**2))])
    near(row, vals)
print(
    "PASS 552 navigation rows, 18 paired contrasts, nine random moments. Half-budget 100m site comparison:",
    pairs.loc["site", 50, 100].to_dict(),
    flush=True,
)
print("PASS QA complete")
