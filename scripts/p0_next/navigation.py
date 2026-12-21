"""Vufflens: validate EPFL image-centre rays against independent survey marks.

No detector or image matching. A TIFF is read only for its hash and header. Control
pixels are the publisher's measurements. Positions in the release's tangent frame
are *not* LV95 and the local up ordinate is *not* ellipsoidal height.
"""

import argparse
import csv
import hashlib
from io import BytesIO
from itertools import product
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from pyproj import Transformer
from scipy.spatial.transform import Rotation
from tifffile import TiffFile

from .elevation import Terrain
from .navigation_fetch import DATA, METADATA, open_calibration, verify

OUT = Path(__file__).resolve().parents[2] / "build/p0_next/navigation"
FLIGHTS = {
    "ign8": ("IGN_8.zip", "2018-07-03", 440),
    "ign6": ("ign6XL.zip", "2018-06-21", 295),
}
# Both Camera/README.md tables, frame model per Agisoft PhotoScan.
RELEASE = (
    5608.347,
    30.283,
    52.558,
    0.01619,
    -0.06237,
    0.06423,
    -0.04752,
    0.11218,
    -0.00093,
    0.00104,
)
# Independent urban calibration, ignCal2, Skaloud et al. 2021, Table 3.
CAL2 = (
    5606.998,
    30.441,
    51.870,
    0.01717,
    -0.06895,
    0.07745,
    0.23226,
    -0.03034,
    -0.00089,
    0.00103,
)
CENTRE = np.array([2560.0, 1920.0])
PRINCIPAL = CENTRE + RELEASE[1:3]
LEVER = np.array([0.462, -0.001, -0.065])
WGS = Transformer.from_pipeline(
    "+proj=pipeline +step +inv +proj=topocentric +lat_0=46.55 +lon_0=6.55 "
    "+h_0=0 +ellps=WGS84 +step +inv +proj=cart +ellps=WGS84"
)
SWISS = Transformer.from_crs(4326, 2056, always_xy=True, allow_ballpark=False)


def require(value, reason):
    if not value:
        raise ValueError(reason)


def xyz_transform(tx, xyz, *, inverse=False):
    v = np.asarray(xyz, float)
    require(np.isfinite(v).all() and v.shape[-1] == 3, "invalid coordinates")
    # pyproj treats a one-element array like a scalar in some releases.
    a = v.reshape(-1, 3)
    args = tuple(map(float, a[0])) if len(a) == 1 else tuple(a.T)
    out = tx.transform(
        *args, direction="INVERSE" if inverse else "FORWARD", errcheck=True
    )
    return np.column_stack(out).reshape(v.shape)


def lv95(enu):
    """Return LV95 easting and northing, retaining ellipsoid h in column 3."""
    wgs = xyz_transform(WGS, enu)
    latlon = wgs.reshape(-1, 3)
    args = (
        tuple(map(float, latlon[0, :2])) if len(latlon) == 1 else tuple(latlon[:, :2].T)
    )
    xy = SWISS.transform(*args, errcheck=True)
    return np.column_stack((*xy, latlon[:, 2])).reshape(wgs.shape)


def rotations(rpy):
    """PhotoScan convention, column vectors. Camera right/down/forward to ENU."""
    return Rotation.from_euler("XYZ", rpy, degrees=True).as_matrix() @ np.diag(
        [1, -1, -1]
    )


def distort(xy, lens=RELEASE):
    F, CX, CY, K1, K2, K3, B1, B2, P1, P2 = lens
    x, y = np.moveaxis(np.asarray(xy, float), -1, 0)
    rr = x * x + y * y
    scale = 1 + rr * (K1 + rr * (K2 + rr * K3))
    xd = scale * x + P1 * (rr + 2 * x * x) + 2 * P2 * x * y
    yd = scale * y + P2 * (rr + 2 * y * y) + 2 * P1 * x * y
    return np.stack(((F + B1) * xd + B2 * yd, F * yd), axis=-1) + CENTRE + [CX, CY]


def ray(uv, lens=RELEASE):
    """Map a continuous pixel to a unit-focal-length ray."""
    uv = np.asarray(uv, float)
    require(np.all((uv >= 0) & (uv <= 2 * CENTRE)), "pixel out of bounds")
    F = lens[0]
    xy = (uv - CENTRE - lens[1:3]) / F
    for _ in range(8):
        xy += (uv - distort(xy, lens)) / F
    require(np.max(np.abs(uv - distort(xy, lens))) < 1e-7, "inverse distortion")
    return np.concatenate((xy, np.ones(xy.shape[:-1] + (1,))), axis=-1)


