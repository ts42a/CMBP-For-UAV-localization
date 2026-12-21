"""Freeze a two-site descriptive contrast using development data only.

This module has no reader for the reservation. A blinded evaluator must strip
identifiers and supply only the numeric features, before acquiring outcomes.
"""

from __future__ import annotations

import json
import math
import sys

import numpy as np
import pandas as pd
from scipy.special import expit, logit
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from .alignment import OUT, ROOT, sha
from .release import require

sys.path.insert(0, str(ROOT / "scripts/predictor"))
import evaluate_predictors as ep
from frame_exclusions import load_frame_exclusions
from runtime_config import SETTINGS, logistic_options

DEV_SHA = "24b7a26070ce45f2fd88fe77f44cda6ec43b8db7c2df92b1720af242351b94a0"
MODEL_SHA = "b92889d8889820eb0fceff9961932df75754c74bb628ab4353a524964c87a9b3"
SELECTION_SHA = "76310e24890356ec224ced8a7350e5bb34f282835d7e5540d5f11346db7ff2a6"
SITE_COUNTS = (514, 300)
CANDIDATES = ("half", "prevalence", "geometry")
COLUMNS = {"geometry": ep.EXTRA_COLS, "texture": ep.TEX_COLS}


def design(frame, columns):
    require(
        set(frame) == set(columns),
        "Feature keys must match the numeric allowlist exactly",
    )
    require(
        all(
            type(frame[k]) in (float, int) and 0 <= frame[k] <= 2**31 - 1
            for k in columns
        ),
        "Expected finite numeric features",
    )
    require(
        any(abs(math.log(r) - frame["log_radius"]) < 1e-12 for r in (100, 300, 1000)),
        "Unexpected search radius",
    )
    require(float(frame["n_window_tiles"]).is_integer(), "Invalid tile count")
    # Upper bounds for grayscale 8-bit entropy, 3x3 Sobel and Laplacian.
    limits = {
        "valid_frac": 1,
        "edge_density": 1,
        "entropy": 8.000001,
        "grad_mean": 1443,
        "lap_var": 2040**2,
    }
    for k in columns:
        if k.startswith("tex_"):
            require(frame[k] <= limits[k.split("_", 2)[-1]], f"Out of domain {k}")
    return np.array([frame[k] for k in columns], dtype=float)


def score_sites(sites):
    """Post-lock scoring contract. Rows are paired, with exactly nine attempts per photo.

    Input is an opaque array per site, axes photograph, attempt, (event, baseline, texture).
    Site and attempt identities are the responsibility of the independent adjudicator.
    """
    require(len(sites) == 2, "Require both reserved sites")
    results = []
    for x, n in zip(sites, SITE_COUNTS, strict=True):
        x = np.asarray(x, dtype=float)
        require(x.shape == (n, 9, 3), "Incomplete site or photograph")
        require(
            np.isin(x[..., 0], [0, 1]).all() and ((x >= 0) & (x <= 1)).all(),
            "Invalid event/probability",
        )
        require(
            (x[..., 1] == 0.5).all(), "Comparator differs from development selection"
        )
        losses = ((x[..., 1:] - x[..., :1]) ** 2).mean(axis=(0, 1))
        results.append(
            dict(
                frames=len(x),
                comparator=float(losses[0]),
                texture=float(losses[1]),
                reduction=float(losses[0] - losses[1]),
            )
        )
    return dict(sites=results, mean_reduction=sum(s["reduction"] for s in results) / 2)


def logistic(x, y, tr):
    scale = StandardScaler().fit(x[tr])
    model = LogisticRegression(
        **logistic_options(SETTINGS["model_c"], SETTINGS["model_iterations"])
    )
    model.fit(scale.transform(x[tr]), y[tr])
    return scale, model


