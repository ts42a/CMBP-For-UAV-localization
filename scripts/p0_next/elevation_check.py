"""Validate Swiss elevation against survey coordinates only. No photographs required."""

import hashlib
from io import BytesIO
import json
import numpy as np
from pyproj import Transformer
from zipfile import ZipFile

from .elevation import Terrain
from .elevation_fetch import ROOT
from .navigation_fetch import open_calibration

BUILD = ROOT / "build/p0_next"
RAW = ROOT / "datasets/raw"
GCP_CH = "2ff0dfa5743a13d274cb53c5315f42a016eea7f7025beaf68184cf528779797b"
GCP_WGS = "ad8113bf6bc1e9ff3b2a0234d6f23efa963a25d26519e6c6d749ca38c2401a19"
# REFRAME API: ln02tolhn95 -> lhn95tobessel -> lv95towgs84.
REFERENCE = {
    "vufflens": (
        (2531500, 1158000, 450),
        (6.545141414495712, 46.56975726623411, 499.9174783080816),
    ),
    "yverdon": (
        (2540600, 1181300, 450),
        (6.6608126074766485, 46.78021397557337, 499.733764779754),
    ),
}


def controls(site):
    if site == "yverdon":
        path = RAW / "p0_verified/heig/p4rtk_yverdon_2020/gcp/coord_points.csv"
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != GCP_CH:
            raise ValueError("Yverdon point file changed")
        _, e, n, h = np.loadtxt(BytesIO(data), delimiter=";", skiprows=1).T
        return e, n, h
    if site != "vufflens":
        raise ValueError(site)
    # Both flights reference the same network. Require both members and count once.
    path = RAW / "p0_navigation/ign6XL.zip"
    if not path.exists():
        # Provisional run during receipt of the full archive. The member is pinned.
        path = BUILD / "navigation/ign6.sparse"
    for flight in (6, 8):
        with ZipFile(path) if flight == 6 else open_calibration() as z:
            (member,) = [
                p for p in z.namelist() if p.endswith("/Camera/Data/GCPs/WGS84.txt")
            ]
            data = z.read(member)
        if hashlib.sha256(data).hexdigest() != GCP_WGS:
            raise ValueError(f"Flight {flight} control network changed")
    rows = np.loadtxt(BytesIO(data), comments=";")
    dms = np.array([1, 1 / 60, 1 / 3600])
    lat, lon = rows[:, 1:4] @ dms, rows[:, 4:7] @ dms
    tx = Transformer.from_crs(4326, 2056, always_xy=True, allow_ballpark=False)
    e, n = tx.transform(lon, lat, errcheck=True)
    return e, n, rows[:, 7]


def check(site):
    terrain = Terrain(site)
    sample, expected = REFERENCE[site]
    delta = np.array(terrain.to_wgs84(*sample)) - expected
    if not np.all(np.abs(delta) < [1e-8, 1e-8, 0.002]):
        raise ValueError(f"Unexpected conversion at {site}")
    e, n, h = controls(site)
    height = terrain.height if site == "vufflens" else terrain.ln02
    out = {"n": len(h), "reframe_delta_deg_deg_m": delta.tolist()}
    for key, mode in [("terrain", False), ("surface", True)]:
        d = height(e, n, surface=mode) - h
        out[key] = dict(
            mean_m=float(np.mean(d)),
            median_m=float(np.median(d)),
            rmse_m=float(np.sqrt(np.mean(d * d))),
            min_m=float(np.min(d)),
            max_m=float(np.max(d)),
            p95_abs_m=float(np.quantile(np.abs(d), 0.95)),
        )
    return out


if __name__ == "__main__":
    report = {site: check(site) for site in REFERENCE}
    dest = BUILD / "elevation/checks.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(dest.read_text())