def intersect_plane(c, d, z):
    """Intersect each direction with a horizontal ENU plane."""
    require(np.all(d[..., 2] < 0) and np.all(c[..., 2] > z), "not downward")
    return c + d * ((z - c[..., 2]) / d[..., 2])[..., None]


def intersect_terrain(c, d, terrain, *, surface=False, step=0.25):
    """Seek the first downward crossing, then bisect. Return ENU and LV95+h."""
    require(np.all(d[:, 2] < 0), "non-downward ray")
    unit_drop = d / -d[:, 2:]

    # The fixed vertical extent covers the entire two-flight block.
    def residual(drop):
        enu = c + unit_drop * drop[:, None]
        xyz = lv95(enu)
        return xyz[:, 2] - terrain.height(*xyz[:, :2].T, surface=surface)

    samples = np.arange(0, 275 + step, step)
    above = []
    for i in range(0, len(c), 96):
        xyz = lv95(
            c[i : i + 96, None, :]
            + unit_drop[i : i + 96, None, :] * samples[None, :, None]
        )
        h = terrain.height(xyz[..., 0], xyz[..., 1], surface=surface)
        above.append(xyz[..., 2] > h)
    above = np.vstack(above)
    require(above[:, 0].all() and np.all(~above[:, -1]), "terrain bracket")
    high = samples[(~above).argmax(axis=1)]
    low = high - step
    for _ in range(18):
        mid = (high + low) / 2
        up = residual(mid) > 0
        low, high = np.where(up, mid, low), np.where(up, high, mid)
    drop = (high + low) / 2
    require(np.max(np.abs(residual(drop))) < 0.001, "terrain convergence")
    enu = c + unit_drop * drop[:, None]
    return enu, lv95(enu)


def rows(z, fragment):
    names = [n for n in z.namelist() if fragment in n and n.endswith(".txt")]
    require(len(names) == 1, f"ambiguous metadata file {fragment}")
    raw = z.read(names[0]).decode("ascii").splitlines()
    values = [
        r.replace(",", " ").split() for r in raw if r.strip() and r.strip()[0].isdigit()
    ]
    arr = np.asarray(values, dtype=float)
    require(np.isfinite(arr).all(), "invalid table entry")
    return arr


def keyed(ids, data, col):
    idx = np.argsort(data[:, col])
    require(np.array_equal(ids, data[idx, col]), "non-bijective exposure key")
    return data[idx]


def dms_xyz(table):
    lat, lon = (table[:, i : i + 3] @ [1, 1 / 60, 1 / 3600] for i in (1, 4))
    return xyz_transform(WGS, np.column_stack((lon, lat, table[:, 7])), inverse=True)


def gps_utc(date, tow):
    """Both flights after the 2016 leap second, with GPS-UTC=18 s."""
    midnight = datetime.fromisoformat(date).replace(tzinfo=timezone.utc)
    sunday = midnight - timedelta(days=(midnight.weekday() + 1) % 7)
    utc = sunday + timedelta(seconds=float(tow) - 18)
    require(utc.date() == midnight.date(), "TOW outside flight day")
    return utc.isoformat(timespec="microseconds").replace("+00:00", "Z")


def norm(x):
    return np.linalg.norm(x, axis=-1)


def pulse_check(z, date, events, ids):
    """Compare released associations with raw external events in the RINEX log."""
    names = z.namelist()
    (nav,) = [k for k in names if "/Master/" in k and k.endswith(".18N")]
    (obs,) = [k for k in names if "/Rover/" in k and k.endswith(".18o")]
    leaps = [
        row.split()[0]
        for row in z.read(nav).decode().splitlines()
        if "LEAP SECONDS" in row
    ]
    require(leaps == ["18"], "unexpected GPS-UTC offset")
    lines = z.read(obs).decode("ascii").splitlines()
    midnight = datetime.fromisoformat(date)
    day = (midnight.weekday() + 1) % 7
    tow = []
    for k, row in enumerate(lines):
        if not (row.startswith(" 18 ") and row[28:29] == "5"):
            continue
        require("EXTERNAL EVENT XA in GPS time" in lines[k + 1], "unknown pulse source")
        yy, mm, dd, hh, minute, ss = row[:26].split()
        require(
            (int(yy) + 2000, int(mm), int(dd))
            == (midnight.year, midnight.month, midnight.day),
            "RINEX date",
        )
        tow.append(day * 86400 + int(hh) * 3600 + int(minute) * 60 + float(ss))
    # Preserve the serial-number gap. Both logs end at the last supplied image.
    # IGN6 reports 6084 false pulses on the ground, with local reversals. They
    # must all precede the first event. Never reorder them into the active span.
    a = np.asarray(tow)
    j = len(a) - 1 - (ids[-1] - ids)
    require(j[0] >= 0 and np.all(np.diff(a[j[0] :]) > 0), "invalid flight pulse order")
    require(np.all(a[: j[0]] < events[0] - 0.51e-6), "unresolved earlier pulse")
    delta = np.abs(a[j] - events) * 1e6
    require(np.all(delta <= 0.51), "image/pulse sequence discrepancy")
    return j, delta


