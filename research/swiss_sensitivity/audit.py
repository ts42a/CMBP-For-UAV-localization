"""Verify the Swiss sensitivity summary or recompute it from sealed private ledgers."""
import argparse
import csv
from collections import Counter, defaultdict
from hashlib import sha256
import itertools
import json
from math import isclose
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVALUATION = "3add7ebe334eceee6e4b0488786fa7832fc79abfdbf36a7d7776df8208a843a8"
SITES = ("yverdon", "vufflens")
METHOD = {
    "scope": "Post hoc, conditional on two fixed surveys and their observed photographs",
    "bootstrap_unit": "Whole photograph, retaining all nine paired attempts",
    "within_site": "Sample the original number of photos with replacement",
    "across_sites": "Arithmetic mean of the two site losses in each replicate",
    "reduction": "0.25 minus texture model Brier loss",
    "site_order": list(SITES),
    "photo_order": "First appearance in the sealed adjudication ledger",
    "numpy": "2.4.6",
    "rng": "default_rng",
    "seed": 20261227,
    "replicates": 10000,
    "quantiles": [0.025, 0.975],
    "interpolation": "linear",
}


def require(condition, label):
    if not condition:
        raise ValueError(label)


def verified(path, digest):
    data = path.read_bytes()
    require(sha256(data).hexdigest() == digest, "Digest mismatch for " + path.name)
    return data.decode("utf-8")


def unique(rows, key):
    out = {}
    for row in rows:
        identity = row[key]
        require(identity and identity not in out, "Missing or duplicate key")
        out[identity] = row
    return out


def reference(root):
    data = json.loads(verified(root / "reports/p1/evaluation.json", EVALUATION))
    pred = data["receipts"]["forecasts"]
    fix = data["receipts"]["fixes"]
    cfg = json.loads(verified(root / "configs/p1_execution.json", pred["input_sha256"]))
    verified(root / "configs/p0_next_lock.json", cfg["p0_lock_sha256"])
    verified(root / "reports/p1/procedure.md", cfg["procedure_sha256"])
    verified(root / "reports/p1/map_receipt.json", cfg["map_receipt_sha256"])
    require(cfg["sites"] == list(SITES) and cfg["label_budget"] == 0 and
            cfg["endpoint_m"] == 100 and cfg["accept_rule"] == "patch_20", "Protocol")
    require(pred["sha256"] == fix["forecasts_sha256"] and
            pred["input_sha256"] == fix["input_sha256"] and
            pred["completed_utc"] < data["receipts"]["fixes_start"]["started_utc"],
            "Forecast handoff")
    return data, cfg


def photo_blocks(root, data, cfg):
    def roster(name, key):
        text = verified(root / f"build/p0_next/custody/{name}.csv", cfg[name + "_sha256"])
        return unique(csv.DictReader(text.splitlines()), key)

    def ledger(path, digest):
        lines = verified(root / "build/p1" / path, digest).splitlines()
        return unique(map(json.loads, lines), "attempt")

    photos = roster("photos", "photo")
    plan = roster("attempts", "attempt")
    forecasts = ledger("run/forecasts.jsonl", data["receipts"]["forecasts"]["sha256"])
    fixes = ledger("run/fixes.jsonl", data["receipts"]["fixes"]["sha256"])
    decisions = ledger("evaluation/adjudication.jsonl", data["private_ledger_sha256"])
    require(len(photos) == 135 and len(plan) == cfg["attempts"] == 1215 and
            plan.keys() == forecasts.keys() == fixes.keys() == decisions.keys(), "Roster")

    blocks = {site: defaultdict(dict) for site in SITES}
    successes = {site: Counter() for site in SITES}
    accepted = Counter()
    for key, obs in decisions.items():
        trial = plan[key]
        photo = trial["photo"]
        site = photos[photo]["site"]
        draw = int(trial["radius"]), int(trial["draw"])
        block = blocks[site][photo]
        require(draw not in block, "Repeated prior")
        y = int(obs["accepted"] and obs["distance_m"] <= cfg["endpoint_m"])
        require(obs["primary_labels"] == obs["sensitivity_labels"] == [y], "Label disagreement")
        p = forecasts[key]["texture"]
        require(0 <= p <= 1 and forecasts[key]["baseline"] == 0.5, "Forecast")
        block[draw] = (p - y) ** 2
        successes[site][photo] += y
        accepted[site] += obs["accepted"]
    grid = set(itertools.product((100, 300, 1000), range(3)))
    for site, group in blocks.items():
        ref = data["primary"]["sites"][site]
        require(len(group) == ref["photos"] and accepted[site] == ref["accepted"] and
                all(b.keys() == grid for b in group.values()), "Incomplete survey")
    return blocks, successes


