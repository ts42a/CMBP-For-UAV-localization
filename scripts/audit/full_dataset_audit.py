#!/usr/bin/env python3
"""Stage 2B full-release inventory and stats for UAV-VisLoc.

Streaming / incremental processing suitable for ~16 GB RAM.
Does not load full satellite GeoTIFFs into memory.
"""
from __future__ import annotations

import csv
import argparse
import hashlib
import json
import math
import statistics
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import tifffile

ROOT = Path(__file__).resolve().parents[2]  # repository root
RAW = ROOT / "datasets" / "raw"
FULL = ROOT / "datasets" / "full"
FULL_EXTRACT = RAW / "UAV_VisLoc_dataset"
SAMPLE = ROOT / "datasets" / "sample"
REPORTS = ROOT / "reports"
MANIFESTS = ROOT / "datasets" / "manifests"
ARCHIVE = RAW / "UAV_VisLoc_dataset.zip"
DOCUMENTED_UAV = 6742
DOCUMENTED_MAPS = 11

for p in (FULL, REPORTS, MANIFESTS):
    p.mkdir(parents=True, exist_ok=True)


def record_issue(issues, region, code, item, evidence, *, severity="definite"):
    issues.append({
        "severity": severity, "reason_code": code, "region": region,
        "item": item, "evidence": evidence,
    })


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def haversine_m(lat1, lon1, lat2, lon2) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


def sha256_file(path: Path, chunk: int = 8 * 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(chunk), b""):
            h.update(block)
    return h.hexdigest().upper()


def region_folders(root):
    return [p for p in root.iterdir() if p.is_dir() and p.name.isdigit()]


def find_extract_root() -> Path | None:
    """Locate extracted GitHub-layout tree (01..11 under datasets/full or datasets/raw/UAV_VisLoc_dataset)."""
    for base in (FULL_EXTRACT, FULL):
        if not base.is_dir():
            continue
        candidates = [base, *(child for child in base.iterdir() if child.is_dir())]
        for c in candidates:
            if (c / "01").is_dir() and (c / "11").is_dir():
                return c
        for c in candidates:
            if len(region_folders(c)) >= 5:
                return c
    return None


def list_range_csv(root: Path) -> Path | None:
    return next(root.glob("satellite*coordinates*range*.csv"), None)


# A missing or malformed raster must retain the same column order as a valid one.
SATELLITE_FIELDS = (
    "shape_h", "shape_w", "bands", "dtype", "tiled", "tile_w", "tile_h", "nodata",
    "crs_epsg", "geo_ascii", "gt_raster_type", "pixel_is_area", "tiepoint", "pixel_scale",
    "bounds_west", "bounds_east", "bounds_north", "bounds_south",
    "csv_LT_lat", "csv_LT_lon", "csv_RB_lat", "csv_RB_lon", "csv_vs_tif_delta_max",
    "georef_status", "error",
)