def navigation(z, flight):
    files = sorted(n for n in z.namelist() if n.endswith(".tif"))
    ids = np.array([int(Path(f).stem) for f in files])
    require(
        len(ids) == FLIGHTS[flight][2] and np.all(np.diff(ids) > 0),
        "invalid TIFF inventory",
    )
    pose = keyed(ids, rows(z, "/EO_local"), 0)
    events = keyed(ids, rows(z, "/Events.txt"), 1)[:, 0]
    ant = keyed(
        ids,
        rows(
            z,
            "AntennaPos_Img_"
            + ("local_plane" if flight == "ign6" else "WGS84_tangentplane"),
        ),
        0,
    )
    require(
        np.all(np.diff(events) > 0) and np.all(pose[:, 7:] > 0),
        "invalid time or uncertainty",
    )
    track = rows(z, "/AntennaPos_WGS84.txt")
    t = track[:, 0]
    require(
        np.all(np.diff(t) > 0) and t[0] < events.min() and t[-1] > events.max(),
        "PPK coverage",
    )
    k = np.searchsorted(t, events)
    dt = t[k] - t[k - 1]
    q = (dt <= 0.100001) & (track[k, -1] == 1) & (track[k - 1, -1] == 1)
    if flight == "ign6":
        q &= ant[:, -1] == 1
    xyz = dms_xyz(track)
    interp = xyz[k - 1] + ((events - t[k - 1]) / dt)[:, None] * (xyz[k] - xyz[k - 1])
    event_error = norm(interp - ant[:, 1:4])
    c, rpy, sd = pose[:, 1:4], pose[:, 4:7], pose[:, 7:13]
    R = rotations(rpy)
    lever_error = norm(c + R @ LEVER - ant[:, 1:4])
    return files, ids, events, q, event_error, lever_error, c, rpy, sd, R


def controls(z, ids, c, R):
    markers = rows(z, "/GCPs/WGS84_")
    earth = keyed(markers[:, 0], rows(z, "/GCPs/WGS84.txt"), 0)
    xyz = markers[:, 1:4]
    closure = norm(dms_xyz(earth) - xyz)
    require(closure.max() <= 0.02, "ENU versus WGS84 control inconsistency")
    measures = rows(z, "/GCPs_img_coordinates.txt")
    i = np.searchsorted(ids, measures[:, 0])
    j = np.searchsorted(markers[:, 0], measures[:, 1])
    require(
        np.array_equal(ids[i], measures[:, 0])
        and np.array_equal(markers[j, 0], measures[:, 1])
        and len(np.unique(measures[:, :2], axis=0)) == len(i),
        "invalid marker key",
    )
    true = xyz[j]
    d = np.einsum("nij,nj->ni", R[i], ray(measures[:, 2:]))
    actual = intersect_plane(c[i], d, true[:, 2])
    error = norm(actual[:, :2] - true[:, :2])
    return i, measures, true, error, d, closure


def max_by_photo(n, index, values):
    result = np.full(n, -np.inf)
    np.maximum.at(result, index, values)
    return result


def qc(good_ppk, event, lever, tilt, marker, convention, surface):
    """Every listed control must pass. A missing or nonfinite residual cannot pass."""
    reasons = []
    if not good_ppk:
        reasons.append("ppk_quality")
    if not event <= 0.15:
        reasons.append("ppk_interpolation")
    if not lever <= 0.30:
        reasons.append("lever")
    if not tilt <= 20:
        reasons.append("tilt")
    if not np.isfinite(marker):
        reasons.append("missing_control")
    elif marker > 2:
        reasons.append("control")
    if convention:
        reasons.append("angle_check")
    if not surface <= 2:
        reasons.append("surface")
    return "|".join(reasons)


