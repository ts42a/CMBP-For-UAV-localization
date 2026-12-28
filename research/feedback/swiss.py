"""Separate post hoc replay of the already evaluated Swiss surveys. Emit aggregates only."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from itertools import product
from statistics import fmean
from typing import NamedTuple

SITES = ("yverdon", "vufflens")
SCENARIOS = tuple(product((100, 300, 1000), range(3)))
US = 1_000_000
PRIMARY = 60
CONTROLS = ("map", "source", "recent", "cumulative", "elapsed")
PAIRS = ("map", "update", "recent", "first", "second", "random", "keep")


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def unique(records, field):
    result = {}
    for row in records:
        require(row[field] not in result, "duplicate " + field)
        result[row[field]] = row
    return result


class Exposure(NamedTuple):
    time: int
    p: float
    accepted: bool


class Outcome(NamedTuple):
    y: int
    prior_inside: bool


def load(files, rates):
    from pyproj import Geod

    raw = {
        key: files[key].read_bytes().decode()
        for key in (
            "ledger.csv",
            "strict.csv",
            "photos.csv",
            "attempts.csv",
            "forecasts.jsonl",
            "adjudication.jsonl",
            "evaluation.json",
            "p1_execution.json",
        )
    }

    def table(name):
        return csv.DictReader(io.StringIO(raw[name + ".csv"]))

    def ledger(name):
        return unique(map(json.loads, raw[name + ".jsonl"].splitlines()), "attempt")

    ev = json.loads(raw["evaluation.json"])
    cfg = json.loads(raw["p1_execution.json"])
    for name, digest in [
        ("forecasts.jsonl", ev["receipts"]["forecasts"]["sha256"]),
        ("adjudication.jsonl", ev["private_ledger_sha256"]),
        ("photos.csv", cfg["photos_sha256"]),
        ("attempts.csv", cfg["attempts_sha256"]),
        ("p1_execution.json", ev["receipts"]["forecasts"]["input_sha256"]),
    ]:
        require(hashlib.sha256(raw[name].encode()).hexdigest() == digest, "P1 digest")
    meta = {}
    for name, flag, site, count in (
        ("ledger", "eligible", "yverdon", 25),
        ("strict", "strict_holdout", "vufflens", 110),
    ):
        rows = unique((r for r in table(name) if r[flag] == "1"), "sha256")
        times = set()
        for sha, row in rows.items():
            t = row["capture_utc"]
            require(t.endswith("Z") and row["site"] == site, "UTC or site")
            ts = datetime.fromisoformat(t[:-1] + "+00:00")
            us = (ts - datetime(1970, 1, 1, tzinfo=timezone.utc)) // timedelta(microseconds=1)
            require(us not in times and sha not in meta, "ambiguous exposure")
            times.add(us)
            meta[sha] = site, us
        require(len(times) == count, "unexpected site size")
    photos = unique(table("photos"), "photo")
    require(
        len(photos) == len(meta) and {x["source_sha256"] for x in photos.values()} == set(meta),
        "digest join",
    )
    grid = unique(table("attempts"), "attempt")
    pred, judge = ledger("forecasts"), ledger("adjudication")
    require(len(grid) == 1215 and grid.keys() == pred.keys() == judge.keys(), "attempt join")
    geod = Geod(ellps="WGS84")
    streams = defaultdict(dict)
    truth = {}
    for key, trial in grid.items():
        photo = photos[trial["photo"]]
        site, time = meta[photo["source_sha256"]]
        r, draw = int(trial["radius"]), int(trial["draw"])
        record, label = pred[key], judge[key]
        bit, p = label["accepted"], record["texture"]
        (y,) = label["primary_labels"]
        require(site == photo["site"] and (r, draw) in SCENARIOS, "bad scenario")
        require(
            record["baseline"] == 0.5 and 0 < p < 1 and type(bit) is bool, "bad forecast or bit"
        )
        require(y in (0, 1) and y <= bit and label["sensitivity_labels"] == [y], "unstable outcome")
        require(time not in streams[site, r, draw], "duplicate trial")
        streams[site, r, draw][time] = Exposure(time, p, bit)
        dist = geod.inv(
            float(trial["longitude"]),
            float(trial["latitude"]),
            float(photo["longitude"]),
            float(photo["latitude"]),
        )[2]
        require(0 <= dist < float("inf"), "invalid prior")
        truth[site, r, draw, time] = Outcome(y, dist <= 100)
    for site in SITES:
        target = {t for s, t in meta.values() if s == site}
        expected = ev["primary"]["sites"][site]
        outcomes = []
        for r, d in SCENARIOS:
            track = streams[site, r, d]
            require(track.keys() == target, "incomplete scenario")
            for t, x in track.items():
                outcomes.append((x, truth[site, r, d, t].y))
        require(
            sum(x.accepted for x, y in outcomes) == expected["accepted"]
            and sum(y for x, y in outcomes) == expected["accepted_correct"]
            and abs(fmean((x.p - y) ** 2 for x, y in outcomes) - expected["texture_brier_range"][0])
            < 1e-13,
            "sealed outcome mismatch",
        )
    return (
        streams,
        truth,
        rates["equal_source"]["probability"],
        rates["pooled_with_pilots"]["probability"],
    )


def episodes(track):
    part = []
    for t in sorted(track):
        if part and t - part[-1].time > 600 * US:
            yield part
            part = []
        part.append(track[t])
    if part:
        yield part


def forecast(t, p, calls, lag, source, pooled):
    # Only earlier attempted calls from this scenario can appear in calls.
    bits = [bit for when, bit in calls if when + lag * US < t - US]
    window = bits[-20:]
    s, n = sum(window), len(window)
    return n, dict(
        map=p,
        half=0.5,
        source=source,
        pooled=pooled,
        zero=0.0,
        update=(2 * p + s) / (2 + n),
        recent=(1 + s) / (2 + n),
        cumulative=(1 + sum(bits)) / (2 + len(bits)),
        source_update=(2 * source + s) / (2 + n),
        elapsed=2 * p / (2 + n),
    )


def replay(streams, lag, source, pooled):
    predicted = {}
    for stream, track in streams.items():
        for seq in episodes(track):
            calls = []
            for x in seq:
                predicted[(*stream, x.time)] = forecast(x.time, x.p, calls, lag, source, pooled)
                calls.append((x.time, x.accepted))
    return predicted


def choose(seq, policy):
    calls, decisions = [], {}
    for a, b in zip(seq[::2], seq[1::2]):
        if policy in ("map", "update", "recent"):
            _, values = forecast(a.time, a.p, calls, PRIMARY, 0, 0)
            first = int(values[policy] >= 0.5)
        else:
            first = {"first": 1, "second": 0, "keep": 0, "random": 0.5}[policy]
        decisions[a.time] = first
        decisions[b.time] = 0 if policy == "keep" else 1 - first
        if policy in ("map", "update", "recent"):
            x = a if first else b
            calls.append((x.time, x.accepted))
    return decisions


def policy_metrics(streams, truth):
    out = {}
    for site in SITES:
        out[site] = {}
        for policy in PAIRS:
            calls = rescued = spoiled = wrong = prior = total = 0
            for stream, track in streams.items():
                if stream[0] != site:
                    continue
                for seq in episodes(track):
                    for t, weight in choose(seq, policy).items():
                        y, good = truth[(*stream, t)]
                        bit = track[t].accepted
                        total += 1
                        prior += good
                        calls += weight
                        wrong += weight * (bit - y)
                        rescued += weight * (y and not good)
                        spoiled += weight * (bit and not y and good)
            final = prior + rescued - spoiled
            require(calls * 2 == total or policy == "keep", "budget")
            out[site][policy] = dict(
                positions=total,
                calls=calls,
                prior=prior,
                within=final,
                rescues=rescued,
                spoils=spoiled,
                wrong=wrong,
                final_rate=final / total,
                wrong_rate=wrong / calls if calls else None,
            )
    out["equal_site"] = {}
    for k in PAIRS:
        out["equal_site"][k] = {
            m: fmean(out[s][k][m] for s in SITES) if out[SITES[0]][k][m] is not None else None
            for m in ("final_rate", "wrong_rate")
        }
    out["pass"] = all(
        rows["update"]["final_rate"] > rows[k]["final_rate"]
        and rows["update"]["wrong_rate"] <= rows[k]["wrong_rate"]
        for rows in out.values()
        for k in ("map", "random")
    )
    return out


def score(pred, truth):
    report = {}
    methods = list(next(iter(pred.values()))[1])
    for site in SITES:
        cells = {}
        for stage, hit in [
            ("all", lambda n: True),
            ("cold", lambda n: n == 0),
            ("partial", lambda n: 0 < n < 20),
            ("full", lambda n: n == 20),
        ]:
            sample = [k for k, (n, _) in pred.items() if k[0] == site and hit(n)]
            losses = (
                {m: fmean((pred[k][1][m] - truth[k].y) ** 2 for k in sample) for m in methods}
                if sample
                else {}
            )
            cells[stage] = dict(count=len(sample), loss=losses)
        report[site] = cells
    report["equal_site"] = {m: fmean(report[s]["all"]["loss"][m] for s in SITES) for m in methods}
    return report


def gap(a, b, y):
    return (a - y) ** 2 - (b - y) ** 2


def influence(pred, streams, truth, a, b):
    # Fix all historical predictions. Reweight scores only.
    checks, loo, without, all_gaps = {}, [], [], {}
    for site in SITES:
        by_photo, positive = defaultdict(list), set()
        lower, upper = [], []
        for key, (_, values) in pred.items():
            if key[0] != site:
                continue
            t = key[-1]
            y = truth[key].y
            if y:
                positive.add(t)
            by_photo[t].append(gap(values[a], values[b], y))
            possible = [
                gap(values[a], values[b], i) for i in range(1 + streams[key[:-1]][t].accepted)
            ]
            lower.append(min(possible))
            upper.append(max(possible))
        require(
            len(positive) == 1 and all(len(v) == 9 for v in by_photo.values()),
            "unexpected clusters",
        )
        avg = {t: fmean(vals) for t, vals in by_photo.items()}
        all_gaps[site] = avg
        checks[site] = dict(
            gap=fmean(avg.values()),
            wins_for_second=sum(z > 0 for z in avg.values()),
            ties=sum(z == 0 for z in avg.values()),
            n=len(avg),
            label_bounds=[fmean(lower), fmean(upper)],
            without_positive=fmean(v for t, v in avg.items() if t not in positive),
        )
        without.append(checks[site]["without_positive"])
    for site, other in (SITES, SITES[::-1]):
        avg = all_gaps[site]
        omitted = [fmean(z for t, z in avg.items() if t != removed) for removed in avg]
        checks[site]["omit_one"] = [min(omitted), max(omitted)]
        loo.extend((value + checks[other]["gap"]) / 2 for value in omitted)
    checks["equal_site"] = dict(
        gap=fmean(checks[s]["gap"] for s in SITES),
        label_bounds=[fmean(checks[s]["label_bounds"][i] for s in SITES) for i in (0, 1)],
        omit_one=[min(loo), max(loo)],
        without_both=fmean(without),
    )
    return checks


def run(files, rates):
    streams, truth, source, pooled = load(files, rates)
    delays, comparisons = {}, {}
    for lag in (PRIMARY, 0, 5, 300):
        predictions = replay(streams, lag, source, pooled)
        delays[str(lag)] = score(predictions, truth)
        if lag == PRIMARY:
            for a, b in [(k, "update") for k in CONTROLS] + [("map", "source")]:
                comparisons[a + "_minus_" + b] = influence(predictions, streams, truth, a, b)
    gates = {
        m: all(
            delays[str(PRIMARY)][s]["all"]["loss"]["update"]
            < delays[str(PRIMARY)][s]["all"]["loss"][m]
            for s in SITES
        )
        for m in CONTROLS
    }
    return dict(
        forecast=delays,
        improved_both=gates,
        diagnostics=comparisons,
        decisions=policy_metrics(streams, truth),
    )