def inspect_satellite(path: Path, range_row: dict | None) -> dict:
    exists = path.exists()
    out = {
        "satellite_path": str(path), "filename": path.name,
        "size_bytes": path.stat().st_size if exists else "", "exists": exists,
        **dict.fromkeys(SATELLITE_FIELDS, ""),
    }
    if not exists:
        out["georef_status"] = "missing_file"
        return out
    try:
        with tifffile.TiffFile(path) as tif:
            page = tif.pages[0]
            shape = page.shape
            h = shape[0]
            w = shape[1] if len(shape) > 1 else 1
            bands = shape[2] if len(shape) == 3 else 1
            out.update(shape_h=h, shape_w=w, bands=bands, dtype=str(page.dtype),
                       tiled=page.is_tiled, tile_w=page.tilewidth, tile_h=page.tilelength)
            tags = page.tags
            if "GDAL_NODATA" in tags:
                out["nodata"] = tags["GDAL_NODATA"].value
            for tag, field in (("ModelTiepointTag", "tiepoint"), ("ModelPixelScaleTag", "pixel_scale"),
                               ("GeoAsciiParamsTag", "geo_ascii")):
                if tag in tags:
                    out[field] = str(tags[tag].value)
            if "GeoKeyDirectoryTag" in tags:
                keys = tags["GeoKeyDirectoryTag"].value
                # The header and each directory entry contain four unsigned shorts.
                try:
                    arr = list(keys)
                    for i in range(4, len(arr) - 3, 4):
                        key, loc, count, val = arr[i : i + 4]
                        if key == 2048:  # GeographicTypeGeoKey
                            out["crs_epsg"] = val
                        if key == 1025:  # GTRasterTypeGeoKey
                            out["gt_raster_type"] = val
                            out["pixel_is_area"] = val == 1
                except Exception as e:
                    out["error"] = f"geokey_parse:{e}"
            # bounds from tiepoint + scale + dims (PixelIsArea edge)
            if "ModelTiepointTag" in tags and "ModelPixelScaleTag" in tags:
                tp = tags["ModelTiepointTag"].value
                sc = tags["ModelPixelScaleTag"].value
                # tp: I,J,K, X,Y,Z — usually 0,0,0, lon, lat, 0
                west = float(tp[3])
                north = float(tp[4])
                sx, sy = float(sc[0]), float(sc[1])
                out.update(bounds_west=west, bounds_east=west + sx * w,
                           bounds_north=north, bounds_south=north - sy * h,
                           georef_status="embedded_geotiff")
            else:
                out["georef_status"] = "no_model_tags"
        if range_row:
            corners = {"west": "LT_lon", "north": "LT_lat", "east": "RB_lon", "south": "RB_lat"}
            for corner in corners.values():
                out[f"csv_{corner}"] = range_row.get(f"{corner}_map", "")
            try:
                out["csv_vs_tif_delta_max"] = max(
                    abs(float(out[f"bounds_{edge}"]) - float(out[f"csv_{corner}"]))
                    for edge, corner in corners.items()
                )
            except Exception:
                out["csv_vs_tif_delta_max"] = "compare_failed"
    except Exception as e:
        out["error"] = str(e)
        out["georef_status"] = "read_error"
    return out


def quantiles(vals: list[float], qs=(0.5, 0.9, 0.95, 0.99)) -> dict:
    if not vals:
        return {f"q{int(q*100)}": "" for q in qs}
    s = sorted(vals)
    out = {}
    for q in qs:
        idx = min(len(s) - 1, max(0, int(round(q * (len(s) - 1)))))
        out[f"q{int(q*100)}"] = s[idx]
    return out


def parse_ts(s: str):
    s = (s or "").strip()
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def measure_summary(values):
    """Reuse one median calculation per variable across the flight and region reports."""
    return {
        "min": min(values, default=""),
        "median": statistics.median(values) if values else "",
        "max": max(values, default=""),
    }


