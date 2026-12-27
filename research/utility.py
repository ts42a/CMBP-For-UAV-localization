"""Post-hoc wrong-fix cost intervals for the fixed P1 development replay."""

import csv
import sys
from fractions import Fraction as F
from itertools import chain, product
from pathlib import Path


P1 = Path(__file__).resolve().parents[1] / "reports/p1"
GROUPS = tuple(f"G{i}" for i in range(1, 8))
CELLS = tuple(product((25, 50, 75), (25, 50, 100)))


def interval(deltas):
    """Intersect gain - cost * wrong > 0 for every pair, with cost >= 0."""
    low, high = None, None
    for gain, wrong in deltas:
        if wrong > 0:
            limit = F(gain, wrong)
            high = limit if high is None else min(high, limit)
        elif wrong < 0:
            limit = F(gain, wrong)
            low = limit if low is None else max(low, limit)
        elif gain <= 0:
            return "empty"
    if high is not None and high <= max(0, low or 0):
        return "empty"
    left = "[0" if low is None or low < 0 else f"({low}"
    return f"{left},{high if high is not None else 'inf'})"


def load():
    curves = {}
    with (P1 / "dev_curves.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            if row["site"] == "pooled":
                continue
            key = (
                row["match"],
                int(row["budget_pct"]),
                int(row["tolerance_m"]),
                row["site"],
                row["policy"],
            )
            if key in curves or row["site"] not in GROUPS:
                raise ValueError(f"Unexpected replay row {key}")
            curves[key] = row
    return curves


def counts(row, n, k):
    if (int(row["opportunities"]), int(row["attempts"])) != (n, k):
        raise ValueError("Unequal denominators or attempt counts")
    return int(row["rescues"]) - int(row["spoiled"]), int(row["wrong"])


def comparisons(curves, match, budget, tolerance, group):
    full = curves["site", 100, tolerance, group, "always"]
    n = int(full["opportunities"])
    strata = 9 if match == "scenario" else 1
    k = strata * ((n // strata) * budget // 100)
    if n % 9:
        raise ValueError("Expected nine opportunities per photo")

    # Uniform selection without replacement has the same inclusion chance in each stratum.
    expected = tuple(F(k, n) * value for value in counts(full, n, n))
    key = match, budget, tolerance, group
    gain, wrong = counts(curves[key + ("texture",)], n, k)
    rivals = [counts(curves[key + ("geometry",)], n, k), expected]
    if match == "site":
        rivals.append(counts(curves[key + ("radius",)], n, k))
    rivals.append((0, 0))  # Separate outside option of keeping the prior.
    return n, [(gain - g, wrong - w) for g, w in rivals]


def aggregate(groups, weighting, omit):
    # Common positive divisors cancel when testing signs.
    by_group = []
    for name, (n, deltas) in groups.items():
        if name != omit:
            scale = F(1, n) if weighting == "equal" else F(1)
            by_group.append([(gain * scale, wrong * scale) for gain, wrong in deltas])
    return [
        (sum(g for g, _ in column), sum(w for _, w in column))
        for column in zip(*by_group)
    ]


def table():
    curves = load()
    yield [
        "quota",
        "budget_pct",
        "tolerance_m",
        "weight",
        "also_beat_prior",
        "full",
        *[f"omit_{g}" for g in GROUPS],
        "common",
    ]
    for match, (budget, tolerance) in product(("site", "scenario"), CELLS):
        groups = {g: comparisons(curves, match, budget, tolerance, g) for g in GROUPS}
        for weighting in ("equal", "pooled"):
            margins = [aggregate(groups, weighting, omit) for omit in (None, *GROUPS)]
            for prior in (False, True):
                sets = margins if prior else [m[:-1] for m in margins]
                yield [
                    match,
                    budget,
                    tolerance,
                    weighting,
                    prior,
                    *map(interval, sets),
                    interval(chain.from_iterable(sets)),
                ]


if __name__ == "__main__":
    csv.writer(sys.stdout, lineterminator="\n").writerows(table())
