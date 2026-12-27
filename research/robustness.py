"""Post-hoc finite-sample bounds from published Swiss aggregates only."""

import csv
import json
from fractions import Fraction as F
from hashlib import sha256
from math import ceil
from pathlib import Path
from typing import NamedTuple


REPORTS = Path(__file__).resolve().parents[1] / "reports"
PAD = F("1e-10")  # One unit in the last published probability digit.


class Band(NamedTuple):
    n: int
    success: int
    low: F
    mean: F
    high: F


def rank_counts(bands):
    """Count guaranteed and possible concordant pairs in ascending score bands."""
    lower = upper = successes = failures = 0
    for b in bands:
        lower += b.success * failures
        failures += b.n - b.success
        upper += b.success * failures
        successes += b.success
    return {"min_wins": lower, "max_wins": upper, "pairs": successes * failures}


def excess_parts(bands, contrast):
    """Split Brier excess over 0.5 using one retrospective mean per site."""
    n = sum(b.n for b in bands)
    mean = sum(b.n * b.mean for b in bands) / n
    rate = F(sum(b.success for b in bands), n)
    level = (mean - rate) ** 2 - (F(1, 2) - rate) ** 2
    return level, -contrast - level


def ceilings(bands, contrast):
    """Upper bound on paired Brier reduction for each total success count 0..N."""
    n = sum(b.n for b in bands)
    # Remove the original successes' contribution to recover the all-zero case.
    total = n * (contrast + PAD) - sum(
        b.success * (2 * (b.low - PAD) - 1) for b in bands
    )
    yield total / n
    for b in reversed(bands):
        # The best assignment puts successes at the highest fixed scores first.
        for j in range(1, b.n + 1):
            mass = min(
                j * (b.high + PAD), b.n * (b.mean + PAD) - (b.n - j) * (b.low - PAD)
            )
            yield (total + 2 * mass - j) / n
        total += 2 * b.n * (b.mean + PAD) - b.n


def upper(x):
    return ceil(x * 10**6) / 10**6


def analyze(bands, score):
    n, s = sum(b.n for b in bands), sum(b.success for b in bands)
    accepted = score["accepted"]
    if not (
        n == score["attempts"] == 9 * score["photos"]
        and 0 < s == score["accepted_correct"] <= accepted < n
        and n == accepted + score["rejections"]
        and score["comparator_brier"] == F(1, 4)
        and not (score["ambiguous"] or score["software_failures"])
    ):
        raise ValueError("P1 and P3 must describe the same complete binary outcomes")
    if any(
        not (0 <= b.success <= b.n and b.n > 0 and 0 <= b.low <= b.mean <= b.high <= 1)
        for b in bands
    ) or any(a.high + PAD >= b.low - PAD for a, b in zip(bands, bands[1:])):
        raise ValueError(
            "Need valid, strictly separated probability bands after rounding"
        )

    top = bands[-1]
    if top.success == top.n or s + 1 == n:
        raise ValueError(
            "One extra success in the top band requires a remaining failure"
        )
    extra = bands[:-1] + [top._replace(success=top.success + 1)]

    # Mean squared error is at least squared mean error within every band.
    biases = [max(0, abs(b.mean - F(b.success, b.n)) - PAD) for b in bands]
    bounds = list(ceilings(bands, score["point_contrast"]))
    first = next((k for k, value in enumerate(bounds) if value >= 0), None)
    return {
        "attempts": n,
        "accepted": accepted,
        "successes": s,
        "auroc": rank_counts(bands),
        "one_extra_top_success": rank_counts(extra),
        "band_reweighting_reduction_upper": upper(F(1, 4) - min(biases) ** 2),
        "acceptance_count_reduction_upper": upper(max(bounds[: accepted + 1])),
        "necessary_successes_for_site_tie": first,
        "reduction_upper_below_necessary_count": upper(max(bounds[:first]))
        if first != 0
        else None,
    }


def study():
    inputs = {
        name: (REPORTS / name).read_bytes()
        for name in ("p1/evaluation.json", "p3/calibration.csv")
    }
    scores = json.loads(inputs["p1/evaluation.json"], parse_float=F)["primary"]["sites"]
    if set(scores) != {"yverdon", "vufflens"}:
        raise ValueError("Expected both frozen Swiss sites")
    table = list(csv.DictReader(inputs["p3/calibration.csv"].decode().splitlines()))
    result = {}
    parts = {}
    for name, score in scores.items():
        rows = [r for r in table if r["site"].lower() == name]
        if [int(r["band"]) for r in rows] != [1, 2, 3, 4, 5]:
            raise ValueError(f"Missing or unordered bands at {name}")
        bands = [
            Band(
                int(r["n"]),
                int(r["success"]),
                F(r["minimum"]),
                F(r["mean_probability"]),
                F(r["maximum"]),
            )
            for r in rows
        ]
        result[name] = analyze(bands, score)
        parts[name] = excess_parts(bands, score["point_contrast"])
    parts["equal_sites"] = tuple(
        sum(values) / len(scores) for values in zip(*parts.values())
    )
    return {
        "excess_brier_over_half": {
            name: {
                "site_mean": round(float(level), 9),
                "within_site": round(float(within), 9),
                "site_mean_percent": round(float(100 * level / (level + within)), 6),
            }
            for name, (level, within) in parts.items()
        },
        "source_sha256": {
            name: sha256(data).hexdigest() for name, data in inputs.items()
        },
        "sites": result,
    }


if __name__ == "__main__":
    print(json.dumps(study(), sort_keys=True, indent=2))
