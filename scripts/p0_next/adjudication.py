"""Post-lock uncertainty arithmetic only. This module reads no study data."""

from math import isfinite
import numpy as np


def possible_labels(accepted, distance_m, radius_m):
    if (
        type(accepted) is not bool
        or type(radius_m) not in (float, int)
        or not isfinite(radius_m)
        or radius_m < 5
    ):
        raise ValueError("Invalid acceptance or sensitivity")
    if distance_m is None and not accepted:
        return (0,)
    if (
        type(distance_m) not in (float, int)
        or not isfinite(distance_m)
        or distance_m < 0
    ):
        raise ValueError("Missing or invalid geodesic error")
    if not accepted or distance_m - radius_m > 100:
        return (0,)
    return (1,) if distance_m + radius_m <= 100 else (0, 1)


def contrast(attempts, forecasts, fixes, *, sensitivity=1):
    """Private adjudicator only. All keys must agree with the verified roster.

    attempts maps opaque ID to (site, photo, radius, draw, uncertainty).
    forecasts maps ID to (baseline, texture). fixes maps ID to (accepted, error).
    """
    if (
        not attempts
        or set(attempts) != set(forecasts)
        or set(attempts) != set(fixes)
        or type(sensitivity) is not int
        or sensitivity not in (1, 2)
    ):
        raise ValueError("Incomplete inputs")
    sites = {"yverdon": {}, "vufflens": {}}
    for key, (site, photo, r, k, u) in attempts.items():
        if site not in sites or type(k) is not int or type(r) is not int:
            raise ValueError("Unknown identity")
        samples = sites[site].setdefault(photo, {})
        if (r, k) in samples:
            raise ValueError("Repeated draw")
        a, p = forecasts[key]
        if type(p) not in (float, int) or not (a == 0.5 and 0 <= p <= 1):
            raise ValueError("Invalid forecast")
        accepted, distance = fixes[key]
        if type(u) not in (float, int) or not u >= 5:
            raise ValueError("Invalid radius")
        labels = possible_labels(accepted, distance, sensitivity * u)
        diffs = [0.25 - (p - y) ** 2 for y in labels]
        samples[r, k] = (
            min(diffs),
            max(diffs),
            int(not accepted),
            int(len(labels) > 1),
        )
    if (
        len(sites["yverdon"]) != 25
        or len(sites["vufflens"]) != 110
        or set(sites["yverdon"]).intersection(sites["vufflens"])
    ):
        raise ValueError("Study photo counts or identities differ")
    out = {}
    for site, images in sites.items():
        if not images or any(
            set(s) != {(r, k) for r in [100, 300, 1000] for k in range(3)}
            for s in images.values()
        ):
            raise ValueError("Incomplete site or image")
        data = np.array([list(x.values()) for x in images.values()])
        lo, hi = data.mean(axis=(0, 1))[:2]
        rejected, ambiguous = data.sum(axis=(0, 1))[2:]
        out[site] = dict(
            frames=len(images),
            lower=float(lo),
            upper=float(hi),
            rejections=int(rejected),
            ambiguous=int(ambiguous),
        )
    out["equal_site_range"] = [
        sum(row[k] for row in out.values()) / 2 for k in ("lower", "upper")
    ]
    return out
