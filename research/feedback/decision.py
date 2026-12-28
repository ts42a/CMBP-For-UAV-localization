"""Replay the locked one-attempt-per-pair decision experiment (protocol §5)."""

from __future__ import annotations

import csv
import hashlib
import math
from collections import Counter, defaultdict, deque
from datetime import datetime
from fractions import Fraction
from itertools import product
from statistics import mean
from typing import NamedTuple

SCENARIOS = tuple(product((100, 300, 1000), range(3)))
GROUPS = tuple(f"G{i}" for i in range(1, 8))
FLIGHTS = dict(
    zip(
        "01 02 03 04 05 06 08 09 10 11".split(),
        "G1 G1 G2 G2 G3 G4 G6 G6 G5 G7".split(),
        strict=True,
    )
)
CANDIDATES = ("update", "history")
BASELINES = ("map", "random")
SELECTORS = ("map", *CANDIDATES)
POLICIES = (*SELECTORS, "first", "second", "random", "retain")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


class Photo(NamedTuple):
    region: str
    filename: str
    num: int
    second: int


class Outcome(NamedTuple):
    accepted: int
    error: float | None
    prior_error: float

    @property
    def success(self):
        return int(self.accepted and self.error <= 100)


def photos(records):
    result = {}
    for r in records:
        region, name, num = r["region_folder"], r["filename"], int(r["num"])
        if region == "07" or (region == "06" and 93 <= num <= 184):
            continue
        require(
            region in FLIGHTS
            and region == r["flight_id"] == r["map_id"]
            and name.startswith(region + "_"),
            "manifest identity",
        )
        require((region, name) not in result, "duplicate manifest photo")
        t = datetime.fromisoformat(r["date"])
        require(t.tzinfo is None and not t.microsecond, "naive local seconds required")
        second = int((t - datetime(1970, 1, 1)).total_seconds())
        result[region, name] = Photo(region, name, num, second)
    require(len(result) == 6652, "quarantined manifest size")
    return result


def key(row):
    return row["region"], row["filename"], int(row["radius_m"]), int(row["offset_k"])


def bit(value):
    require(value in ("0", "1"), "invalid binary field")
    return int(value)


def distance(value):
    d = float(value)
    require(math.isfinite(d) and d >= 0, "invalid distance")
    return d


def outcomes(records, manifest, labels):
    table = {}
    for row in records:
        k = key(row)
        require(k not in table and k in labels, "duplicate or extra outcome")
        require(
            row["group_7"] == FLIGHTS[k[0]]
            and manifest[k[:2]].num == int(row["num"])
            and row["variant"] == "prior"
            and row["matcher_id"] == "dinov2_patch_s23",
            "outcome identity mismatch",
        )
        accepted = bit(row["accepted"])
        o = Outcome(
            accepted,
            distance(row["geodesic_error_m"]) if accepted else None,
            distance(row["truth_dist_to_center_m"]),
        )
        status = (
            "accepted_correct" if o.success else "accepted_incorrect" if accepted else "rejected"
        )
        require(
            row["outcome_primary"] == status and o.success == labels[k],
            "outcome class or P0 label mismatch",
        )
        table[k] = o
    require(table.keys() == labels.keys(), "missing outcomes")
    return table


def load(files):
    # Input hashes are checked centrally before any controlled replay.
    def rows(name):
        return csv.DictReader(files[name].read_text(encoding="utf-8-sig").splitlines())

    manifest = photos(rows("manifest"))
    grid = {(*pair, *scenario) for pair in manifest for scenario in SCENARIOS}
    labels, headline, texture = {}, {}, {}
    for row in rows("predictions"):
        if row["model"] != "M1_texture":
            continue
        k = key(row)
        require(k not in labels and k in grid, "duplicate or extra P0 forecast")
        require(row["fold"] == row["group_7"] == FLIGHTS[k[0]], "held-out fold")
        labels[k] = bit(row["label"])
        require(row["in_headline"] in ("True", "False"), "invalid pilot flag")
        eligible = row["in_headline"] == "True"
        require(headline.setdefault(k[:2], eligible) == eligible, "split pilot flag")
        if eligible:
            texture[k] = float(row["p_cal_fe"])
    require(labels.keys() == grid, "incomplete P0 grid")
    require(sum(headline.values()) == 6555 and len(texture) == 58995, "invalid nonpilot grid")
    p = {}
    for row in rows("scores"):
        k = key(row)
        require(k not in p and k in texture, "duplicate or extra P1 forecast")
        value = float(row["texture"])
        require(
            0 <= value <= 1 and abs(value - texture[k]) <= 1e-14, "locked texture forecast mismatch"
        )
        require(bit(row["label"]) == labels[k], "locked label mismatch")
        p[k] = value
    require(p.keys() == texture.keys(), "missing P1 forecast")
    original = outcomes(rows("original"), manifest, labels)
    fresh = outcomes(rows("fresh"), manifest, labels)
    require(original == fresh, "fresh acceptance, accepted error or prior distance mismatch")
    eligible = [manifest[k] for k in headline if headline[k]]
    return eligible, p, {k: fresh[k].accepted for k in p}, {k: original[k] for k in p}


