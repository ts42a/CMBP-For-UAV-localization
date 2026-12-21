"""Map-only preprocessing by the evaluator. No priors, image samples or outputs."""

from concurrent.futures import ThreadPoolExecutor
import io
import json
import time
from datetime import datetime, timezone
import numpy as np

from .isolate import MAPS, STATIC, ROOT, SITES, PIN, TRUST, check, sha, start


def utc():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def tile_count(site):
    g = json.loads((MAPS / (site + ".json")).read_text())["grid"]
    return (g["height"] // 512 - 1) * (g["width"] // 512 - 1)


def inputs():
    check(sha(PIN) == TRUST, "P0 seal")
    return {
        str(p.relative_to(ROOT)): sha(p)
        for p in [
            *(
                ROOT / "scripts/p1" / (k + ".py")
                for k in ("prepare", "worker", "isolate")
            ),
            *(
                MAPS / (site + suffix)
                for site in SITES
                for suffix in (".json", ".check.json")
            ),
        ]
    }


def run(job):
    role, site, lo, hi = job
    count = hi - lo
    begin = time.monotonic()
    sub = start(role, site, (lo, hi), threads=2 if role == "embeddings" else 1)
    with sub, sub.scratch:
        data = sub.communicate()[0]
        check(sub.returncode == 0, "Isolated map preparation failed")
    table = np.load(io.BytesIO(data), allow_pickle=False)
    check(
        table.shape == (count, 384 if role == "embeddings" else 5)
        and np.isfinite(table).all(),
        "Incomplete descriptors",
    )
    print(utc(), site, role, lo, hi, round(time.monotonic() - begin, 2), flush=True)
    return table


def main():
    check(not STATIC.exists(), "Use a new static directory for a new study")
    STATIC.mkdir(mode=0o700, parents=True)
    start_files = inputs()
    results = {
        "started_utc": utc(),
        "p0_lock_sha256": TRUST,
        "inputs": start_files,
        "sites": {},
    }
    for site in SITES:
        n = tile_count(site)
        bounds = np.linspace(0, n, 6, dtype=int)
        jobs = [
            ("embeddings", site, 0, n),
            *(
                ("texture", site, int(i), int(j))
                for i, j in zip(bounds[:-1], bounds[1:])
            ),
        ]
        expected = json.loads((MAPS / (site + ".check.json")).read_text())["map_sha256"]
        check(sha(MAPS / (site + ".npy")) == expected, "Map digest mismatch")
        with ThreadPoolExecutor(max_workers=6) as pool:
            emb, *pieces = pool.map(run, jobs)
        info = {"tiles": n, "map_sha256": expected}
        for name, data in [("embedding", emb), ("texture", np.vstack(pieces))]:
            dest = STATIC / f"{site}.{name}.npy"
            with dest.open("xb") as f:
                np.save(f, data, allow_pickle=False)
            info[name + "_sha256"] = sha(dest)
        results["sites"][site] = info
        print(utc(), site, "complete", n, flush=True)
    check(inputs() == start_files, "Static code changed")
    results["completed_utc"] = utc()
    with (STATIC / "receipt.json").open("x") as f:
        f.write(json.dumps(results, sort_keys=True, indent=2) + "\n")


if __name__ == "__main__":
    main()
