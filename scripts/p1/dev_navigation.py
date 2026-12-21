"""Retrospective selection from the quarantined Chinese development cache only."""

import hashlib
import json
import os
from pathlib import Path

if __name__ == "__main__":
    for name in ("OMP", "MKL", "OPENBLAS", "NUMEXPR"):
        os.environ[f"{name}_NUM_THREADS"] = "1"
    os.environ["VECLIB_MAXIMUM_THREADS"] = "1"

import numpy as np
import pandas as pd
from scipy.stats import t

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "build/p0/quarantine"
OUTCOMES = CACHE / "outcomes.csv"
PREDICTIONS = CACHE / "predictions/predictions.csv"
SCORES = ROOT / "build/p1/dev/locked.csv"
MANIFEST = SCORES.with_name("manifest.json")
OUT = ROOT / "build/p1/dev_navigation"
REPORT = ROOT / "reports/p1/dev_navigation.md"
KEY = ["region", "filename", "radius_m", "offset_k"]
TOLERANCES = (25, 50, 100)
BUDGETS = (25, 50, 75)
SEED = 20261220
# Exploratory benchmark only. No validated mission risk tolerance exists.
MAX_WRONG_INCREASE = 0.0


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path, fields):
    return pd.read_csv(path, usecols=KEY + fields, dtype={"region": str})


def check_scores(rows, scores):
    cols = ["geometry", "texture"]
    require(len(rows) == len(scores), "Unexpected number of forecasts")
    joined = rows.merge(scores, on=KEY, validate="1:1", suffixes=("", "_check"))
    require(len(joined) == len(rows), "Forecast keys differ")
    require((joined.label == joined.label_check).all(), "Forecast labels differ")
    require(
        joined[cols].ge(0).all().all() and joined[cols].le(1).all().all(),
        "Invalid probabilities",
    )
    require(
        np.allclose(joined.texture, joined.p_cal_fe, rtol=0, atol=1e-6),
        "Texture forecast differs from P0",
    )
    return joined.sort_values(KEY).reset_index(drop=True)


def load():
    manifest = json.loads(MANIFEST.read_text())
    require(
        digest(SCORES) == manifest["outputs"]["locked.csv"],
        "Forecast digest differs from development manifest",
    )
    require(
        digest(OUTCOMES)
        == "4fecf6bcc4888984b1ebf57d962c62bca78f448564e082f864e20d7faf106724",
        "Changed quarantine outcomes",
    )
    require(
        digest(PREDICTIONS)
        == "170e8c18a6f87ade9c4984b0c6d904c4d6fb9b50ae6dc4228500bc4c23e2ef5d",
        "Changed quarantine predictions",
    )
    x = read(
        OUTCOMES,
        [
            "group_7",
            "accepted",
            "truth_dist_to_center_m",
            "geodesic_error_m",
            "runtime_s",
            "frame_setup_s",
        ],
    )
    y = read(
        PREDICTIONS, ["group_7", "fold", "model", "label", "in_headline", "p_cal_fe"]
    )
    y = y[y.model == "M1_texture"]
    require((y.fold == y.group_7).all(), "Unexpected held-out group")
    rows = x.merge(y, on=KEY + ["group_7"], validate="1:1")
    require(len(rows) == len(x) == len(y) == 59868, "Incomplete cache")
    rows = rows[rows.in_headline].copy()
    require(
        len(rows) == 58995 and rows.groupby(KEY[:2]).size().eq(9).all(),
        "Unexpected non-pilot development cohort",
    )
    require(
        rows.radius_m.isin([100, 300, 1000]).all()
        and rows.offset_k.isin([0, 1, 2]).all(),
        "Unexpected perturbation",
    )
    a = rows.accepted.eq(1)
    require(
        rows.accepted.isin([0, 1]).all()
        and rows.loc[a, "geodesic_error_m"].ge(0).all(),
        "Missing decision or accepted location",
    )
    require((a & rows.geodesic_error_m.le(100)).eq(rows.label).all(), "Label mismatch")
    require(rows.truth_dist_to_center_m.ge(0).all(), "Missing prior")
    return check_scores(rows, read(SCORES, ["label", "geometry", "texture"]))


