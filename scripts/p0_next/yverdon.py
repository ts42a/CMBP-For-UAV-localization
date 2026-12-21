"""HEIG-VD 0045. Camera events and surveyed rays only, never study matches."""

from collections import defaultdict
import csv
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

import cv2
import numpy as np
from PIL import Image
from pyproj import Transformer
from scipy.spatial.transform import Rotation

from .elevation import Terrain
from .heig_fetch import ROOT, OUT as RAW, entries, validate

SOURCE = RAW / "p4rtk_yverdon_2020"
FLIGHT = SOURCE / "images/100_0045"
WORK = ROOT / "build/p0_next/yverdon"
GPS0 = datetime(1980, 1, 6, tzinfo=timezone.utc)
WEEK = 2087
GRID = Transformer.from_crs(4326, 2056, always_xy=True)
MID = np.array([2736.0, 1824.0])


def require(ok, why):
    if not ok:
        raise ValueError(why)


def utc(seconds):
    return GPS0 + timedelta(weeks=WEEK, seconds=float(seconds) - 18)


def lv(lon, lat, h):
    return np.asarray((*GRID.transform(lon, lat, errcheck=True), h))


def load():
    recs = [r for r in entries(SOURCE.name, True) if "/100_0059/" not in r["path"]]
    files = {}
    for rec in recs:
        path = RAW / Path(rec["path"]).relative_to("datasets")
        files[path] = validate(path.read_bytes(), rec)
    photos = {
        f: sha for f, sha in files.items() if f.parent == FLIGHT and f.suffix == ".JPG"
    }
    require(len(photos) == len(set(photos.values())) == 97, "Release photo set")
    return photos


def times():
    mrk = {}
    for i, line in enumerate(
        (FLIGHT / "100_0045_Timestamp.MRK").read_text().splitlines(), 1
    ):
        a = line.split("\t")
        require(len(a) == 11 and int(a[0]) == i and a[2] == f"[{WEEK}]", "MRK identity")
        dn, de, down, lat, lon, h = (float(x.split(",")[0]) for x in a[3:9])
        mrk[f"100_0045_{i:04d}.JPG"] = (
            float(a[1]),
            lv(lon, lat, h),
            np.array([de, dn, -down]) / 1000,
            a[10].strip() == "50,Q",
        )
    require(
        len(mrk) == 333 and np.all(np.diff([r[0] for r in mrk.values()]) > 0),
        "Unordered events",
    )
    pos = np.loadtxt(SOURCE / "processed/100_0045_Rinex.pos", comments="%")
    require(
        np.isfinite(pos).all()
        and np.all(pos[:, 0] == WEEK)
        and np.all(np.diff(pos[:, 1]) > 0),
        "Invalid PPK",
    )
    obs = set()
    with (FLIGHT / "100_0045_Rinex.obs").open() as f:
        epochs = [line.split()[1:7] for line in f if line.startswith(">")]
    require(epochs[0][0] == "1980", "Unexpected first raw epoch")
    for row in epochs[1:]:
        t = datetime(*map(int, row[:5]), tzinfo=timezone.utc)
        obs.add(round((t - GPS0).total_seconds() - WEEK * 604800 + float(row[5]), 4))
    return mrk, pos, obs


def ppk_check(t, xyz, shift, pos, obs):
    j = int(np.searchsorted(pos[:, 1], t))
    require(0 < j < len(pos), "Unbracketed event")
    a, b = pos[j - 1 : j + 1]
    gap = b[1] - a[1]
    ok = (
        gap <= 0.20001
        and a[5] == b[5] == 1
        and all(round(r[1], 4) in obs for r in (a, b))
    )
    lat, lon, h = a[2:5] + ((t - a[1]) / gap) * (b[2:5] - a[2:5])
    return bool(ok), float(np.linalg.norm(lv(lon, lat, h) + shift - xyz))


def survey():
    with (SOURCE / "processed/coord_photos_NF02.csv").open() as f:
        cameras = {row[0]: np.array(row[1:], dtype=float) for row in csv.reader(f)}
    with (SOURCE / "gcp/coord_points.csv").open() as f:
        points = {
            row["Point"]: np.array([row[k] for k in "ENH"], dtype=float)
            for row in csv.DictReader(f, delimiter=";")
        }
    xml = ET.parse(SOURCE / "gcp/markers.xml")
    tags = {m.get("id"): m.get("label") for m in xml.findall("./chunk/markers/marker")}
    photos = {
        m.get("id"): m.get("label") + ".JPG"
        for m in xml.findall("./chunk/cameras/camera")
    }
    require(
        len(cameras) == 399
        and len(points) == 25
        and len(tags) == 21
        and len(set(photos.values())) == len(photos),
        "Survey keys",
    )
    pins = defaultdict(dict)
    for marker in xml.findall(".//frame/markers/marker"):
        tag = tags[marker.get("marker_id")]
        for p in marker.findall("location"):
            if p.get("pinned") != "true":
                continue
            key = photos[p.get("camera_id")]
            require(tag not in pins[key], "Repeated control")
            pins[key][tag] = ([float(p.get(k)) for k in "xy"], points[tag])
    return cameras, pins


