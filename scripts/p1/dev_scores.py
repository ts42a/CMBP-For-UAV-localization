"""Score Chinese out-of-group predictions and calculate illustrative study sizes."""

from __future__ import annotations

import json
import math

from .dev_models import ARMS, DEV, HASHES, KEY, OUTPUT, ROOT, frozen, require, sha

import numpy as np
import pandas as pd
from scipy.stats import t

REPORTS = ROOT / "reports/p1"
OUTCOME_SHA = "4fecf6bcc4888984b1ebf57d962c62bca78f448564e082f864e20d7faf106724"
PREDICTORS = ["half", "prevalence"] + [
    f"{learner}_{arm}_{stage}"
    for learner in ("lr", "gb")
    for arm in ARMS
    for stage in ("raw", "fe")
]


def load():
    info = json.loads((OUTPUT / "manifest.json").read_text())
    require(
        info["script"] == sha(ROOT / "scripts/p1/dev_models.py")
        and info["inputs"] == {str(p.relative_to(ROOT)): h for p, h in HASHES.items()},
        "Refit using current code",
    )
    for filename in ("predictions.csv", "locked.csv", "new_calibrators.csv"):
        require(
            sha(OUTPUT / filename) == info["outputs"][filename],
            "Different model outputs",
        )
    require(sha(DEV / "outcomes.csv") == OUTCOME_SHA, "Different quarantine outcomes")
    pred = pd.read_csv(OUTPUT / "predictions.csv", dtype={"region": str})
    outcomes = pd.read_csv(
        DEV / "outcomes.csv",
        dtype={"region": str},
        usecols=KEY + ["group_7", "outcome_primary"],
    )
    result = pred.merge(
        outcomes, on=KEY + ["group_7"], validate="one_to_one", how="left"
    )
    require(
        len(result) == 58995
        and result.outcome_primary.notna().all()
        and result.outcome_primary.eq("accepted_correct").eq(result.label).all()
        and result.groupby(KEY[:2]).size().eq(9).all(),
        "Different truth or photo membership",
    )
    return result


def scores(d):
    rows = []
    for unit in ("group_7", "region"):
        for k, part in d.groupby(unit):
            y = part.label.to_numpy()
            for name in PREDICTORS:
                p = part[name].to_numpy()
                metrics = frozen.ep.metrics(y, p)
                rows.append(
                    dict(
                        unit=unit,
                        id=k,
                        model=name,
                        frames=len(part) // 9,
                        positive_photos=part.loc[
                            part.label.eq(1), "filename"
                        ].nunique(),
                        forecast=p.mean(),
                        **metrics,
                    )
                )
    return pd.DataFrame(rows)


def comparisons(metrics):
    group = metrics[metrics.unit == "group_7"]
    brier = group.pivot(index="id", columns="model", values="brier")
    macro = group.groupby("model")[
        ["brier", "auroc", "pr_auc", "log_loss", "ece"]
    ].mean()
    macro["rankable_groups"] = group.groupby("model").auroc.count()
    macro["difference_vs_half"] = macro.brier - 0.25
    macro["groups_beating_half"] = (brier < 0.25).sum()
    without = (brier.sum() - brier) / (len(brier) - 1) - 0.25
    macro["min_leave_one_out_vs_half"] = without.min()
    macro["max_leave_one_out_vs_half"] = without.max()
    for name in PREDICTORS:
        if name in ("half", "prevalence"):
            continue
        family, arm, stage = (
            name.split("_", 1)[0],
            name[3:].rsplit("_", 1)[0],
            name.rsplit("_", 1)[1],
        )
        base = "extended" if arm.startswith("extended") else "geometry"
        diff = brier[name] - brier[f"{family}_{base}_{stage}"]
        macro.loc[name, "difference_vs_matched_geometry"] = diff.mean()
        macro.loc[name, "groups_beating_matched_geometry"] = (diff < 0).sum()
    return brier, macro