def inventory_region(region_id: str, region_dir: Path, range_by_map: dict, issues: list) -> dict:
    drone_dir = region_dir / "drone"
    csv_path = region_dir / f"{region_id}.csv"
    jpgs = {}
    if drone_dir.is_dir():
        for p in drone_dir.iterdir():
            if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg"}:
                jpgs[p.name.upper()] = p

    rows = []
    headers = []
    if csv_path.exists():
        with csv_path.open(encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            headers = list(reader.fieldnames or [])
            rows = list(reader)
    else:
        record_issue(issues, region_id, "missing_region_csv", str(csv_path), "expected XX.csv absent")

    # mapname alias: try 03.tif and satellite03.tif
    range_row = range_by_map.get(f"{region_id}.tif") or range_by_map.get(f"satellite{region_id}.tif")
    region_label = (range_row or {}).get("region", "")

    # correspondence
    names = (r.get("filename", "").strip().upper() for r in rows)
    dup_counts = Counter(name for name in names if name)
    missing = sorted(dup_counts.keys() - jpgs.keys())
    orphans = sorted(jpgs.keys() - dup_counts.keys())
    dups = [k for k, v in dup_counts.items() if v > 1]
    for name in missing:
        record_issue(issues, region_id, "missing_image_for_csv_row", name,
                     f"listed in {csv_path.name} but no matching file under drone/")
    for name in orphans:
        record_issue(issues, region_id, "orphan_image", name, "JPG present without CSV row")
    for name in dups:
        record_issue(issues, region_id, "duplicate_csv_filename", name,
                     f"filename appears {dup_counts[name]} times in CSV")

    measures = {key: [] for key in ("height", "Omega", "Kappa", "Phi1", "Phi2")}
    lats, lons, dates, ordered, manifest_rows = [], [], [], [], []
    invalid = usable_meta = 0
    for r in rows:
        fn = (r.get("filename") or "").strip()
        img = jpgs.get(fn.upper())
        valid_coords = False
        try:
            lat, lon = float(r["lat"]), float(r["lon"])
            valid_coords = -90 <= lat <= 90 and -180 <= lon <= 180
            # Timing uses all finite pairs, even if a separate metadata field fails.
            ts = parse_ts(r.get("date", ""))
            if ts is not None and math.isfinite(lat) and math.isfinite(lon):
                ordered.append((ts, lat, lon, r.get("filename", "")))
            values = {"height": float(r["height"])}
            values.update({key: float(r.get(key, "nan")) for key in measures if key != "height"})
        except (KeyError, TypeError, ValueError) as e:
            invalid += 1
            record_issue(issues, region_id, "unparseable_metadata_row", fn, str(e))
        else:
            if valid_coords:
                lats.append(lat)
                lons.append(lon)
                usable_meta += int(img is not None)
            else:
                invalid += 1
                record_issue(issues, region_id, "invalid_coordinates", fn,
                             f"lat={r.get('lat')} lon={r.get('lon')}")
            for key, value in values.items():
                if math.isfinite(value):
                    measures[key].append(value)
                elif key == "height":
                    record_issue(issues, region_id, "nonfinite_height", fn, r[key], severity="investigate")
            dates.append(r.get("date", ""))

        # Coordinate validity is independent of orientation and does not certify ground truth.
        manifest_rows.append({
            "region_folder": region_id, "map_id": region_id, "flight_id": region_id,
            "num": r.get("num", ""), "filename": fn,
            "image_path": str(img) if img else "", "image_exists": img is not None,
            **{field: r.get(field, "") for field in ("date", "lat", "lon", *measures)},
            "region_label_from_range_csv": region_label,
            "metadata_valid_coords": valid_coords and img is not None,
        })

    ordered.sort(key=lambda x: x[0])
    dt_s, dist_m = [], []
    for a, b in zip(ordered, ordered[1:]):
        dt_s.append((b[0] - a[0]).total_seconds())
        dist_m.append(haversine_m(a[1], a[2], b[1], b[2]))

    timing = measure_summary(dt_s)
    q_dist = quantiles(dist_m)
    # large gaps: > q99 or > 5x median
    med = q_dist.get("q50") or (statistics.median(dist_m) if dist_m else None)
    large_gaps = []
    if dist_m and med:
        thr = max(float(q_dist.get("q99") or 0), 5 * float(med))
        for i, d in enumerate(dist_m):
            if d >= thr and d > 0:
                large_gaps.append((ordered[i][3], ordered[i + 1][3], d))

    sat_paths = sorted(region_dir.glob("satellite*.tif"))
    sat_meta_list = []
    canonical = region_dir / f"satellite{region_id}.tif"
    if not sat_paths:
        record_issue(issues, region_id, "missing_satellite_tif", f"satellite{region_id}.tif",
                     "no satellite*.tif under region folder")
    elif not canonical.exists() and len(sat_paths) > 1:
        record_issue(issues, region_id, "multi_tile_satellite_map", ",".join(p.name for p in sat_paths),
                     f"canonical {canonical.name} absent; {len(sat_paths)} tile GeoTIFFs present", severity="investigate")
    for sp in sat_paths:
        sm = inspect_satellite(sp, range_row)
        sat_meta_list.append(sm)
        if sm.get("georef_status") not in {"embedded_geotiff"}:
            record_issue(issues, region_id, "satellite_georef_incomplete", sp.name,
                         sm.get("georef_status") or sm.get("error"), severity="investigate")
        else:
            delta = sm.get("csv_vs_tif_delta_max")
            if isinstance(delta, (int, float)) and delta > 1e-6:
                record_issue(issues, region_id, "satellite_bounds_csv_mismatch", sp.name,
                             f"max_abs_delta={delta} (tile may be chip not full map)", severity="investigate")
    sat_meta = sat_meta_list[0] if sat_meta_list else inspect_satellite(canonical, range_row)

    satellite_file = "|".join(p.name for p in sat_paths)
    measure_fields = {
        f"{field}_{stat}": value
        for field, values in measures.items()
        for stat, value in measure_summary(values).items()
    }
    flight_stats = {
        "flight_id": region_id,
        "region_folder": region_id,
        "map_id": region_id,
        "region_label": region_label,
        "relationship_note": "README/Fig.2: one satellite map encompasses images from a single drone flight; folder id shared across map/flight/CSV",
        "platform": "unknown",
        "camera": "unknown",
        "platform_camera_evidence": "not stated per-region in release files; paper: mix of fixed-wing and multi-rotor; sample JPGs had no EXIF",
        "n_csv_rows": len(rows),
        "n_jpg": len(jpgs),
        "n_usable_metadata_coords": usable_meta,
        "n_missing_images": len(missing),
        "n_orphan_images": len(orphans),
        "n_duplicate_filenames": len(dups),
        "n_invalid_coord_rows": invalid,
        "date_min": min((d for d in dates if d), default=""),
        "date_max": max((d for d in dates if d), default=""),
        "date_source": "CSV column date",
        "timezone": "unresolved",
        "height_col": "height",
        "height_ref": "unresolved (AGL/AMSL/ellipsoid not stated)",
        **measure_fields,
        "phi_convention_note": "Paper footnote: Phi is drone heading; 0=due east; north positive; south negative; range [-180,180]. CSV has Phi1/Phi2; Phi1 preferred per README. Units degrees per paper.",
        "lat_min": min(lats, default=""),
        "lat_max": max(lats, default=""),
        "lon_min": min(lons, default=""),
        "lon_max": max(lons, default=""),
        "temporal_dt_median_s": timing["median"],
        "temporal_dt_max_s": timing["max"],
        "ground_spacing_median_m": q_dist.get("q50", ""),
        "ground_spacing_q90_m": q_dist.get("q90", ""),
        "ground_spacing_q95_m": q_dist.get("q95", ""),
        "ground_spacing_q99_m": q_dist.get("q99", ""),
        "ground_spacing_max_m": max(dist_m, default=""),
        "n_large_ground_gaps": len(large_gaps),
        "large_gap_examples": "; ".join(f"{a}->{b}:{d:.1f}m" for a, b, d in large_gaps[:5]),
        "satellite_file": satellite_file,
        "csv_headers": "|".join(headers),
    }

    region_stats = {
        **{key: flight_stats[key] for key in (
            "region_folder", "map_id", "flight_id", "region_label",
            "n_jpg", "n_csv_rows", "n_usable_metadata_coords",
        )},
        "satellite_exists": bool(sat_paths),
        "satellite_georef_status": "|".join(sm.get("georef_status", "") for sm in sat_meta_list),
        "satellite_crs_epsg": sat_meta.get("crs_epsg", "") if sat_meta_list else "",
        "satellite_bounds_delta_max": "|".join(str(sm.get("csv_vs_tif_delta_max", "")) for sm in sat_meta_list),
        **{key: flight_stats[key] for key in (
            "lat_min", "lat_max", "lon_min", "lon_max", "height_min", "height_median",
            "height_max", "date_min", "date_max",
        )},
    }

    rel = {
        "region_folder": region_id,
        "map_file": satellite_file,
        "flight_id": region_id,
        "pose_csv": csv_path.name if csv_path.exists() else "",
        "range_csv_mapname": (range_row or {}).get("mapname", ""),
        "region_label": region_label,
        "relationship": "folder_id_shared: README states each satellite map covers UAV images from a single drone flight",
        "evidence": "GitHub README Fig.2 caption; sample README_example.txt; paper §II",
        "n_images": len(jpgs),
        "n_csv_rows": len(rows),
        "join_status": "ok_1to1" if not missing and not orphans and not dups and len(rows) == len(jpgs) else "mismatch",
    }

    return {
        "manifest_rows": manifest_rows,
        "flight_stats": flight_stats,
        "region_stats": region_stats,
        "relationship": rel,
        "sat_meta": sat_meta,
        "sat_meta_list": sat_meta_list,
        "n_jpg": len(jpgs),
        "file_entries": [],
    }


def walk_inventory(root: Path) -> list[dict]:
    rows = []
    for p in root.rglob("*"):
        if p.is_file():
            rel = p.relative_to(root).as_posix()
            rows.append({"relative_path": rel, "extension": p.suffix.lower(), "size_bytes": p.stat().st_size})
    return rows


def compare_sample_region03(full_root: Path, issues: list) -> list[dict]:
    """Hash-compare sample vs full region 03 for CSV and a few images; size-compare satellite."""
    out = []
    def prefix_hash(path):
        with path.open("rb") as f:
            return hashlib.sha256(f.read(16 * 1024 * 1024)).hexdigest().upper()

    for label in ("03.csv", "03_0001.JPG", "03_0385.JPG", "03_0768.JPG", "satellite03.tif"):
        rel = Path("03", "drone", label) if label.endswith(".JPG") else Path("03", label)
        a, b = SAMPLE / rel, full_root / rel
        row = {"item": label, "sample_exists": a.exists(), "full_exists": b.exists()}
        out.append(row)
        satellite = label.endswith(".tif")
        if not (row["sample_exists"] and row["full_exists"]):
            if not satellite:
                row["identical"] = False
            continue

        sa, sb = a.stat().st_size, b.stat().st_size
        row.update(sample_size=sa, full_size=sb)
        if satellite:
            # Large raster comparison checks size and the first 16 MiB only.
            row["identical"] = sa == sb
            row["sample_prefix16mb_sha256"] = prefix_hash(a)
            row["full_prefix16mb_sha256"] = prefix_hash(b)
            row["prefix_identical"] = row["sample_prefix16mb_sha256"] == row["full_prefix16mb_sha256"]
        elif sa == sb and sa < 50_000_000:
            row.update(sample_sha256=sha256_file(a), full_sha256=sha256_file(b))
            row["identical"] = row["sample_sha256"] == row["full_sha256"]
        else:
            row.update(identical=sa == sb, note="size_compare_only" if sa >= 50_000_000 else "")
        if not row["identical"] or not row.get("prefix_identical", True):
            code = "sample_vs_full_satellite03_differs" if satellite else "sample_vs_full_region03_differs"
            record_issue(issues, "03", code, label, str(row), severity="investigate")
    return out


def flatten_issues(issues: list[dict]) -> list[dict]:
    return [
        {
            "severity": i.get("severity", ""),
            "category": i.get("category", i.get("reason_code", "")),
            "reason_code": i.get("reason_code", ""),
            "region": i.get("region", ""),
            "item": i.get("item", ""),
            "detail": i.get("detail", i.get("evidence", "")),
            "evidence": i.get("evidence", ""),
        }
        for i in issues
    ]


def verify_github_release_layout(root: Path, issues: list) -> dict:
    """Distinguish IntelliSensing GitHub layout from Zenodo tile-release."""
    markers = list(root.rglob("UAV-image")) + list(root.rglob("satellite-tile"))
    has_readme = (root / "README_dataset.txt").exists()
    regions = len(region_folders(root))
    ok = has_readme and not markers and regions == DOCUMENTED_MAPS
    if markers:
        record_issue(issues, "ALL", "zenodo_layout_detected", "folder layout",
                     "UAV-image or satellite-tile paths found")
    return {
        "release_class": "github_intellisensing" if ok else "unknown_or_mixed",
        "readme_present": has_readme,
        "zenodo_markers": len(markers),
        "region_folders": regions,
    }


def write_csv(path: Path, rows: list[dict], fieldnames: list[str] | None = None) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields = fieldnames or list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def main() -> int:
    import shutil
    global REPORTS
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reports-dir', type=Path, default=REPORTS)
    REPORTS = parser.parse_args().reports_dir
    REPORTS.mkdir(parents=True, exist_ok=True)

    root = find_extract_root()
    if root is None:
        print("EXTRACT_NOT_READY", FULL, FULL_EXTRACT)
        return 3
    print("ROOT", root)

    archive_info = {"path": str(ARCHIVE), "present": ARCHIVE.exists()}
    if ARCHIVE.exists():
        archive_info["size_bytes"] = ARCHIVE.stat().st_size
        with zipfile.ZipFile(ARCHIVE, "r") as zf:
            archive_info["zip_testzip"] = zf.testzip()
            archive_info["zip_entries"] = len(zf.namelist())
        print("Computing archive SHA256...")
        archive_info["sha256_local"] = sha256_file(ARCHIVE)
        (RAW / "UAV_VisLoc_dataset.zip.sha256.txt").write_text(
            archive_info["sha256_local"] + "\n", encoding="utf-8"
        )
    else:
        archive_info["note"] = "local integrity SHA256 skipped — zip not present; using manual extract only"
    range_path = list_range_csv(root)
    range_rows = []
    if range_path:
        with range_path.open(encoding="utf-8", newline="") as f:
            range_rows = list(csv.DictReader(f))
    else:
        print("NO_RANGE_CSV")

    range_by_map = {r.get("mapname", "").strip(): r for r in range_rows}
    issues = []
    layout = verify_github_release_layout(root, issues)
    regions = []
    for folder in sorted(region_folders(root), key=lambda p: int(p.name)):
        print("REGION", folder.name, flush=True)
        regions.append(inventory_region(folder.name, folder, range_by_map, issues))

    manifest_all = [row for r in regions for row in r["manifest_rows"]]
    sat_metas = [meta for r in regions for meta in (r["sat_meta_list"] or [r["sat_meta"]])]
    total_jpg = sum(r["n_jpg"] for r in regions)
    region_stats = [r["region_stats"] for r in regions]
    file_inv = walk_inventory(root)
    sample_cmp = compare_sample_region03(root, issues)

    # capture date comparison: flight CSV dates vs satellite (unknown acquisition)
    capture_rows = [
        {
            "region_folder": rs["region_folder"],
            "flight_date_min": rs["date_min"],
            "flight_date_max": rs["date_max"],
            "flight_date_source": "pose CSV date column (capture metadata per README)",
            "flight_timezone": "unresolved",
            "satellite_acquisition_date": "not documented in README/sample/release CSV",
            "satellite_date_source": "none found in release files; paper does not provide per-map acquisition dates",
            "file_mtime_note": "filesystem mtime is download/extract time — not used as acquisition date",
            "comparison": "cannot compare flight vs satellite acquisition dates — satellite acquisition date absent",
        }
        for rs in region_stats
    ]

    # counts check
    n_maps = len(regions)
    if total_jpg != DOCUMENTED_UAV:
        record_issue(issues, "ALL", "uav_count_mismatch_vs_docs", "jpg_count",
                     f"actual={total_jpg} documented={DOCUMENTED_UAV}",
                     severity="investigate" if abs(total_jpg - DOCUMENTED_UAV) < 50 else "definite")
    if n_maps != DOCUMENTED_MAPS:
        record_issue(issues, "ALL", "map_count_mismatch_vs_docs", "region_folders",
                     f"actual={n_maps} documented={DOCUMENTED_MAPS}")

    write_csv(MANIFESTS / "manifest.csv", manifest_all)
    write_csv(MANIFESTS / "full_file_inventory.csv", file_inv)
    write_csv(MANIFESTS / "flight_map_relationships.csv", [r["relationship"] for r in regions])
    write_csv(MANIFESTS / "satellite_metadata.csv", sat_metas)
    write_csv(REPORTS / "flight_stats.csv", [r["flight_stats"] for r in regions])
    write_csv(REPORTS / "region_stats.csv", region_stats)
    write_csv(REPORTS / "full_frame_issues.csv", flatten_issues(issues))
    write_csv(REPORTS / "capture_date_comparison.csv", capture_rows)
    write_csv(REPORTS / "sample_vs_full_region03.csv", sample_cmp)

    free = shutil.disk_usage(ROOT).free
    summary = {
        "generated_at": utc_now(),
        "extract_root": str(root),
        "release_layout": layout,
        "archive": archive_info,
        "n_jpg": total_jpg,
        "n_maps": n_maps,
        "n_satellite_rasters": len(sat_metas),
        "documented_uav": DOCUMENTED_UAV,
        "documented_maps": DOCUMENTED_MAPS,
        "n_issues": len(issues),
        "range_csv": str(range_path) if range_path else "",
        "n_range_rows": len(range_rows),
        "capacity_free_bytes": free,
        "manifest_rows": len(manifest_all),
    }
    (REPORTS / "full_audit_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print("SUMMARY", summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
