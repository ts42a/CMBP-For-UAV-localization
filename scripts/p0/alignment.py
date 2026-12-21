"""Development-only association of photographs with pose records, never absolute truth.

Use the camera record as a unit. Pose, time and location must move together.
Image ID, frame number, simulated random seed and pilot assignment stay with the photograph.
"""

import csv
import hashlib
import io
import statistics
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "datasets/raw/UAV_VisLoc_dataset"
UPDATE = ROOT / "datasets/raw/p0_holdout/updated_v1.1.zip"
OUT = ROOT / "build/p0"
POSE = ("date", "lat", "lon", "height", "Omega", "Kappa", "Phi1", "Phi2")
UPDATE_SHA = "c0ac8ffac1ce218b77bf6c4993cc2869e2b3468f3f030a4b1f5b5b3ced5542f2"
CSV06_SHA = "c8b32740409fc20213c93ef4e779b1b46382c91e27c84a072c478464e8478e5f"


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def publisher_rows(region):
    if region not in {f"{i:02}" for i in range(1, 12)}:
        raise ValueError("Development flights only")
    with zipfile.ZipFile(UPDATE) as archive:
        data = archive.read(f"updated_v1.1/{region}/{region}-UAV-coordinates.csv")
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))


def pose_index(region, num):
    if region != "06":
        return num
    if 93 <= num <= 178:
        return num + 6
    if 179 <= num <= 184:
        return None
    return num


def check_motion(motion):
    """Require a unique best yaw lag in each run, independent of map matching."""
    results = {}
    for start, end, expected in [(1, 92, 0), (93, 178, 6), (185, 221, 0)]:
        pairs = [
            r
            for r in motion
            if r["flight"] == "06"
            and start < int(r["serial"]) <= end
            and r["usable"] == "1"
        ]
        if (
            len({int(r["serial"]) for r in pairs}) != len(pairs)
            or len(pairs) < (end - start) * 0.8
        ):
            raise ValueError("Insufficient distinct optical motion controls")
        errors = {}
        for lag in range(-12, 13):
            name = f"yaw_diff_{lag}"
            values = [float(r[name]) for r in pairs if r[name]]
            if len(values) < len(pairs) * 0.7 or not all(0 <= v <= 180 for v in values):
                raise ValueError("Incomplete or invalid yaw evidence")
            errors[lag] = statistics.median(values)
        if not errors[expected] < min(v for k, v in errors.items() if k != expected):
            raise ValueError("Motion does not support the proposed association")
        results[f"{start}-{end}"] = {
            "pairs": len(pairs),
            "best_lag": expected,
            "median_deg": errors[expected],
            "nominal_deg": errors[0],
        }
    return results


def verify_association():
    path = RAW / "06/06.csv"
    if sha(path) != CSV06_SHA or sha(UPDATE) != UPDATE_SHA:
        raise ValueError("Unexpected release, do not transfer this alignment")
    with path.open(newline="") as f:
        raw = {int(r["num"]): r for r in csv.DictReader(f)}
    # Newer release exposes the camera's original filenames. It omits 93–98
    # and retains the original coordinates. Its CSV is not independent GPS.
    new = publisher_rows("06")
    if [int(r["num"]) for r in new] != [i for i in raw if not 93 <= i <= 98]:
        raise ValueError("Different publisher sequence")
    for r in new:
        i = int(r["num"])
        if any(r[k] != raw[i][k] for k in ("filename", "lat", "lon", "date")):
            raise ValueError("Publisher no longer uses original records")
        camera = i + 258 if i <= 92 else i - 92 if i <= 184 else i - 86
        if r["attr_2"] != f"DSC_{camera:04}":
            raise ValueError("Different camera sequence")
    with (OUT / "controls/motion.csv").open(newline="") as f:
        return raw, check_motion(list(csv.DictReader(f)))


def adjusted_photos(frames):
    """Fresh, changed photographs only, for the post hoc benchmark rerun."""
    raw, _ = verify_association()
    if [r["filename"] for r in frames] != [r["filename"] for r in raw.values()]:
        raise ValueError("Different photograph population")
    output = []
    for frame in frames:
        num = int(frame["num"])
        if frame["region_folder"] != "06" or any(
            frame[k] != raw[num][k] for k in POSE + ("filename",)
        ):
            raise ValueError("Manifest differs from original release")
        src = pose_index("06", num)
        if src is None or src == num:
            continue
        image = RAW / "06/drone" / frame["filename"]
        output.append(
            {
                **frame,
                **{k: raw[src][k] for k in POSE},
                "image_path": str(image),
                "image_sha256": sha(image),
                "pose_source_num": src,
                "reference": "p0_association_v1_sensitivity",
            }
        )
    return output