def required_sites(sd, half_width):
    """First integer giving the target two-sided planning interval width."""
    require(sd > 0 and half_width > 0, "Positive planning scale required")
    n = max(2, int((1.95996 * sd / half_width) ** 2))
    while t.ppf(0.975, n - 1) * sd / math.sqrt(n) > half_width:
        n += 1
    return n


def variability(per_frame, widths):
    sites = per_frame.groupby(level="group_7").mean()
    flights = per_frame.groupby(level=["group_7", "region"])
    group_vars = flights.mean().groupby(level="group_7").var().dropna()
    require(len(group_vars) >= 2, "Insufficient repeated flights")
    s2 = sites.var()
    f2 = group_vars.mean()
    v2 = flights.var().mean()
    plans = []
    # The sample site variance already includes within-site noise. Add positive
    # stress terms rather than claiming to recover latent variance components.
    for k, m, rho in [
        (None, None, None),
        (1, 100, 0.05),
        (2, 100, 0.05),
        (4, 500, 0.05),
    ]:
        variance = s2 if k is None else s2 + f2 / k + (v2 / k) * (rho + (1 - rho) / m)
        plans.append(
            dict(
                flights=k,
                photos_per_flight=m,
                within_flight_correlation=rho,
                planning_sd=math.sqrt(variance),
                size={str(h): required_sites(math.sqrt(variance), h) for h in widths},
            )
        )
    return dict(
        site_sd=math.sqrt(s2),
        flight_rms_sd=math.sqrt(f2),
        photo_rms_sd=math.sqrt(v2),
        paired_flight_groups=len(group_vars),
        plans=plans,
    )


def geography(d):
    event = d.label.to_numpy()
    by_photo = d[["group_7", "region", "filename"]].copy()
    by_photo["texture_minus_half"] = (d.lr_texture_fe - event) ** 2 - 0.25
    by_photo["texture_minus_geometry"] = (d.lr_texture_fe - event) ** 2 - (
        d.lr_geometry_fe - event
    ) ** 2
    by_photo["wrong_fraction"] = d.outcome_primary.eq("accepted_incorrect").astype(
        float
    )
    frame = by_photo.groupby(["group_7", "region", "filename"]).mean()
    fold = frame.groupby(level="group_7").mean()
    for key in fold.columns.copy():
        fold["omit_" + key] = (fold[key].sum() - fold[key]) / (len(fold) - 1)
    plan = {
        key: variability(
            frame[key], (0.005, 0.01) if key == "wrong_fraction" else (0.01, 0.02)
        )
        for key in frame
    }
    plan["all_zero_site_event_design"] = {
        str(bound): math.ceil(math.log(0.05) / math.log1p(-bound))
        for bound in (0.01, 0.05)
    }
    return fold, frame.groupby(level=["group_7", "region"]).mean(), plan


def main():
    d = load()
    metrics = scores(d)
    brier, macro = comparisons(metrics)
    fold, flights, plan = geography(d)
    require(
        np.allclose(fold.texture_minus_half, brier.lr_texture_fe - brier.half)
        and np.allclose(
            fold.texture_minus_geometry, brier.lr_texture_fe - brier.lr_geometry_fe
        ),
        "Paired Brier aggregation mismatch",
    )
    REPORTS.mkdir(parents=True, exist_ok=True)
    for name, tab in [
        ("models", macro),
        ("group_brier", brier),
        ("omit_vs_half", (brier.sum() - brier) / (len(brier) - 1) - 0.25),
        ("influence", fold),
        ("flights", flights),
    ]:
        tab.to_csv(REPORTS / f"dev_{name}.csv", float_format="%.10g")
    metrics.to_csv(REPORTS / "dev_metrics.csv", index=False, float_format="%.10g")
    (REPORTS / "dev_precision.json").write_text(
        json.dumps(plan, allow_nan=False, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
