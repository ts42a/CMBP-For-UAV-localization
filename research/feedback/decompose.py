"""Post hoc Brier decomposition for the locked fixed-stream, 60 s replay."""

from __future__ import annotations

import replay
import numpy as np


CONTRASTS = (("map", "update"), ("map", "recent"), ("recent", "update"))


def verify(x, y):
    np.testing.assert_allclose(x, y, rtol=0, atol=1e-13)


def components(p, y):
    """Decompose by centering both outcomes and forecasts within a group."""
    gap = p.mean() - y.mean()
    centered = (p - p.mean()) - (y - y.mean())
    loss = np.mean((p - y) ** 2)
    within = np.mean(centered**2)
    verify(loss, gap**2 + within)
    verify(within, np.var(p - y))
    return dict(
        mean_p=float(p.mean()),
        gap=float(gap),
        brier=float(loss),
        mean_gap_squared=float(gap**2),
        within=float(within),
    )


def gains(scores):
    """Positive entries favor the second forecast, including on each component."""
    keys = ["brier", "mean_gap_squared", "within"]
    if "between" in scores["map"]:
        keys += ["overall_bias_squared", "between"]
    result = {}
    for left, right in CONTRASTS:
        delta = {k: scores[left][k] - scores[right][k] for k in keys}
        verify(delta["brier"], delta["mean_gap_squared"] + delta["within"])
        if "between" in delta:
            verify(delta["mean_gap_squared"], delta["overall_bias_squared"] + delta["between"])
        result[left + "_vs_" + right] = delta
    return result


def decompose(groups, y, forecasts):
    replay.check(set(groups) == set(replay.GROUPS), "Unexpected geographic groups")
    replay.check(np.isin(y, [0, 1]).all(), "Invalid binary outcomes")
    for p in forecasts.values():
        replay.check(p.shape == y.shape and np.all((p >= 0) & (p <= 1)), "Invalid forecasts")
    by_group = {}
    for group in replay.GROUPS:
        idx = groups == group
        scores = {name: components(p[idx], y[idx]) for name, p in forecasts.items()}
        by_group[group] = dict(
            attempts=int(idx.sum()),
            successes=int(y[idx].sum()),
            event_rate=float(y[idx].mean()),
            scores=scores,
            gains=gains(scores),
        )

    rows = list(by_group.values())
    counts = np.array([r["attempts"] for r in rows])
    direct = replay.brier(groups, y, forecasts)
    result = {"by_group": by_group}
    for label, weights in (("macro", np.ones(len(rows))), ("pooled", counts)):
        event_rate = float(np.average([r["event_rate"] for r in rows], weights=weights))
        scores = {}
        for name in forecasts:
            stats = [r["scores"][name] for r in rows]
            avg = {k: float(np.average([s[k] for s in stats], weights=weights)) for k in stats[0]}
            avg["overall_bias_squared"] = avg["gap"] ** 2
            avg["between"] = float(
                np.average([(s["gap"] - avg["gap"]) ** 2 for s in stats], weights=weights)
            )
            verify(avg["gap"], avg["mean_p"] - event_rate)
            verify(avg["mean_gap_squared"], avg["overall_bias_squared"] + avg["between"])
            verify(avg["brier"], avg["mean_gap_squared"] + avg["within"])
            verify(avg["brier"], direct[name][label])
            scores[name] = avg
        result[label] = dict(event_rate=event_rate, scores=scores, gains=gains(scores))
    return result


def run(data):
    episodes, rotations = replay.groups_for_photos(data)
    streams = replay.stream_indices(episodes, rotations, mixed=False)
    work = (data.frame_setup_s + data.runtime_s).to_numpy()
    seen, _, _, sums = replay.history(
        data.t.to_numpy(), data.fresh.to_numpy(), work, streams, lag=60, sizes=(20,)
    )
    p = data.texture.to_numpy()
    forecasts = {"map": p, **replay.forecasts(p, np.minimum(seen, 20), sums[20])}
    results = decompose(data.group_7.to_numpy(), data.label.to_numpy(), forecasts)
    return dict(
        status="Exploratory decomposition after primary results",
        attempts=len(data),
        photos=len(episodes),
        stream="fixed",
        lag_s=60,
        window=20,
        gap_definition="mean forecast minus observed success rate",
        gain_definition="left loss minus right loss",
        **results,
    )