def pose_stress(c, rpy, sd, ground):
    """Flat local height sensitivity, never a calibrated probabilistic bound."""
    stress = np.zeros(len(c))
    for signs in product((-1, 1), repeat=3):
        R = rotations(rpy + 3 * sd[:, 3:] * signs)
        # In-plane position error translated to horizontal radial allowance.
        # The vertical perturbation adds a further 1 m for terrain-model stress.
        for side in [-1, 1]:
            z = ground[:, 2] + side * (1 + 3 * sd[:, 2])
            shifted = intersect_plane(c, R @ ray(CENTRE), z)
            stress = np.maximum(stress, norm((shifted - ground)[:, :2]))
    return stress + 3 * norm(sd[:, :2])


def check_image(raw):
    """Hash the exact TIFF bytes and validate tags. No pixel access."""
    with TiffFile(BytesIO(raw)) as tiff:
        require(len(tiff.pages) == 1, "unexpected page count")
        p = tiff.pages[0]
        require(
            (p.imagewidth, p.imagelength, p.samplesperpixel) == (5120, 3840, 1),
            "image geometry",
        )
        require(p.tags.valueof("Orientation", 1) == 1, "unsupported orientation")
        require(
            int(p.photometric) == 1 and p.dtype == np.uint8 and int(p.compression) == 1,
            "unexpected TIFF encoding",
        )
        require(
            all(a + b <= len(raw) for a, b in zip(p.dataoffsets, p.databytecounts))
            and sum(p.databytecounts) == 5120 * 3840,
            "truncated pixel data",
        )
    return hashlib.sha256(raw).hexdigest()


def assess(z, flight, terrain, *, full, calibration=None):
    files, ids, events, q, ee, le, c, rpy, sd, R = navigation(z, flight)
    pulse, pulse_us = pulse_check(z, FLIGHTS[flight][1], events, ids)
    n = len(ids)
    i, m, surveyed, error, d, closure = controls(z, ids, c, R)
    marked = np.bincount(i, minlength=n)
    marker_max = max_by_photo(n, i, error)
    centre_ray = R @ ray(CENTRE)
    tilt = np.rad2deg(np.arctan2(norm(centre_ray[:, :2]), -centre_ray[:, 2]))
    centre, target = intersect_terrain(c, centre_ray, terrain)
    _, surface = intersect_terrain(c, centre_ray, terrain, surface=True)
    surface_gap = norm((target - surface)[:, :2])
    camera = lv95(c)
    wgs = xyz_transform(WGS, centre)
    # Local image-up direction on the ground plane, clockwise from LV95 grid north.
    up = intersect_plane(c, R @ ray(CENTRE - [0, 1]), centre[:, 2])
    displacement = lv95(up) - target
    heading = np.degrees(np.arctan2(displacement[:, 0], displacement[:, 1])) % 360
    _, axis = intersect_terrain(c, R @ ray(PRINCIPAL), terrain)
    _, alternative = intersect_terrain(c, R @ ray(CENTRE, CAL2), terrain)
    alt_gap = norm((target - alternative)[:, :2])
    _, mark_target = intersect_terrain(c[i], d, terrain)
    mark_true = lv95(surveyed)
    err_dem = norm((mark_target - mark_true)[:, :2])
    marker_dem_max = max_by_photo(n, i, err_dem)
    alt_d = np.einsum("nij,nj->ni", R[i], ray(m[:, 2:], CAL2))
    alt_mark = intersect_plane(c[i], alt_d, surveyed[:, 2])
    err_alt = norm((alt_mark - surveyed)[:, :2])
    stress = pose_stress(c, rpy, sd, centre)
    sensitivity = (
        stress
        + alt_gap
        + surface_gap
        + ee
        + le
        + np.maximum(marker_max, marker_dem_max)
    )
    used = np.isin(np.arange(n), i[m[:, 1] == 1])
    if flight == "ign8":
        require(set(m[:, 1]) == set(range(1, 26)), "unexpected calibration marker IDs")
        calibration = (
            np.unique(m[:, 1]),
            np.vstack([mark_true[:, :2], mark_target[:, :2]]),
        )
    require(calibration is not None, "missing calibration marker inventory")
    cal_ids, cal_points = calibration
    # Both nominal controls and projected locations, including anomalous ones.
    distance = norm(mark_true[:, None, :2] - cal_points).min(axis=1)
    reused = np.isin(m[:, 1], cal_ids) | (distance <= 2)
    disjoint = ~np.isin(np.arange(n), i[reused])
    rows_out = []
    for k, member in enumerate(files):
        reasons = qc(
            q[k], ee[k], le[k], tilt[k], marker_max[k], used[k], surface_gap[k]
        )
        strict = flight == "ign6" and not reasons and disjoint[k]
        record = dict(
            site="vufflens",
            flight=flight,
            image_id=int(ids[k]),
            archive=FLIGHTS[flight][0],
            member=member,
            sha256=check_image(z.read(member)) if full else "",
            capture_utc=gps_utc(FLIGHTS[flight][1], events[k]),
            gps_tow_s=events[k],
            raw_pulse_index=int(pulse[k]),
            pulse_residual_us=pulse_us[k],
            easting_m=target[k, 0],
            northing_m=target[k, 1],
            height_m=target[k, 2],
            longitude=wgs[k, 0],
            latitude=wgs[k, 1],
            camera_easting_m=camera[k, 0],
            camera_northing_m=camera[k, 1],
            camera_height_m=camera[k, 2],
            heading_deg=heading[k],
            tilt_deg=tilt[k],
            ppk_ok=int(q[k]),
            ppk_residual_m=ee[k],
            lever_residual_m=le[k],
            marker_count=int(marked[k]),
            marker_max_m=marker_max[k] if marked[k] else "",
            marker_dem_max_m=marker_dem_max[k] if marked[k] else "",
            principal_easting_m=axis[k, 0],
            principal_northing_m=axis[k, 1],
            surface_gap_m=surface_gap[k],
            independent_lens_gap_m=alt_gap[k],
            pose_stress_m=stress[k],
            uncertainty_m=sensitivity[k] if marked[k] else "",
            geometry_pass=int(not reasons),
            geometry_strict=int(strict),
            source_verified=int(full),
            eligible=int(full and not reasons),
            strict_holdout=int(full and strict),
            exclusions=reasons
            if full
            else "|".join(filter(None, (reasons, "archive_unverified"))),
        )
        rows_out.append(record)
    marks = [
        dict(
            flight=flight,
            image_id=int(ids[k]),
            marker_id=int(m[j, 1]),
            plane_error_m=error[j],
            dem_error_m=err_dem[j],
            cal2_error_m=err_alt[j],
            distance_to_calibration_m=distance[j],
            eligible=rows_out[k]["eligible"],
            strict_holdout=rows_out[k]["strict_holdout"],
        )
        for j, k in enumerate(i)
    ]
    return rows_out, marks, calibration