def read_camera(file):
    with Image.open(file) as im:
        ex = im.getexif()
        require(
            im.size == (5472, 3648)
            and ex.get(274, 1) == 1
            and ex[272].strip("\0 ") == "FC6310R",
            "Unexpected camera or orientation",
        )
        wall = datetime.strptime(
            ex.get_ifd(34665)[36867].strip("\0 "), "%Y:%m:%d %H:%M:%S"
        ).replace(tzinfo=timezone(timedelta(hours=1)))
        gps = ex.get_ifd(34853)
    require((gps[1], gps[3], gps[5]) == ("N", "E", b"\x00"), "GPS sign")
    xyz = lv(
        *(np.dot(np.array(gps[k], float), [1, 1 / 60, 1 / 3600]) for k in [4, 2]),
        float(gps[6]),
    )
    with file.open("rb") as stream:
        xmp = dict(
            re.findall(
                r'drone-dji:(\w+)="([^"]*)"', stream.read(65536).decode("latin1")
            )
        )
    require(xmp["DewarpFlag"] == "0", "Already corrected image")
    fx, fy, dx, dy, *dist = map(float, xmp["DewarpData"].split(";")[1].split(","))
    K = np.array([[fx, 0, MID[0] + dx], [0, fy, MID[1] + dy], [0, 0, 1.0]])
    require(len(dist) == 5 and min(fx, fy) > 0, "Missing intrinsics")
    return (
        xyz,
        wall,
        float(xmp["GimbalPitchDegree"]),
        xmp["RtkFlag"] == "50",
        K,
        np.asarray(dist),
    )


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def rays(xy, K, dist):
    # Invert raw Brown-Conrady distortion to convergence, including near corners.
    xy = np.asarray(xy, dtype=float)
    uv = cv2.undistortPointsIter(
        xy.reshape(-1, 1, 2), K, dist, None, None, (3, 80, 1e-10)
    ).reshape(-1, 2)
    return unit(np.column_stack((uv, np.ones(len(xy)))))


def ground(origin, direction, terrain, surface=False):
    require(direction[2] < -0.5, "Ray not downward")
    point = origin.copy()
    for _ in range(30):
        h = terrain.ln02(*point[:2], surface=surface)
        new = origin + direction * ((h - origin[2]) / direction[2])
        if np.linalg.norm(point - new) < 1e-5:
            return new
        point = new
    raise ValueError("No terrain intersection")


def project(camera, pins, K, dist, terrain):
    pixels, targets = map(np.array, zip(*pins.values(), strict=True))
    require(np.all((pixels >= 0) & (pixels < 2 * MID)), "Measurement off sensor")
    u = rays(np.vstack([pixels, MID]), K, dist)
    world = unit(targets - camera)

    def fit(use):
        return Rotation.align_vectors(world[use], u[:-1][use])[0]

    R = fit(slice(None))
    ray = R.apply(u[-1])
    point = ground(camera, ray, terrain)
    dsm = ground(camera, ray, terrain, True)
    tilt = float(np.degrees(np.arccos(-ray[2])))
    # Numerical tangent along the centre column, measured clockwise from grid north.
    up = R.apply(rays([MID - [0, 1]], K, dist)[0]) - ray
    heading = float(np.degrees(np.arctan2(up[0], up[1])) % 360)
    checks = []
    for i, tag in enumerate(pins):
        keep = np.arange(len(targets)) != i
        sub = u[:-1][keep]
        span = float(np.degrees(np.arccos(np.clip((sub @ sub.T).min(), -1, 1))))
        alt = fit(keep)
        v = alt.apply(u[i])
        require(v[2] < 0, "Control ray not downward")
        residual = camera + v * ((targets[i, 2] - camera[2]) / v[2]) - targets[i]
        alt_point = ground(camera, alt.apply(u[-1]), terrain)
        checks.append(
            dict(
                tag=tag,
                training_span_deg=span,
                error_m=float(np.linalg.norm(residual[:2])),
                centre_shift_m=float(np.linalg.norm(alt_point[:2] - point[:2])),
            )
        )
    return point, heading, tilt, float(np.linalg.norm(point[:2] - dsm[:2])), checks