def selections(frame):
    """Create masks without consulting errors, labels or acceptance."""
    n = len(frame)
    yield "site", 0, "never", np.zeros(n, dtype=bool)
    yield "site", 100, "always", np.ones(n, dtype=bool)
    tie = np.random.default_rng(SEED).permutation(n)
    scores = {
        "random": np.zeros(n),
        "geometry": frame.geometry.to_numpy(),
        "texture": frame.texture.to_numpy(),
        "radius": frame.radius_m.to_numpy(),
    }
    for mode, strata in [
        ("site", ["group_7"]),
        ("scenario", ["group_7", "radius_m", "offset_k"]),
    ]:
        sets = frame.groupby(strata, sort=True).indices.values()
        for policy, score in scores.items():
            if mode == "scenario" and policy == "radius":
                continue
            orders = [idx[np.lexsort((tie[idx], -score[idx]))] for idx in sets]
            for budget in BUDGETS:
                take = np.zeros(n, dtype=bool)
                for order in orders:
                    take[order[: len(order) * budget // 100]] = True
                yield mode, budget, policy, take


def rate(a, b):
    return a / b if b else np.nan


def evaluate(rows, take):
    """Calculate historical costs and threshold metrics on the same opportunity set."""
    prior = rows.truth_dist_to_center_m.to_numpy()
    fix = rows.geodesic_error_m.to_numpy()
    update = take & rows.accepted.to_numpy(dtype=bool)
    final = np.where(update, fix, prior)
    require(np.isfinite(final).all(), "Missing final error")
    n, tried, used = len(rows), int(take.sum()), int(update.sum())
    attempted = rows.iloc[take]
    setup = attempted.drop_duplicates(KEY[:2]).frame_setup_s.sum()
    cost = (attempted.runtime_s.sum() + setup) / n
    separate = (attempted.runtime_s.sum() + attempted.frame_setup_s.sum()) / n
    p50, p95 = np.quantile(final, [0.5, 0.95])
    for limit in TOLERANCES:
        before, after = prior <= limit, final <= limit
        correct = update & after
        rescued = int((~before & after).sum())
        spoiled = int((before & ~after).sum())
        wrong = used - int(correct.sum())
        require(after.sum() == before.sum() + rescued - spoiled, "Fallback accounting")
        yield dict(
            tolerance_m=limit,
            opportunities=n,
            attempts=tried,
            accepts=used,
            attempt_rate=tried / n,
            update_rate=used / n,
            prior_rate=before.mean(),
            final_rate=after.mean(),
            rescues=rescued,
            spoiled=spoiled,
            wrong=wrong,
            wrong_per_attempt=rate(wrong, tried),
            precision=rate(used - wrong, used),
            increased_error=int((final > prior).sum()),
            correct_but_worse=int((correct & (fix > prior)).sum()),
            correct_at_r100=int((correct & rows.radius_m.eq(100).to_numpy()).sum()),
            worse_correct_at_r100=int(
                (correct & (fix > prior) & rows.radius_m.eq(100).to_numpy()).sum()
            ),
            median_m=p50,
            p95_m=p95,
            historical_seconds_per_opportunity=cost,
            separate_setup_seconds_per_opportunity=separate,
        )


def curves(rows):
    subsets = {"pooled": np.arange(len(rows))}
    subsets.update(rows.groupby("group_7").indices)
    records = []
    for match, budget, policy, take in selections(rows):
        for site, idx in subsets.items():
            for record in evaluate(rows.iloc[idx], take[idx]):
                if policy in {"geometry", "texture"}:
                    for ms in (1, 10, 100):
                        record[f"seconds_with_{ms}ms_overhead"] = (
                            record["historical_seconds_per_opportunity"] + ms / 1000
                        )
                records.append(
                    dict(
                        match=match,
                        budget_pct=budget,
                        policy=policy,
                        site=site,
                        **record,
                    )
                )
    return pd.DataFrame(records)


def paired(group):
    """Descriptive site contrasts. Shared training weakens independent inference."""
    by = {name: x.set_index("site").sort_index() for name, x in group.groupby("policy")}
    tex, geo = by["texture"], by["geometry"]
    require(
        len(tex) == 7 and all(x.attempts.equals(tex.attempts) for x in by.values()),
        "Missing group or unequal budget",
    )
    delta = tex.final_rate - geo.final_rate
    wrong = tex.wrong_per_attempt - geo.wrong_per_attempt
    require(np.isfinite(wrong).all(), "Missing attempted group")
    upper = wrong.mean() + t.ppf(0.95, len(wrong) - 1) * wrong.sem()
    loo = (delta.sum() - delta) / (len(delta) - 1)
    return dict(
        final_delta=delta.mean(),
        wrong_delta=wrong.mean(),
        wrong_upper95=upper,
        wrong_limit=MAX_WRONG_INCREASE,
        min_leave_one_out=loo.min(),
        max_leave_one_out=loo.max(),
        **{f"without_{name}": value for name, value in loo.items()},
    )


def comparisons(table):
    sites = table[(table.site != "pooled") & table.budget_pct.isin(BUDGETS)]
    keys = ["match", "budget_pct", "tolerance_m"]
    return pd.DataFrame(
        [dict(zip(keys, index)) | paired(group) for index, group in sites.groupby(keys)]
    )


def pct(value):
    return f"{100 * value:.2f}" if np.isfinite(value) else "—"


def random_reference(table):
    """Exact moments under independent simple random sampling within each site."""
    always = table[(table.site != "pooled") & (table.policy == "always")]
    records = []
    for limit, data in always.groupby("tolerance_m"):
        # Gain has value 1 for a rescue, -1 for a spoil and zero otherwise.
        n = data.opportunities.to_numpy()
        positive = data.rescues.to_numpy()
        negative = data.spoiled.to_numpy()
        gain = (positive - negative) / n
        variance = (positive + negative - n * gain**2) / (n - 1)
        for budget in BUDGETS:
            k = n * budget // 100
            means = data.prior_rate.to_numpy() + k * gain / n
            variances = k * (1 - k / n) * variance / n**2
            records.append(
                dict(
                    budget_pct=budget,
                    tolerance_m=limit,
                    pooled_mean=np.average(means, weights=n),
                    pooled_sd=np.sqrt(np.sum(n**2 * variances)) / n.sum(),
                    macro_mean=means.mean(),
                    macro_sd=np.sqrt(variances.sum()) / len(n),
                )
            )
    return pd.DataFrame(records)


def report(table, pairs, random, rows):
    counts = rows.groupby("group_7").geometry.nunique()
    constant = ", ".join(counts.index[counts == 1])
    pooled = table[(table.site == "pooled") & (table.match == "site")]
    always = pooled[pooled.policy == "always"].set_index("tolerance_m")
    baseline = always.loc[100]
    contrast = pairs[
        (pairs.match == "site") & (pairs.budget_pct == 50) & (pairs.tolerance_m == 100)
    ].iloc[0]
    lines = [
        "# Navigation with simulated priors on Chinese development flights",
        "",
        "**Exploratory replay only.** In the half-budget example at 100 m, adding texture to geometry "
        f"changed the average across seven groups by {pct(contrast.final_delta)} percentage points. Omitting one group "
        "can reverse the sign. Prioritizing the largest search radii gave a higher pooled success "
        "rate than texture but more than twice the rate of wrong fixes per attempt and higher matcher cost. "
        "The evidence does not establish a safe or consistently useful selection policy. "
        "The Swiss pair and its frozen transfer decision are separate.",
        "",
        "The task is a single coarse position update. A 100 m radius represents a hypothetical search for "
        "the correct neighbourhood and matches the training target. The 25 and 50 m thresholds show "
        "sensitivity to tighter requirements. Errors refer to the supplied coordinates, whose uncertainty "
        "remains unresolved. None of these thresholds is a validated operating tolerance.",
        "",
        "Flight 07 was already excluded. Quarantining the 92 disputed flight 06 photos leaves 6,652. "
        "Removing 97 pilot photos leaves 6,555 photos and "
        "58,995 opportunities in seven geographic groups. Each photo contributes three offsets at "
        "each of three search radii. This differs from earlier totals that include quarantined photos. "
        "These decisions use simulated priors without propagation, persistent drift or bias.",
        "",
        "## Prior fallback",
        "",
        "Only an attempted, accepted fix replaces the prior. Both skips and rejections retain the prior. "
        "Use the recorded distances with inclusive limits. Five accepted G7 fixes lie exactly at 25.000 m "
        "at recorded precision. No accepted fixes tie at 50 or 100 m. A rescue crosses into tolerance and a spoil crosses out. Precision uses accepted fixes only. "
        "Wrong fixes per attempt include every attempted rejection in the denominator.",
        "",
        "| Limit (m) | Prior within (%) | Always within (%) | Rescues | Spoils | Wrong | Wrong/attempt (%) | Precision (%) |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for limit, r in always.iterrows():
        lines.append(
            f"| {limit} | {pct(r.prior_rate)} | {pct(r.final_rate)} | {r.rescues:,} | "
            f"{r.spoiled:,} | {r.wrong:,} | {pct(r.wrong_per_attempt)} | {pct(r.precision)} |"
        )
    lines.extend(
        [
            "",
            f"At a search radius of 100 m, {baseline.worse_correct_at_r100:,} of "
            f"{baseline.correct_at_r100:,} accepted fixes within 100 m increased error. "
            "A forecast of accepted success therefore measures only part of the value of an attempt.",
            "",
            "## Equal attempt budgets",
            "",
            "Rank all opportunities within each group before replay. Use the top fraction rounded down, "
            "with the same permutation for random selection and ties (seed 20261220). Geometry and texture "
            "rank by decreasing source-calibrated logistic probability of acceptance within 100 m. "
            "Texture adds map texture to search geometry. The radius rule prioritizes the largest search "
            "radius to target uncertain priors. Choices use no measured errors. The rankings stay fixed "
            "across tolerances. This batch comparison needs the entire candidate list and cannot establish "
            "online performance. The random result is one draw. "
            f"In {constant} the calibrated geometry score is constant within each group, so the "
            "tie rule reproduces random selection exactly.",
            "",
            "Pooled percentages below weight opportunities equally. The error quantiles include all final estimates. "
            "Update coverage counts accepted fixes per opportunity. Rescues, spoils, wrong fixes and precision "
            "use 100 m. Dashes mark undefined ratios.",
            "",
            "| Budget (%) | Rule | Attempts | Updates (%) | Within 25 m (%) | Within 50 m (%) | Within 100 m (%) | Rescues / spoils | Wrong/attempt (%) | Precision (%) | Median / p95 (m) |",
            "|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for (budget, policy), data in pooled.groupby(["budget_pct", "policy"]):
        r = data[data.tolerance_m == 100].iloc[0]
        cells = " | ".join(pct(v) for v in data.sort_values("tolerance_m").final_rate)
        lines.append(
            f"| {budget} | {policy} | {r.attempts:,} | {pct(r.update_rate)} | {cells} | "
            f"{r.rescues:,} / {r.spoiled:,} | {pct(r.wrong_per_attempt)} | "
            f"{pct(r.precision)} | {r.median_m:.1f} / {r.p95_m:.1f} |"
        )
    reference = random[(random.tolerance_m == 100) & (random.budget_pct == 50)].iloc[0]
    lines.extend(
        [
            "",
            "For the half budget at 100 m the exact expected pooled result under random selection is "
            f"{pct(reference.pooled_mean)}% with a standard deviation of {pct(reference.pooled_sd)} "
            "percentage points. This uses the finite population variance of gains (+1 for a rescue, "
            "−1 for a spoil and zero otherwise) under sampling without replacement within groups. "
            "It measures selection randomness on these fixed opportunities only.",
            "",
            "## Variation across geographic groups",
            "",
            "Each difference subtracts geometry from texture and weights groups equally. Positive final "
            "differences favour texture. Positive wrong-fix differences favour geometry. Scenario matching "
            "also fixes the quota within each radius and offset index so policies cannot exploit differences "
            "in the mix of radii. All nine rows of a photo remain together for uncertainty and influence "
            "calculations. Omission changes the mean of fixed scores without refitting the forecasts.",
            "",
            "As a post hoc risk screen, use zero additional wrong accepts per attempt. The upper limit "
            "is the mean paired difference plus the one-sided 95% Student t critical value with six degrees "
            "of freedom times the standard error over seven groups. All upper limits exceed zero. "
            "The calculation assumes independent, approximately normal group differences. Shared training "
            "flights, few groups and rare events weaken that assumption. These pointwise summaries cannot "
            "provide a safety guarantee or a prospectively frozen margin.",
            "",
            "| Match | Budget (%) | Limit (m) | Final difference (pp) | Omit one group (pp) | Wrong difference (pp) | Upper limit (pp) |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for r in pairs.itertuples():
        lines.append(
            f"| {r.match} | {r.budget_pct} | {r.tolerance_m} | {pct(r.final_delta)} | "
            f"{pct(r.min_leave_one_out)} to {pct(r.max_leave_one_out)} | "
            f"{pct(r.wrong_delta)} | {pct(r.wrong_upper95)} |"
        )
    half = table[
        (table.budget_pct == 50) & (table.tolerance_m == 100) & (table.match == "site")
    ]
    lines.extend(
        [
            "",
            "At half the attempts and 100 m, the final percentage within tolerance varies by site. "
            "G2 contains the historical localizer development region.",
            "",
            "| Group | Attempts | Random (%) | Radius (%) | Geometry (%) | Texture (%) | Texture minus geometry (pp) |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for site, data in half[half.site != "pooled"].groupby("site"):
        r = data.set_index("policy").final_rate
        lines.append(
            f"| {site} | {data.attempts.iloc[0]:,} | {pct(r['random'])} | {pct(r.radius)} | "
            f"{pct(r.geometry)} | {pct(r.texture)} | {pct(r.texture - r.geometry)} |"
        )
    lines.extend(
        [
            "",
            "## Cost sensitivity",
            "",
            "The amortized estimate counts recorded matcher seconds for attempted rows plus one setup per "
            "photo with any attempt. The separate estimate charges the full setup for every attempted draw. "
            "Earlier calls may have warmed the matcher cache in both estimates. Both exclude feature extraction, "
            "prediction and ranking. The last three columns add hypothetical total forecast overhead to the "
            "amortized estimate for every opportunity, including skipped ones. See the separate "
            "[forecast timing experiment](dev_models.md#forecast-overhead) for measured overhead. "
            "Attempt budgets do not equalize time.",
            "",
            "| Rule at 50% | Separate s/opportunity | Amortized s/opportunity | Add 1 ms | Add 10 ms | Add 100 ms |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for r in half[half.site == "pooled"].itertuples():
        vals = [getattr(r, f"seconds_with_{ms}ms_overhead") for ms in (1, 10, 100)]
        added = " | ".join(f"{v:.4f}" if np.isfinite(v) else "—" for v in vals)
        lines.append(
            f"| {r.policy} | {r.separate_setup_seconds_per_opportunity:.4f} | {r.historical_seconds_per_opportunity:.4f} | {added} |"
        )
    costs = (
        half[half.site == "pooled"]
        .set_index("policy")
        .historical_seconds_per_opportunity
    )
    lines.extend(
        [
            "",
            f"At this budget, {1000 * (costs.geometry - costs.texture):.2f} ms of extra texture overhead per "
            "opportunity relative to geometry would erase its apparent amortized time advantage. "
            "With separate setups, texture already costs more before charging for forecasting.",
            "",
            "## Reproduction",
            "",
            "After generating `build/p1/dev/locked.csv`, run `.venv/bin/python -B -m scripts.p1.dev_navigation`. "
            "The script checks both forecasts against the development file digest and each key, label "
            "and calibrated texture score against the quarantined P0 cache "
            "within an absolute probability tolerance of 0.000001. It fits no models and runs no localization. "
            "`build/p1/dev_navigation/curves.csv` contains all pooled and group outcomes and cost scenarios. "
            "`paired.csv` gives contrasts and each omitted-group mean. `random.csv` gives exact random "
            "selection moments under site quotas. `inputs.sha256` records input identities.",
        ]
    )
    return "\n".join(lines) + "\n"


def main():
    rows = load()
    table = curves(rows)
    pairs = comparisons(table)
    random = random_reference(table)
    text = report(table, pairs, random, rows)
    OUT.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT / "curves.csv", index=False)
    pairs.to_csv(OUT / "paired.csv", index=False)
    random.to_csv(OUT / "random.csv", index=False)
    (OUT / "inputs.sha256").write_text(
        "".join(
            f"{digest(p)}  {p.relative_to(ROOT)}\n"
            for p in (OUTCOMES, PREDICTIONS, SCORES)
        )
    )
    REPORT.write_text(text)
    print(
        f"Scored {len(rows)} development opportunities. See {REPORT.relative_to(ROOT)}"
    )


if __name__ == "__main__":
    main()
