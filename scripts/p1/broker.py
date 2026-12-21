"""Private evaluator. Only this process knows the roster and joins opaque result keys."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import json
from threading import Event, Lock
import os
import queue
import time

from scripts.p0_next import seal
from . import prepare, score
from .isolate import (
    ROOT,
    EXEC,
    MAPS,
    PRIVATE,
    STATIC,
    SITES,
    TRUST,
    PIN,
    RUN,
    check,
    sha,
    start,
)

MODULES = ("prepare", "isolate", "broker", "inference", "score", "worker")
PROCEDURE = ROOT / "reports/p1/procedure.md"
SLOTS = 5


def write_new(path, data):
    with path.open("x") as stream:
        stream.write(json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def bindings():
    check(sha(PIN) == TRUST, "Unexpected P0 lock")
    pinned = score.decode(PIN.read_bytes())
    check(
        pinned["forecast_support_labels"] == 0 and pinned["outcome_access"] is False,
        "P0 design",
    )
    for name, digest in pinned["software_sha256"].items():
        check(sha(ROOT / name) == digest, "Changed P0 input: " + name)
    static = STATIC / "receipt.json"
    receipt = score.decode(static.read_bytes())
    check(
        receipt["p0_lock_sha256"] == TRUST and receipt["inputs"] == prepare.inputs(),
        "Map inputs changed",
    )
    check(receipt["sites"].keys() == set(SITES), "Missing maps")
    for site in SITES:
        meta = receipt["sites"][site]
        audit = json.loads((MAPS / (site + ".check.json")).read_text())
        check(
            meta["tiles"] == prepare.tile_count(site)
            and meta["map_sha256"] == audit["map_sha256"],
            "Wrong map",
        )
        for k in ("texture", "embedding"):
            check(
                sha(STATIC / f"{site}.{k}.npy") == meta[k + "_sha256"],
                "Broken map descriptors",
            )
    return dict(
        p0_lock_sha256=TRUST,
        photos_sha256=sha(PRIVATE / "photos.csv"),
        attempts_sha256=sha(PRIVATE / "attempts.csv"),
        map_receipt_sha256=sha(static),
        procedure_sha256=sha(PROCEDURE),
        code_sha256=seal.manifest([ROOT / f"scripts/p1/{k}.py" for k in MODULES]),
        label_budget=0,
        sites=list(SITES),
        attempts=score.N,
        matcher_workers=SLOTS,
        threads_per_matcher=2,
        accept_rule="patch_20",
        endpoint_m=100,
    )


def verified_roster():
    plan, _, digest = score.inputs(ROOT)
    photos = {r["photo"]: r for r in seal.ledger(PRIVATE / "photos.csv")}
    attempts = seal.ledger(PRIVATE / "attempts.csv")
    check(
        len(attempts) == len(plan) and {r["attempt"] for r in attempts} == plan.keys(),
        "Roster changed",
    )
    return photos, attempts, digest


def pin():
    check(not EXEC.exists() and not RUN.exists(), "Study already initialized")
    check(sha(PIN) == TRUST, "Unknown predecessor")
    seal.verify(score.decode(PIN.read_bytes()), seal.snapshot())
    data = bindings()
    check(
        data["attempts_sha256"] == score.ATTEMPTS
        and data["photos_sha256"] == score.PHOTOS,
        "Roster identity",
    )
    data["pinned_utc"] = prepare.utc()
    static = score.decode((STATIC / "receipt.json").read_bytes())
    check(
        score.instant(static["started_utc"])
        < score.instant(static["completed_utc"])
        < score.instant(data["pinned_utc"]),
        "Map preparation out of order",
    )
    write_new(EXEC, data)
    verified_roster()
    print("P1 execution seal", sha(EXEC), flush=True)


def preflight(digest):
    check(sha(EXEC) == digest, "Unexpected P1 lock")
    data = score.decode(EXEC.read_bytes())
    stamp = data.pop("pinned_utc")
    check(data == bindings(), "Runtime differs from P1 execution seal")
    check(
        datetime.fromisoformat(stamp) <= datetime.fromisoformat(prepare.utc()),
        "Clock reversal",
    )
    return stamp


def read_predictions(expected, photos, attempts, digest):
    receipt = score.decode((RUN / "forecasts.json").read_bytes())
    check(
        receipt.keys() == score.RECEIPT
        and receipt["sha256"] == expected
        and receipt["p0_lock_sha256"] == TRUST
        and receipt["input_sha256"] == digest
        and receipt["count"] == len(attempts),
        "Forecast receipt mismatch",
    )
    raw = score.verified(RUN / "forecasts.jsonl", expected)
    rows = [score.decode(line) for line in raw.splitlines()]
    check(
        len(rows) == len(attempts)
        and {row["attempt"] for row in rows} == {r["attempt"] for r in attempts},
        "Missing forecast",
    )
    for row in rows:
        check(
            row.keys() == score.FORECAST
            and row["baseline"] == 0.5
            and score.number(row["texture"])
            and 0 <= row["texture"] <= 1
            and type(row["n_window_tiles"]) is int
            and row["n_window_tiles"] >= 0,
            "Invalid forecast",
        )
    check(len(photos) * 9 == len(rows), "Missing forecast rows")
    return receipt


def send(child, role, row, photo):
    message = [float(row["latitude"]), float(row["longitude"]), int(row["radius"])]
    if role == "match":
        message.extend([int(photo["height"]), int(photo["width"])])
        image = (PRIVATE / "samples" / (row["photo"] + ".rgb")).read_bytes()
        check(
            len(image) == message[-2] * message[-1] * 3
            and score.digest(image) == photo["pixels_sha256"],
            "Bad pixels",
        )
    child.stdin.write(json.dumps(message, allow_nan=False).encode() + b"\n")
    if role == "match":
        child.stdin.write(image)
    child.stdin.flush()
    result = score.decode(child.stdout.readline(2048))
    schema = score.FIX if role == "match" else score.FORECAST
    check(result.keys() == schema - {"attempt"}, "Unexpected response")
    return dict(attempt=row["attempt"], **result)


def worker(role, site, work, photos, record, stop):
    child = start(role, site, threads=2 if role == "match" else 1)
    with child.scratch, child:
        check(child.stdout.readline() == b"ready\n", "Worker initialization")
        while not stop.is_set():
            try:
                row = work.get_nowait()
            except queue.Empty:
                break
            result = send(child, role, row, photos[row["photo"]])
            record(result)
        child.stdin.close()
        check(not child.stdout.read() and child.wait() == 0, "Worker failure")


def run(role, digest, forecast_digest):
    pin_time = preflight(digest)
    photos, attempts, current = verified_roster()
    check(current == digest, "Wrong execution code")
    name = "forecasts" if role == "predict" else "fixes"
    if role == "predict":
        check(not forecast_digest, "Unexpected forecast digest")
        RUN.mkdir(mode=0o700)
    else:
        check(
            forecast_digest and not (RUN / "FAILED.json").exists(),
            "Closed after failure",
        )
        earlier = read_predictions(forecast_digest, photos, attempts, digest)
        start_record = score.decode((RUN / "forecasts.start.json").read_bytes())
        check(
            start_record
            == dict(
                input_sha256=digest,
                started_utc=start_record["started_utc"],
                forecasts_sha256=None,
            )
            and score.instant(pin_time)
            < score.instant(start_record["started_utc"])
            < score.instant(earlier["completed_utc"])
            < score.instant(prepare.utc()),
            "Wrong phase order",
        )
        # Check the large maps once more immediately before the only matching run.
        static = score.decode((STATIC / "receipt.json").read_bytes())
        for site in SITES:
            check(
                sha(MAPS / (site + ".npy")) == static["sites"][site]["map_sha256"],
                "Changed search map",
            )
    # A started phase cannot resume. Missing or failed rows invalidate the comparison.
    write_new(
        RUN / (name + ".start.json"),
        dict(
            started_utc=prepare.utc(),
            input_sha256=digest,
            forecasts_sha256=forecast_digest,
        ),
    )
    target = RUN / (name + ".jsonl")
    seen = set()
    mutex = Lock()
    stop = Event()
    begin = time.monotonic()
    try:
        with target.open("x") as stream:

            def record(result):
                with mutex:
                    check(result["attempt"] not in seen, "Repeated result")
                    seen.add(result["attempt"])
                    stream.write(
                        json.dumps(result, allow_nan=False, sort_keys=True) + "\n"
                    )
                    stream.flush()
                    if len(seen) % 25 == 0 or len(seen) == len(attempts):
                        print(
                            prepare.utc(),
                            name,
                            len(seen),
                            "/",
                            len(attempts),
                            round(time.monotonic() - begin, 1),
                            "s",
                            flush=True,
                        )

            for site in SITES:
                work = queue.Queue()
                for row in attempts:
                    if photos[row["photo"]]["site"] == site:
                        work.put(row)
                count = SLOTS if role == "match" else 1
                with ThreadPoolExecutor(max_workers=count) as pool:
                    jobs = [
                        pool.submit(worker, role, site, work, photos, record, stop)
                        for _ in range(count)
                    ]
                    try:
                        for job in as_completed(jobs):
                            job.result()
                    except BaseException:
                        stop.set()
                        raise
            os.fsync(stream.fileno())
        check(seen == {r["attempt"] for r in attempts}, "Incomplete execution")
        preflight(digest)
        if role == "match":
            read_predictions(forecast_digest, photos, attempts, digest)
        receipt = dict(
            count=len(seen),
            sha256=sha(target),
            input_sha256=digest,
            p0_lock_sha256=TRUST,
            completed_utc=prepare.utc(),
        )
        if role == "match":
            receipt["forecasts_sha256"] = forecast_digest
        write_new(RUN / (name + ".json"), receipt)
        if role == "predict":
            read_predictions(receipt["sha256"], photos, attempts, digest)
        print(name, receipt, flush=True)
    except BaseException as exc:
        write_new(
            RUN / "FAILED.json",
            dict(
                phase=name,
                completed=len(seen),
                error=type(exc).__name__,
                utc=prepare.utc(),
            ),
        )
        raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("role", choices=["pin", "predict", "match"])
    parser.add_argument("--pin-sha256")
    parser.add_argument("--forecasts-sha256")
    args = parser.parse_args()
    if args.role == "pin":
        pin()
    else:
        run(args.role, args.pin_sha256, args.forecasts_sha256)


if __name__ == "__main__":
    main()