def episodes(eligible):
    segments = defaultdict(list)
    for photo in eligible:
        segments[photo.region, photo.region == "06" and photo.num >= 185].append(photo)
    result = []
    for _, segment in sorted(segments.items()):
        episode = []
        for photo in sorted(segment, key=lambda x: (x.second, x.filename)):
            if episode and photo.second - episode[-1].second > 600:
                result.append(episode)
                episode = []
            episode.append(photo)
        result.append(episode)
    return result


def slot(photo, stream, mixed):
    if mixed:
        name = f"{photo.region}/{photo.filename}".encode("utf-8")
        stream = (stream + int.from_bytes(hashlib.sha256(name).digest(), "big")) % 9
    return (photo.second, (photo.region, photo.filename, *SCENARIOS[stream]))


class Choice(NamedTuple):
    first: bool
    tie: bool
    window: int


def select(pairs, policy, lag, forecast, feedback):
    """Access delayed bits only through queued keys for this policy and stream."""
    require(policy in SELECTORS and lag >= 0, "undefined selector or delay")
    pending, recent = deque(), deque(maxlen=20)
    decisions = []
    for a, b in pairs:
        if policy != "map":
            while pending and pending[0][0] < a[0] - 1:
                _, earlier_key = pending.popleft()
                recent.append(feedback[earlier_key])
        p = 0.5 if policy == "history" else forecast[a[1]]
        # Compare twice the numerator with the denominator. Subtract the
        # integer terms first to avoid rounding a near tie into a tie.
        boundary = (2 + len(recent) - 2 * sum(recent)) / 4
        decision = Choice(p >= boundary, p == boundary, len(recent))
        decisions.append(decision)
        if policy != "map":
            second, chosen_key = a if decision.first else b
            pending.append((second + lag, chosen_key))
    return decisions


class Counts(NamedTuple):
    pairs: int
    within_prior: int
    within_final: int
    attempts: int
    first_calls: int
    accepts: int
    wrong: int
    rescues: int
    spoils: int


def score(a, b, first):
    prior = int(a.prior_error <= 100) + int(b.prior_error <= 100)
    if first is None:
        return Counts(1, prior, prior, 0, 0, 0, 0, 0, 0)
    called = a if first else b
    wrong = called.accepted - called.success
    rescue = int(called.success and called.prior_error > 100)
    spoil = int(wrong and called.prior_error <= 100)
    return Counts(
        1, prior, prior + rescue - spoil, 1, int(first), called.accepted, wrong, rescue, spoil
    )


def accumulate(totals, matched, decisions, a, b):
    # One integer unit is half a pair to preserve exact random expectations.
    options = {first: score(a, b, first) for first in (True, False, None)}
    choices = {k: (v.first, v.first) for k, v in decisions.items()}
    choices.update(
        first=(True, True), second=(False, False), random=(True, False), retain=(None, None)
    )
    for name, (left, right) in choices.items():
        counts = totals[name]
        for field, x, y in zip(Counts._fields, options[left], options[right]):
            counts[field] += x + y
        if name in SELECTORS:
            counts["ties_at_half"] += 2 * int(decisions[name].tie)
        if name in CANDIDATES:
            counts["cold_pairs"] += 2 * int(decisions[name].window == 0)
    for policy, baseline in product(CANDIDATES, BASELINES):
        counts = matched[policy + "_vs_" + baseline]
        for left, right in zip(choices[policy], choices[baseline]):
            x, y = options[left], options[right]
            counts["same_choice"] += int(left == right)
            counts["final_two_more"] += int(x.within_final - y.within_final == 2)
            counts["final_two_fewer"] += int(x.within_final - y.within_final == -2)
            counts[
                "final_ties"
                if x.within_final == y.within_final
                else "final_wins"
                if x.within_final > y.within_final
                else "final_losses"
            ] += 1
            counts[
                "wrong_ties"
                if x.wrong == y.wrong
                else "wrong_fewer"
                if x.wrong < y.wrong
                else "wrong_more"
            ] += 1