def inspect(file, sha, event, pos, obs, camera, pins, terrain):
    t, xyz, delta, fixed = event
    valid, closure = ppk_check(t, xyz, delta, pos, obs)
    gps, wall, pitch, rtk, K, dist = read_camera(file)
    time_error = (wall - utc(t)).total_seconds()
    ex_error = float(np.linalg.norm(gps - xyz))
    camera_h = terrain.to_wgs84(*camera)[2]
    ref_error = float(np.linalg.norm([*(xyz[:2] - camera[:2]), xyz[2] - camera_h]))
    gates = dict(
        fixed=fixed and rtk,
        brackets=valid,
        ppk=closure <= 0.5,
        clock=abs(time_error) <= 2,
        exif=ex_error <= 0.25,
        reference=ref_error <= 0.25,
        gimbal=abs(-90 - pitch) <= 2,
        controls=len(pins) >= 3,
    )
    row = dict(
        site="yverdon",
        flight="0045",
        image_id=file.stem,
        archive="",
        member=file.relative_to(ROOT).as_posix(),
        sha256=sha,
        capture_utc=utc(t).isoformat().replace("+00:00", "Z"),
        gps_seconds=t,
        exif_minus_trigger_s=time_error,
        exif_error_m=ex_error,
        ref_error_m=ref_error,
        ppk_error_m=closure,
        camera_easting_m=camera[0],
        camera_northing_m=camera[1],
        camera_height_m=camera_h,
        camera_ln02_m=camera[2],
        marker_count=len(pins),
    )
    checks = []
    if gates["controls"]:
        point, heading, tilt, surface, checks = project(camera, pins, K, dist, terrain)
        span = min(c["training_span_deg"] for c in checks)
        shift = max(c["centre_shift_m"] for c in checks)
        error = max(c["error_m"] for c in checks)
        gates.update(
            span=span >= 5,
            tilt=tilt <= 5,
            withheld=error <= 2,
            influence=shift <= 2,
            surface=surface <= 2,
        )
        # Add the empirical terms conservatively. This is a sensitivity radius.
        row.update(
            easting_m=point[0],
            northing_m=point[1],
            height_m=terrain.to_wgs84(*point)[2],
            ln02_m=point[2],
            heading_deg=heading,
            tilt_deg=tilt,
            marker_max_m=error,
            min_span_deg=span,
            leave_one_out_shift_m=shift,
            surface_shift_m=surface,
            uncertainty_m=error + shift + surface + closure + ref_error + 0.02,
        )
    row["eligible"] = int(all(gates.values()))
    row["exclusions"] = "|".join(k for k, ok in gates.items() if not ok)
    return row, [dict(image_id=file.stem, **c) for c in checks]


def main():
    files = load()
    mrk, pos, obs = times()
    cameras, pins = survey()
    terrain = Terrain("yverdon")
    rows = []
    tests = []
    for file, sha in sorted(files.items()):
        row, checks = inspect(
            file,
            sha,
            mrk[file.name],
            pos,
            obs,
            cameras[file.name],
            pins[file.name],
            terrain,
        )
        rows.append(row)
        tests.extend(checks)
    require(len({r["capture_utc"] for r in rows}) == len(rows), "Reused event")
    require(
        all(
            np.isfinite(x)
            for r in rows + tests
            for x in r.values()
            if not isinstance(x, str)
        ),
        "Nonfinite diagnostics",
    )
    WORK.mkdir(exist_ok=True, parents=True)
    for name, data in [("ledger", rows), ("withheld", tests)]:
        with (WORK / f"{name}.csv").open("w", newline="") as f:
            writer = csv.DictWriter(
                f, fieldnames=sorted(set().union(*(r.keys() for r in data)))
            )
            writer.writeheader()
            writer.writerows(data)
    yes = [r for r in rows if r["eligible"]]
    require(len(yes) > 0, "No qualifying photos")
    summary = dict(
        photos=len(rows),
        events=len(mrk),
        ppk_epochs=len(pos),
        manual_pins=sum(r["marker_count"] for r in rows),
        with_three_or_more=sum(r["marker_count"] >= 3 for r in rows),
        eligible=len(yes),
        checks=sum(r["marker_count"] for r in yes),
        all_checks=len(tests),
        withheld_rmse_m=float(
            np.mean(
                [
                    c["error_m"] ** 2
                    for c in tests
                    if c["image_id"] in {r["image_id"] for r in yes}
                ]
            )
            ** 0.5
        ),
        maximum_all={
            k: max(abs(r[k]) for r in rows)
            for k in (
                "exif_minus_trigger_s",
                "exif_error_m",
                "ref_error_m",
                "ppk_error_m",
            )
        },
        maximum_included={
            k: max(r[k] for r in yes)
            for k in (
                "marker_max_m",
                "leave_one_out_shift_m",
                "surface_shift_m",
                "tilt_deg",
                "uncertainty_m",
            )
        },
    )
    print(json.dumps(summary, indent=2))
    (WORK / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n"
    )


if __name__ == "__main__":
    main()