def write_csv(path, data):
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)
    tmp.replace(path)


def audit(full_calibration=False):
    OUT.mkdir(parents=True, exist_ok=True)
    terrain = Terrain("vufflens")
    photos, markers, provenance = [], [], {}
    calibration = None
    for flight, (name, date, count) in FLIGHTS.items():
        archive = DATA / name
        full = flight == "ign6" or full_calibration
        if full:
            verify(archive, name)
            with archive.open("rb") as handle:
                provenance[name] = hashlib.file_digest(handle, "sha256").hexdigest()
            container = ZipFile(archive)
        else:
            for key, (_, _, sha) in METADATA.items():
                provenance[key] = sha
            container = open_calibration()
        with container as z:
            img, gcp, calibration = assess(
                z, flight, terrain, full=full, calibration=calibration
            )
        photos.extend(img)
        markers.extend(gcp)
    verified = [r for r in photos if r["source_verified"]]
    require(len({r["sha256"] for r in verified}) == len(verified), "duplicate image")
    primary = [r for r in photos if r["strict_holdout"]]
    require(len(primary) == 110, "unexpected strict subset")
    target = OUT / "full" if full_calibration else OUT
    target.mkdir(parents=True, exist_ok=True)
    write_csv(target / "ledger.csv", photos)
    write_csv(target / "strict.csv", primary)
    write_csv(target / "checkpoints.csv", markers)
    for name in ("ledger.csv", "strict.csv", "checkpoints.csv"):
        provenance[name] = hashlib.sha256((target / name).read_bytes()).hexdigest()
    (target / "digest.json").write_text(json.dumps(provenance, indent=2) + "\n")
    print(json.dumps(provenance, indent=2))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--full-calibration", action="store_true")
    audit(cli.parse_args().full_calibration)
