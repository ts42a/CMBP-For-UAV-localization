"""Exploratory, zero-support comparisons on the Chinese quarantine only.

Run from the repository root with .venv/bin/python -B -m scripts.p1.dev_models.
The only prediction inputs are precomputed numeric map and search features.
"""

from __future__ import annotations

import json
import os
from itertools import combinations

for variable in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ[variable] = "1"

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from scripts.p0 import transfer as frozen
from scripts.p0.alignment import ROOT, sha
from scripts.p0.release import require

DEV = ROOT / "build/p0/quarantine"
OUTPUT = ROOT / "build/p1/dev"
KEY = ["region", "filename", "radius_m", "offset_k"]
ARCHIVE = {
    "M0_constant": "prevalence",
    "M1_texture": "texture",
    "M2_dino": "embedding",
    "M3_dino_distinct": "embedding_distinct",
}
HASHES = {
    DEV / "features.csv": frozen.DEV_SHA,
    DEV
    / "run_manifest.json": "81736d53f5ca9e5f334a1e8f28ddb56fb8bcddf6fe0e9c49f360cadf80cf562c",
    DEV
    / "embeddings.npz": "e67465c70b8ef5b0fe2619c99771af4bf1f1d7b4b7f9d21154ea36252ee129f4",
    DEV
    / "predictions/predictions.csv": "170e8c18a6f87ade9c4984b0c6d904c4d6fb9b50ae6dc4228500bc4c23e2ef5d",
    ROOT
    / "configs/splits_v1.json": "b46407a738e649ed994c4fe6382110d065282f8ecc882ffddd4fad35875553b7",
    ROOT
    / "configs/runtime_settings_v1.json": "2b910c666f95abb69143c72521ece785bc6bc9a8d97cef2090e2b091b816bffd",
    ROOT / "build/p0/transfer/selection.json": frozen.SELECTION_SHA,
}


def check_frames(frame):
    require(not frame.duplicated(KEY).any(), "Duplicate draw")
    require(
        frame.radius_m.isin([100, 300, 1000]).all()
        and frame.offset_k.isin([0, 1, 2]).all(),
        "Unexpected draw",
    )
    by_photo = frame.groupby(KEY[:2])
    require(
        by_photo.size().eq(9).all() and by_photo.group_7.nunique().eq(1).all(),
        "Incomplete or split photo",
    )
    require(
        not ((frame.region == "06") & frame.num.between(93, 184)).any(),
        "Quarantine violated",
    )


def development():
    for path, expected in HASHES.items():
        require(sha(path) == expected, f"Different development input {path.name}")
    data = frozen.ep.Data(DEV)
    df = data.df
    check_frames(df)
    require(
        len(df) == 59868 and df.variant.eq("prior").all(), "Wrong development cohort"
    )
    archived = pd.read_csv(DEV / "predictions/predictions.csv", dtype={"region": str})
    require(
        len(archived) == 4 * len(df) and set(archived.model) == set(ARCHIVE),
        "Missing archived model",
    )
    pilot, _ = frozen.load_frame_exclusions("results/stage5/pilot/outcomes.csv", ROOT)
    keep = np.array([(r, n) not in pilot for r, n in zip(df.region, df.filename)])
    require(keep.sum() == 6555 * 9, "Different pilot exclusion")
    pred = df[KEY + ["group_7", "label"]].copy()
    pred["half"] = 0.5
    for name, alias in ARCHIVE.items():
        rows = pred[KEY + ["group_7", "label"]].merge(
            archived.loc[archived.model == name],
            on=KEY + ["group_7", "label"],
            validate="one_to_one",
            how="left",
        )
        require(
            rows.fold.eq(pred.group_7).all() and np.array_equal(rows.in_headline, keep),
            "Archive fold or key mismatch",
        )
        if alias == "prevalence":
            pred[alias] = rows.p_raw
        else:
            pred[f"lr_{alias}_raw"] = rows.p_raw
            pred[f"lr_{alias}_fe"] = rows.p_cal_fe
    return data, keep, pred


def replay_primary(data, keep, pred):
    """Recover the P0 geometry forecast and check every locked group loss."""
    expected = json.loads((ROOT / "build/p0/transfer/selection.json").read_text())
    pred["lr_geometry_raw"] = np.nan
    pred["lr_geometry_fe"] = np.nan
    x, y, g = data.extra, data.y, data.group
    for group in sorted(set(g)):
        tr, te = np.flatnonzero(g != group), np.flatnonzero(g == group)
        fit = frozen.fit_map(x, y, g, tr)
        sc, model = frozen.logistic(x, y, tr)
        pred.loc[te, "lr_geometry_raw"] = model.predict_proba(sc.transform(x[te]))[:, 1]
        pred.loc[te, "lr_geometry_fe"] = frozen.evaluate(x[te], fit)
        scored = te[keep[te]]
        for name, target in expected["brier_by_group"][group].items():
            key = name if name in ("half", "prevalence") else f"lr_{name}_fe"
            loss = np.mean((y[scored] - pred[key].to_numpy()[scored]) ** 2)
            require(
                abs(loss - target) < 1e-7,
                f"{group} {name} differs from locked development score",
            )
    OUTPUT.mkdir(parents=True, exist_ok=True)
    locked = pred.loc[keep, KEY + ["label", "lr_geometry_fe", "lr_texture_fe"]]
    locked.rename(
        columns={"lr_geometry_fe": "geometry", "lr_texture_fe": "texture"}
    ).to_csv(OUTPUT / "locked.csv", index=False)


