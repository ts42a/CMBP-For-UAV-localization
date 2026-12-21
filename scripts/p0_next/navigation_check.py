"""Supplemental stress test. No change to study eligibility or primary sensitivity."""

import csv
import json
import re
from zipfile import ZipFile

import numpy as np
from pyproj import Transformer

from .navigation import (
    CAL2,
    CENTRE,
    DATA,
    FLIGHTS,
    OUT,
    RELEASE,
    controls,
    navigation,
    norm,
    max_by_photo,
    ray,
    require,
    rows,
    verify,
    write_csv,
    xyz_transform,
    WGS,
)


def angle(uv, lens):
    u = ray(uv, lens)
    v = ray(CENTRE, lens)
    return np.arccos(np.clip((u @ v) / norm(u) / norm(v), -1.0, 1.0))


def upper_radius(c, m, uv, p, *, dz=5):
    """Orientation-free cone containing the centre. Explicit conditional assumptions."""
    # True camera within 1 m, surveyed marker within 0.10 m, ray separation
    # within 0.25 degree and true centre height within dz of the estimate.
    v = m - c
    a = np.arctan2(norm(v[:, :2]), -v[:, 2])
    u = v[:, :2] / norm(v[:, :2])[:, None]
    theta = angle(uv, RELEASE) + np.deg2rad(0.25) + np.arcsin(1.10 / norm(v))
    require(np.all(a + theta < np.pi / 2), "cone crosses horizon")
    left, right = np.tan(a - theta), np.tan(a + theta)
    offset, radius = 0.5 * (right + left), 0.5 * (right - left)

    # For unit vertical drop the cross section is an ellipse bounded by a
    # disc at offset*u of radius radius. Worst distance is convex in drop.
    def limit(h):
        require(np.all(h > 0), "ground above camera")
        return 1 + h * radius + norm((c - p)[:, :2] + (h * offset)[:, None] * u)

    return np.maximum(*(limit(c[:, 2] - p[:, 2] + s * (1 + dz)) for s in [-1, 1]))


def base_check(z):
    """Contrast IGN6 prose with the master and PPK headers. Do not re-base coordinates."""

    def member(suffix):
        (path,) = [p for p in z.namelist() if p.endswith(suffix)]
        return z.read(path).decode("ascii")

    master = member("tr2b0621a.18o").splitlines()
    (approx,) = [line.split()[:3] for line in master if "APPROX POSITION XYZ" in line]
    (time,) = [line.split()[:6] for line in master if "TIME OF FIRST OBS" in line]
    require(time[:3] == ["2018", "6", "21"], "unexpected master date")
    tow = 4 * 86400 + np.array(time[3:], float) @ [3600, 60, 1]
    first = rows(z, "/AntennaPos_WGS84.txt")[0, 0]
    require(abs(tow - first) < 1e-6, "inconsistent master and PPK epochs")
    (note,) = [line for line in member("FLIGHT.md").splitlines() if "base log" in line]
    stated = float(note.strip("|").split("|")[0])
    (ppk,) = [
        line
        for line in member("/AntennaPos_WGS84.txt").splitlines()
        if "Position 46" in line
    ]
    (prose,) = [
        line
        for line in member("/GPS/README.md").splitlines()
        if line.startswith("| base ")
    ]

    def distance(line):
        vals = np.array(
            re.findall(r"[0-9]+(?:[.][0-9]+)?", line.replace("&#2092;", ""))[:7], float
        )
        lat, lon = vals[:6].reshape((2, 3)) @ [1, 1 / 60, 1 / 3600]
        pos = Transformer.from_crs(4979, 4978, always_xy=True).transform(
            lon, lat, vals[6]
        )
        return norm(np.array(approx, float) - pos)

    times = rows(z, "/Events.txt")[:, 0]
    return dict(
        master_tow_s=tow,
        ppk_tow_s=first,
        prose_tow_s=stated,
        exposures_before_prose=int(sum(times < stated)),
        exposures_before_master=int(sum(times < tow)),
        readme_to_approx_m=distance(prose),
        ppk_to_approx_m=distance(ppk),
    )


def main():
    archive = FLIGHTS["ign6"][0]
    verify(DATA / archive, archive)
    with ZipFile(DATA / archive) as z:
        report = base_check(z)
        _, ids, _, _, _, _, c, _, _, R = navigation(z, "ign6")
        i, marks, true, *_ = controls(z, ids, c, R)
    with (OUT / "strict.csv").open() as stream:
        records = list(csv.DictReader(stream))
    chosen = np.array([int(r["image_id"]) for r in records])
    k = np.searchsorted(ids, chosen)
    require(
        np.array_equal(ids[k], chosen) and len(set(chosen)) == 110,
        "unexpected strict IDs",
    )
    wgs = np.array(
        [[r["longitude"], r["latitude"], r["height_m"]] for r in records], float
    )
    p = xyz_transform(WGS, wgs, inverse=True)
    take = np.isin(i, k)
    j = np.searchsorted(k, i[take])
    uv = marks[take, 2:]
    radii = upper_radius(c[i[take]], true[take], uv, p[j])
    best = -max_by_photo(len(k), j, -radii)
    require(np.isfinite(best).all(), "missing independent marker")
    report.update(
        lens_separation_change_max_deg=np.rad2deg(
            np.max(abs(angle(uv, RELEASE) - angle(uv, CAL2)))
        ),
        within_100m=int(sum(best < 100)),
        median_upper_m=np.median(best),
        max_upper_m=np.max(best),
        one_marker=int(sum(np.bincount(j) == 1)),
    )
    write_csv(
        OUT / "cone.csv",
        [dict(image_id=id, conditional_upper_m=r) for id, r in zip(chosen, best)],
    )
    (OUT / "secondary.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