def compute(root):
    import numpy as np

    require(np.__version__ == METHOD["numpy"], "Use the recorded NumPy version")
    data, cfg = reference(root)
    blocks, successes = photo_blocks(root, data, cfg)
    rng = np.random.default_rng(METHOD["seed"])

    def interval(x):
        return np.quantile(x, METHOD["quantiles"], method=METHOD["interpolation"]).tolist()

    def stats(value, sample):
        return dict(brier=value, brier_percentiles=interval(sample),
                    reduction=0.25-value, reduction_percentiles=interval(0.25-sample))

    rows, means, samples, omissions = {}, [], [], []
    for site in SITES:
        losses = np.array([np.mean(list(b.values())) for b in blocks[site].values()])
        n = len(losses)
        # The same indices apply to both forecasts. The baseline always scores 0.25.
        sample = losses[rng.integers(n, size=(METHOD["replicates"], n))].mean(axis=1)
        means.append(float(losses.mean()))
        samples.append(sample)
        rows[site] = dict(photos=n, any_success=sum(x > 0 for x in successes[site].values()),
                          successes=sum(successes[site].values()),
                          worse_than_half=int((losses > 0.25).sum()),
                          photo_loss_range=[float(losses.min()), float(losses.max())],
                          **stats(means[-1], sample))
        other = data["primary"]["leave_one_site_out"][site]
        other_loss = 0.25 - other["contrast_range"][0]
        omissions.extend(((losses.sum()-losses)/(n-1) + other_loss)/2)
    rows["equal_sites"] = dict(
        **stats(float(np.mean(means)), np.mean(samples, axis=0)),
        omit_one_photo_brier_range=[float(min(omissions)), float(max(omissions))],
        smallest_reweighted_brier=float(np.mean([rows[s]["photo_loss_range"][0] for s in SITES])),
    )
    return dict(evaluation_sha256=EVALUATION, method=METHOD, results=rows)


def verify(record, ref):
    """Check public algebra and frozen point values. Resampling needs private inputs."""
    def same(x, y):
        return isclose(x, y, rel_tol=0, abs_tol=1e-14)

    require(record["evaluation_sha256"] == EVALUATION and record["method"] == METHOD, "Method")
    results = record["results"]
    require(set(results) == {*SITES, "equal_sites"}, "Unexpected result set")
    for name, row in results.items():
        original = ref["equal_site"] if name == "equal_sites" else ref["sites"][name]
        require(original["ambiguous"] == 0 and
                same(row["brier"], original["texture_brier_range"][0]) and
                same(row["reduction"], original["point_contrast"]), "Frozen point estimates")
        lo, hi = row["brier_percentiles"]
        lower, upper = row["reduction_percentiles"]
        require(0 <= lo <= row["brier"] <= hi <= 1 and
                same(lower, 0.25-hi) and same(upper, 0.25-lo), "Percentile reversal")
        if name in SITES:
            floor, ceiling = row["photo_loss_range"]
            require(row["photos"] == original["photos"] == row["worse_than_half"] and
                    row["successes"] == original["accepted_correct"] and row["any_success"] == 1
                    and 0.25 < floor <= lo <= hi <= ceiling <= 1, "Photo counts or bounds")
    pair = results["equal_sites"]
    require(same(pair["brier"], sum(results[s]["brier"] for s in SITES)/2) and
            same(pair["smallest_reweighted_brier"],
                 sum(results[s]["photo_loss_range"][0] for s in SITES)/2), "Site weights")
    # Dropping the maximum or minimum loss at one site gives the two extreme changes.
    extremes = []
    for s in SITES:
        site = results[s]
        for loss in site["photo_loss_range"]:
            extremes.append(pair["brier"] + (site["brier"]-loss)/(2*(site["photos"]-1)))
    lo, hi = pair["omit_one_photo_brier_range"]
    require(same(lo, min(extremes)) and same(hi, max(extremes)), "Photo omission")


def summary(root):
    data, _ = reference(root)
    row = json.loads(verified(HERE / "summary.json", SUMMARY))
    verify(row, data["primary"])
    return row


SUMMARY = "7ca803e55c1330eaccc80d60bcde70142a7badbbd71060d6cbc69504e33a9ab8"


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=HERE.parents[1], help="Public repository root")
    cli.add_argument("--controlled", type=Path, help="Verify against the original private study")
    args = cli.parse_args()
    public = summary(args.root)
    print("Verified Swiss points, interval identities, photo bounds and influence.")
    if args.controlled:
        require(public == compute(args.controlled), "Controlled recalculation differs")
        print("Reproduced all aggregate fields from the sealed private records.")