def summarize(totals, matched):
    policies, comparisons = {}, {}
    for name, counts in totals.items():
        require(
            counts["within_final"] == counts["within_prior"] + counts["rescues"] - counts["spoils"],
            "final count mismatch",
        )
        require(
            counts["attempts"] == (0 if name == "retain" else counts["pairs"]),
            "pair budget mismatch",
        )
        result = {k: Fraction(v, 2) for k, v in counts.items()}
        result["final_rate"] = Fraction(counts["within_final"], 2 * counts["pairs"])
        result["wrong_rate"] = (
            Fraction(counts["wrong"], counts["attempts"]) if counts["attempts"] else None
        )
        policies[name] = result
    for field in Counts._fields:
        require(
            2 * totals["random"][field] == totals["first"][field] + totals["second"][field],
            "random expectation mismatch",
        )
    for name, counts in matched.items():
        policy, baseline = name.split("_vs_")
        a, b = totals[policy], totals[baseline]
        require(
            counts["final_wins"] + counts["final_losses"] + counts["final_ties"]
            == counts["wrong_fewer"] + counts["wrong_more"] + counts["wrong_ties"]
            == a["pairs"]
            == b["pairs"],
            "matched denominators",
        )
        require(
            counts["wrong_more"] - counts["wrong_fewer"] == a["wrong"] - b["wrong"],
            "matched wrong difference",
        )
        implied_delta = a["within_final"] - b["within_final"]
        # One pair can gain two slots by avoiding a spoil and taking a rescue.
        require(
            counts["final_wins"]
            - counts["final_losses"]
            + counts["final_two_more"]
            - counts["final_two_fewer"]
            == implied_delta,
            "matched final difference",
        )
        comparisons[name] = {
            k: Fraction(counts[k], 2)
            for k in (
                "same_choice",
                "final_wins",
                "final_ties",
                "final_losses",
                "final_two_more",
                "final_two_fewer",
                "wrong_fewer",
                "wrong_ties",
                "wrong_more",
            )
        }
    return {"policies": policies, "matched_pairs": comparisons}


def averages(groups):
    return {
        name: {
            field: mean(g[name][field] for g in groups) if value is not None else None
            for field, value in groups[0][name].items()
        }
        for name in POLICIES
    }


def compare(policies, name):
    tests = {}
    for baseline in BASELINES:
        gain = policies[name]["final_rate"] - policies[baseline]["final_rate"]
        excess = policies[name]["wrong_rate"] - policies[baseline]["wrong_rate"]
        tests[baseline] = {
            "final_gain": gain,
            "wrong_change": excess,
            "higher_final": gain > 0,
            "no_more_wrong": excess <= 0,
            "passes": gain > 0 and excess <= 0,
        }
    tests["passes"] = all(tests[b]["passes"] for b in BASELINES)
    return tests


def replay(segments, mixed, lag, forecast, feedback, truth):
    totals = {group: defaultdict(Counter) for group in (*GROUPS, "pooled")}
    matched = {group: defaultdict(Counter) for group in (*GROUPS, "pooled")}
    seen = set()
    for segment in segments:
        group = FLIGHTS[segment[0].region]
        for stream in range(9):
            slots = [slot(photo, stream, mixed) for photo in segment]
            pairs = list(zip(slots[::2], slots[1::2]))
            # Fresh queues per policy, episode and stream. No scoring input.
            choices = {p: select(pairs, p, lag, forecast, feedback) for p in SELECTORS}
            for i, ((_, k1), (_, k2)) in enumerate(pairs):
                require(k1 not in seen and k2 not in seen, "repeated attempt")
                seen.update((k1, k2))
                decisions = {p: choices[p][i] for p in SELECTORS}
                accumulate(totals[group], matched[group], decisions, truth[k1], truth[k2])
    dropped = {(*s[-1][:2], *draw) for s in segments if len(s) % 2 for draw in SCENARIOS}
    require(seen == forecast.keys() - dropped, "paired coverage mismatch")
    summaries = {}
    for group in GROUPS:
        summaries[group] = summarize(totals[group], matched[group])
        for table in (totals, matched):
            for name, counts in table[group].items():
                table["pooled"][name].update(counts)
    pooled = summarize(totals["pooled"], matched["pooled"])
    by_group = {g: summaries[g]["policies"] for g in GROUPS}
    equal = averages(list(by_group.values()))
    conditions = {}
    for name in CANDIDATES:
        full = compare(equal, name)
        per_group = {g: compare(by_group[g], name) for g in GROUPS}
        omitted = {
            g: compare(averages([p for h, p in by_group.items() if h != g]), name) for g in GROUPS
        }
        conditions[name] = dict(
            all_groups=full,
            groups=per_group,
            omit=omitted,
            passes=full["passes"] and all(x["passes"] for x in omitted.values()),
        )
    return dict(
        groups=summaries, pooled=pooled, equal_group={"policies": equal}, conditions=conditions
    )


def run(study):
    eligible, forecast, feedback, truth = load(study)
    segments = episodes(eligible)
    odd = sum(len(segment) % 2 for segment in segments)
    cohort = {
        "photos": len(eligible),
        "opportunities": len(forecast),
        "episodes": len(segments),
        "terminal_singletons_per_stream": odd,
        "dropped_opportunities": odd * 9,
        "pairs": (len(forecast) - odd * 9) // 2,
        "input_accepted": sum(feedback.values()),
        "input_success": sum(x.success for x in truth.values()),
        "groups": {
            g: {
                "episodes": sum(FLIGHTS[s[0].region] == g for s in segments),
                "dropped_opportunities": 9
                * sum(len(s) % 2 for s in segments if FLIGHTS[s[0].region] == g),
            }
            for g in GROUPS
        },
    }
    runs = {
        f"{design}_{lag}": replay(segments, design == "mixed", lag, forecast, feedback, truth)
        for design, lag in product(("fixed", "mixed"), (60, 5))
    }
    return {
        "cohort": cohort,
        "primary_run": "fixed_60",
        "primary_policy": "update",
        "runs": runs,
    }