def fit_map(x, y, groups, tr):
    """Fixed-effects calibration uses inner predictions supplied by other development groups."""
    oof = np.full(len(y), np.nan)
    for val in np.unique(groups[tr]):
        iv = tr[groups[tr] == val]
        it = tr[groups[tr] != val]
        sc, lr = logistic(x, y, it)
        oof[iv] = lr.predict_proba(sc.transform(x[iv]))[:, 1]
    require(np.isfinite(oof[tr]).all(), "Missing calibration data")
    _, slope, intercept = ep.fit_fe_platt(oof[tr], y[tr], groups[tr])
    sc, lr = logistic(x, y, tr)
    return dict(
        mean=sc.mean_.tolist(),
        scale=sc.scale_.tolist(),
        coef=lr.coef_[0].tolist(),
        offset=float(lr.intercept_[0]),
        slope=slope,
        intercept=intercept,
    )


def evaluate(x, model):
    z = (x - np.array(model["mean"])) / np.array(model["scale"])
    prob = expit(z @ np.array(model["coef"]) + model["offset"])
    return expit(
        model["slope"] * logit(np.clip(prob, 1e-6, 1 - 1e-6)) + model["intercept"]
    )


def forecast(features):
    """Accept only pre-capture, map-only covariates. No site, coordinates, path or outcomes."""
    x = design(features, COLUMNS["texture"])
    path = OUT / "transfer/frozen_model.json"
    selection = path.with_name("selection.json")
    require(
        sha(selection) == SELECTION_SHA
        and json.loads(selection.read_text())["inputs"] == COLUMNS,
        "Wrong feature order or model selection",
    )
    require(sha(path) == MODEL_SHA, "Wrong transfer model")
    frozen = json.loads(path.read_text())
    texture = float(evaluate(x, frozen["texture"]))
    require(0 <= texture <= 1, "Invalid model output")
    return frozen[frozen["comparator"]], texture


def freeze():
    """Fit only on the quarantined development population. Nothing is read from held-out flights."""
    path = OUT / "quarantine/features.csv"
    require(
        sha(path) == DEV_SHA,
        "Training table is not the quarantined development release",
    )
    df = pd.read_csv(path, dtype={"region": str})
    y, g = df.label.to_numpy(int), df.group_7.to_numpy(str)
    features = {k: df[v].to_numpy(float) for k, v in COLUMNS.items()}
    pilot, _ = load_frame_exclusions("results/stage5/pilot/outcomes.csv", ROOT)
    eligible = np.array([(r, n) not in pilot for r, n in zip(df.region, df.filename)])
    require(
        eligible.sum() == 6555 * 9 and len(np.unique(g)) == 7,
        "Unexpected development folds",
    )
    brier = {}
    for test in sorted(set(g)):
        tr = np.flatnonzero(g != test)
        te = np.flatnonzero((g == test) & eligible)
        pred = {"half": 0.5, "prevalence": float(y[tr].mean())}
        for name, x in features.items():
            pred[name] = evaluate(x[te], fit_map(x, y, g, tr))
        brier[str(test)] = {
            k: float(np.mean((p - y[te]) ** 2)) for k, p in pred.items()
        }
    mean = {
        k: float(np.mean([r[k] for r in brier.values()]))
        for k in next(iter(brier.values()))
    }
    best = min(CANDIDATES, key=mean.get)
    report = dict(
        scope="two-site descriptive transfer only",
        development_sha256=DEV_SHA,
        inputs=COLUMNS,
        brier_by_group=brier,
        macro_brier=mean,
        comparator=best,
    )
    model = dict(
        half=0.5,
        prevalence=float(y.mean()),
        comparator=best,
        **{name: fit_map(x, y, g, np.arange(len(y))) for name, x in features.items()},
    )
    out = OUT / "transfer"
    out.mkdir(parents=True, exist_ok=True)
    for name, obj in (("frozen_model", model), ("selection", report)):
        target = out / (name + ".json")
        data = json.dumps(obj, sort_keys=True, allow_nan=False, indent=2) + "\n"
        require(
            not target.exists() or target.read_text() == data,
            "Refusing to replace a different transfer freeze",
        )
        target.write_text(data)
        print(name, sha(target))
    print(mean, best)


if __name__ == "__main__":
    freeze()
