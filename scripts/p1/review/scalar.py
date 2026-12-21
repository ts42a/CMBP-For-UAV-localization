"""Read-restricted, stateless verification of one anonymous vector at a time."""

import hashlib
import json
import math
import sys


def load(path, digest):
    with open("build/p0/transfer/" + path, "rb") as f:
        data = f.read()
    assert hashlib.sha256(data).hexdigest() == digest
    return json.loads(data)


def compute(values):
    assert len(values) == 12
    assert all(type(v) in (int, float) and math.isfinite(v) and v >= 0 for v in values)
    assert type(values[11]) == int and values[10] in [
        math.log(r) for r in (100, 300, 1000)
    ]
    terms = [
        coef * ((val - mu) / sigma)
        for val, mu, sigma, coef in zip(
            values,
            parameters["mean"],
            parameters["scale"],
            parameters["coef"],
            strict=True,
        )
    ]
    # sigmoid, clip, logit equals clipping the linear predictor in log-odds space.
    raw = math.fsum([*terms, parameters["offset"]])
    clipped = max(-math.log(999999.0), min(math.log(999999.0), raw))
    logit = parameters["slope"] * clipped + parameters["intercept"]
    return 0.5 * (math.tanh(0.5 * logit) + 1.0)


if not __debug__:
    raise RuntimeError("Assertions disabled")
for file in (
    "build/p0_next/custody/attempts.csv",
    "build/p0_next/custody/photos.csv",
    "build/p0_next/custody/local.key",
    "build/p0_next/maps/yverdon.json",
    "build/p0_next/maps/vufflens.json",
    "scripts/p1/review/scalar.py",
    "reports/p1/procedure.md",
) + (() if sys.argv[1] == "--mock" else ("build/p1/run/forecasts.jsonl",)):
    try:
        with open(file, "rb"):
            raise RuntimeError("Access unexpectedly allowed")
    except PermissionError:
        pass

selection = load(
    "selection.json", "76310e24890356ec224ced8a7350e5bb34f282835d7e5540d5f11346db7ff2a6"
)
model = load(
    "frozen_model.json",
    "b92889d8889820eb0fceff9961932df75754c74bb628ab4353a524964c87a9b3",
)
assert selection["comparator"] == model["comparator"] == "half" and model["half"] == 0.5
columns = [
    "tex_" + kind + "_" + measure
    for kind in ["near", "win"]
    for measure in ["entropy", "edge_density", "grad_mean", "lap_var", "valid_frac"]
]
assert selection["inputs"]["texture"] == columns + ["log_radius", "n_window_tiles"]
parameters = model["texture"]
print("ready", flush=True)
while line := sys.stdin.readline(1024):
    print(compute(json.loads(line)), flush=True)
    del line