# One fixed configuration per learner, no random row-wise validation or tuning.
TREE = dict(
    max_iter=80,
    learning_rate=0.07,
    max_leaf_nodes=15,
    min_samples_leaf=50,
    l2_regularization=1.0,
    early_stopping=False,
    random_state=0,
)
ARMS = (
    "geometry",
    "texture",
    "embedding",
    "embedding_distinct",
    "distinct",
    "extended",
    "extended_texture",
    "extended_embedding",
    "extended_distinct",
    "extended_all",
)
REPLAYED = {"geometry", "texture", "embedding", "embedding_distinct"}


def projection(matrix, tr):
    settings = frozen.SETTINGS
    sc = StandardScaler().fit(matrix[tr])
    x = sc.transform(matrix)
    pca = PCA(
        n_components=settings["pca_components"],
        random_state=settings["pca_seed"],
        svd_solver=settings["pca_solver"],
    ).fit(x[tr])
    return pca.transform(x)


def arms(data, tr):
    # DINOv2 near and window means undergo independent source-only PCA as in v4.
    emb = np.hstack([projection(a, tr) for a in (data.near, data.win)])
    geo = data.extra
    ext = np.column_stack([geo, data.df.n_competitors, data.df.no_competitor])
    extra_tex = data.tex[:, :-2]
    extra_dist = data.distinct[:, :2]
    return {
        "geometry": geo,
        "texture": data.tex,
        "embedding": np.hstack([emb, geo]),
        "embedding_distinct": np.hstack([emb, geo, data.distinct]),
        "distinct": np.hstack([geo, data.distinct]),
        "extended": ext,
        "extended_texture": np.hstack([ext, extra_tex]),
        "extended_embedding": np.hstack([ext, emb]),
        "extended_distinct": np.hstack([ext, extra_dist]),
        "extended_all": np.hstack([ext, extra_tex, emb, extra_dist]),
    }


def raw_fits(data, tr, te):
    xs = arms(data, tr)
    require(tuple(xs) == ARMS, "Unexpected feature family")
    for label, x in xs.items():
        if label not in REPLAYED:
            sc, model = frozen.logistic(x, data.y, tr)
            yield "lr_" + label, model.predict_proba(sc.transform(x[te]))[:, 1]
        tree = HistGradientBoostingClassifier(**TREE).fit(x[tr], data.y[tr])
        yield "gb_" + label, tree.predict_proba(x[te])[:, 1]


def splits(groups):
    # Training groups for (outer i, inner j) and (outer j, inner i) are identical.
    # Fit once and pass each distinct held-out group to its corresponding calibration set.
    names = sorted(set(groups))
    for n in (1, 2):
        for held in combinations(names, n):
            mask = np.isin(groups, held)
            yield held, np.flatnonzero(~mask), np.flatnonzero(mask)


def crossfit(data, pred):
    g, y = data.group, data.y
    groups = sorted(set(g))
    calibrate = {a: {} for a in groups}
    outer = {}
    for held, tr, te in splits(g):
        print("Holding out", *held, flush=True)
        for key, probability in raw_fits(data, tr, te):
            if len(held) == 1:
                if key not in outer:
                    outer[key] = np.full(len(y), np.nan)
                outer[key][te] = probability
            else:
                for a in held:
                    if key not in calibrate[a]:
                        calibrate[a][key] = np.full(len(y), np.nan)
                    val = g[te] != a
                    calibrate[a][key][te[val]] = probability[val]
    record = []
    for key, probability in outer.items():
        require(np.isfinite(probability).all(), "Missing held-out predictions")
        pred[key + "_raw"] = probability
        pred[key + "_fe"] = np.nan
        for a in groups:
            oof = calibrate[a][key]
            valid = g != a
            require(
                np.array_equal(np.isfinite(oof), valid), "Calibration membership error"
            )
            calibrator, slope, intercept = frozen.ep.fit_fe_platt(
                oof[valid], y[valid], g[valid]
            )
            pred.loc[~valid, key + "_fe"] = calibrator(probability[~valid])
            record.append(dict(group=a, model=key, slope=slope, intercept=intercept))
    check = pred.drop(columns=KEY + ["group_7", "label"])
    require(
        check.shape[1] == 2 + 4 * len(ARMS)
        and ((check >= 0) & (check <= 1)).all().all(),
        "Incomplete comparison",
    )
    return pd.DataFrame(record)


def main():
    with threadpool_limits(1):
        data, keep, pred = development()
        replay_primary(data, keep, pred)
        calibration = crossfit(data, pred)
        calibration.to_csv(OUTPUT / "new_calibrators.csv", index=False)
        pred.loc[keep].to_csv(OUTPUT / "predictions.csv", index=False)
        provenance = dict(
            inputs={str(p.relative_to(ROOT)): h for p, h in HASHES.items()},
            settings=frozen.SETTINGS,
            tree=TREE,
            arms=ARMS,
            script=sha(ROOT / "scripts/p1/dev_models.py"),
            outputs={
                name: sha(OUTPUT / name)
                for name in ("predictions.csv", "locked.csv", "new_calibrators.csv")
            },
        )
        (OUTPUT / "manifest.json").write_text(
            json.dumps(provenance, indent=2, sort_keys=True) + "\n"
        )


if __name__ == "__main__":
    main()
