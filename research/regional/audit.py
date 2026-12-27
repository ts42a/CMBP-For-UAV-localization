"""Post hoc audit of fixed forecasts and geographic weighting using released summaries."""
import csv
import json
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from statistics import mean

PINS = {
    "reports/p1/dev_metrics.csv": "61e1aa2ead4f2a9a9ad97ab346722b9d574608335ec47ea3503704b06c523c2d",
    "reports/p3/calibration.csv": "613f30ec94bf1020bd8d31d7cd4d40fa9cea1dc30ed2cf84bb613bf68d56bb5b",
    "reports/p1/evaluation.json": "3add7ebe334eceee6e4b0488786fa7832fc79abfdbf36a7d7776df8208a843a8",
    "research/extension500/summary.json": "80b7c8654e82588fa18dfe7090629d8d34c48942a04494d0241cebdef3b24c98",
}


def split(p, rate, gain):
    """Gain of the batch mean vs 0.5, then incremental gain from varying predictions."""
    level = (F(1, 2) - rate)**2 - (p - rate)**2
    return level, gain - level, gain


def sensitivity(scores):
    """Sharp TV distance to a tie when one transfer between extremes suffices."""
    worst, best = min(scores, key=scores.get), max(scores, key=scores.get)
    low, high = scores[worst], scores[best]
    base = mean(scores.values())
    if high < 0:
        return None
    if base >= 0 or -base * len(scores) >= high - low:
        raise ValueError("Expected a loss with a possible tie retaining every unit")
    shift = -base / (high - low)
    rest = mean(v for k, v in scores.items() if k != worst)
    return dict(donor=worst, recipient=best, minimum_mass=shift,
                donor_share_if_others_equal=rest / (rest - low) if rest > 0 else None)


def summarize(rows):
    parts = {k: split(*v) for k, v in rows.items()}
    totals = [mean(col) for col in zip(*parts.values())]
    tie = sensitivity({k: v[-1] for k, v in parts.items()})
    return dict(units=parts, equal_weights=totals, tie=tie)


def analyze(root):
    def read(path):
        raw = (root / path).read_bytes()
        if sha256(raw).hexdigest() != PINS[path]:
            raise ValueError("Changed input " + path)
        if path.endswith(".csv"):
            return list(csv.DictReader(raw.decode().splitlines()))
        return json.loads(raw, parse_float=F)

    rows = read("reports/p1/dev_metrics.csv")
    groups = {r["id"]: (F(r["forecast"]), F(r["prevalence"]), F(1, 4) - F(r["brier"]))
              for r in rows if r["model"] == "lr_texture_fe" and r["unit"] == "group_7"}
    bands = read("reports/p3/calibration.csv")
    sites = {}
    for site, s in read("reports/p1/evaluation.json")["primary"]["sites"].items():
        n = s["attempts"]
        p = sum(int(b["n"]) * F(b["mean_probability"]) for b in bands if b["site"].lower() == site) / n
        sites[site] = p, F(s["accepted_correct"], n), s["point_contrast"]

    result = dict(columns=["level", "variation", "reduction"],
                  development=summarize(groups), swiss=summarize(sites))
    regions = read("research/extension500/summary.json")["results"]
    for matcher in ("dino", "rootsift"):
        rows = {k: (v["mean_forecast"], F(v[matcher]["correct"], v["attempts"]),
                    v["estimates"][matcher + "_brier_reduction"]["value"])
                for k, v in regions.items() if k != "equal_regions"}
        summary = result[matcher] = summarize(rows)
        if (summary["tie"]["donor"], summary["tie"]["recipient"]) != ("01", "10"):
            raise ValueError("The two matchers must share both extreme regions")
        summary["move_07_from_01_to_10"] = summary["equal_weights"][-1] + F(7, 100) * (
            rows["10"][-1] - rows["01"][-1])
    result["minimum_joint_mass"] = max(result[m]["tie"]["minimum_mass"] for m in ("dino", "rootsift"))
    return result


def render(root):
    return json.dumps(analyze(root), default=lambda v: round(float(v), 10), indent=2) + "\n"


if __name__ == "__main__":
    print(render(Path(__file__).resolve().parents[2]), end="")
