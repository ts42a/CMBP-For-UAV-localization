"""Inventory two reserve surveys using byte ranges. Never decode pixels or run a matcher."""

import argparse
import bisect
import collections
import csv
import hashlib
import io
import json
import lzma
import math
import re
import time
import xml.etree.ElementTree as ET
import zipfile
import zlib
from datetime import datetime
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2] / "datasets/raw/p0_survey"
BASE = "https://zenodo.org/api/records/"
NORWAY = BASE + "24742622/files/boverbreen.zip/content"
UK = BASE + "10059050/files/"
TOTAL = 62_253_920_685
TAIL = 62_251_299_245
TAIL_PIN = "f18bbd5ec15c47864f0c4ade9cab6a2cccbf8b19fba0f64d51a24e29c3c7c823"
UK_PIN = "ca921a45e193969fee402cc9526658ddd784398caa4507ee5a477c62948abeaf"
SHEET_PIN = "25465f5d6a5a98ee3f3275455ace45c31ce1c474042fe2c72282e2b75d994b3f"
RANGE_PIN = "5da4f0209b330de7b83e33a3da34e729755845411b4c4876123605e20bb0ee2c"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_file(name, url, fetch, interval=None, pin=None):
    path = ROOT / name
    if not path.exists() and fetch:
        import requests

        start, end, total = interval or (0, 30226, 30227)
        temp = path.with_suffix(".part")
        path.parent.mkdir(exist_ok=True, parents=True)
        for retry in range(5):
            offset = start + (temp.stat().st_size if temp.exists() else 0)
            if offset == end + 1:
                break
            require(start <= offset <= end, "Invalid partial download")
            headers = {"Accept-Encoding": "identity", "Range": f"bytes={offset}-{end}"}
            try:
                with requests.get(
                    url, stream=True, timeout=(20, 60), headers=headers
                ) as response:
                    response.raise_for_status()
                    require(
                        response.status_code == 206
                        and response.headers.get("Content-Range")
                        == f"bytes {offset}-{end}/{total}",
                        "Server did not supply requested range",
                    )
                    with temp.open("ab") as out:
                        for block in response.iter_content(chunk_size=65536):
                            out.write(block)
            except requests.RequestException:
                if retry == 4:
                    raise
                time.sleep(2**retry)
        require(temp.stat().st_size == end - start + 1, "Short download")
        temp.replace(path)
    data = path.read_bytes()
    if interval:
        require(len(data) == interval[1] - interval[0] + 1, "Range size mismatch")
    if pin:
        require(digest(data) == pin, "Changed archive directory or control workbook")
    return data


class Window(io.BytesIO):
    """Represent a slice at its original offset, so zipfile can read Zip64 members."""

    def __init__(self, data, base):
        super().__init__(data)
        self.base = base

    def tell(self):
        return super().tell() + self.base

    def seek(self, offset, whence=0):
        return (
            super().seek(offset - (self.base if whence == 0 else 0), whence) + self.base
        )


def norway_ranges(infos):
    """Sample by release order and year, with all survey records retained."""
    groups = collections.defaultdict(list)
    for entry in infos:
        name = entry.filename
        if name.endswith(("readme.txt", ".csv")):
            groups[name].append(entry)
        elif (
            "/images/" in name
            and not entry.is_dir()
            and not name.lower().endswith(".db")
        ):
            parent = name.rsplit("/", 1)[0]
            if not name.lower().endswith(".jpg"):
                groups[parent].append(entry)
            elif parent.endswith("/part_1"):
                if name.endswith(("0001.JPG", "0001_V.JPG")):
                    groups[name].append(entry)
                elif "/2022/" in name or "/2023/" in name:
                    index = int(name[-8:-4])
                    groups[(parent, (index - 2) // 3)].append(entry)
    for items in groups.values():
        pad = 199 if items[-1].filename.endswith(".JPG") else 200
        yield (
            items[0].header_offset,
            items[-1].header_offset + items[-1].compress_size + pad,
            items,
        )


def controls_for_year(lines, year):
    # In the 2025 file the header uses semicolons but the body uses commas.
    header = lines[0].split("," if year == "2022" else ";")
    delimiter = "," if year in ("2022", "2025") else ";"
    rows = list(csv.DictReader(lines[1:], fieldnames=header, delimiter=delimiter))
    position = (
        ("Latitude", "Longitude", "Ellipsoidal height")
        if year == "2023"
        else ("Easting", "Northing", "Elevation")
    )
    require(len({row["Name"] for row in rows}) == len(rows), "Duplicate control")
    for row in rows:
        require(None not in row and None not in row.values(), "Malformed control")
        require(all(math.isfinite(float(row[k])) for k in position), "Invalid control")
    return rows


def norway(fetch, parts):
    data = read_file("bover.bin", NORWAY, fetch, (TAIL, TOTAL - 1, TOTAL), TAIL_PIN)
    archive = zipfile.ZipFile(Window(data, TAIL))
    infos = archive.infolist()
    names = [x.filename for x in infos if x.filename.endswith(".JPG")]
    by_parent = collections.defaultdict(list)
    for name in names:
        by_parent[name.rsplit("/", 1)[0]].append(name)
    members = {}
    for lo, hi, files in norway_ranges(infos):
        key = f"{lo}-{hi}"
        raw = read_file("ranges/" + key, NORWAY, fetch, (lo, hi, TOTAL))
        parts[key] = digest(raw)
        # The central directory is pinned above. zipfile checks each local name and CRC.
        with Window(raw, lo) as window:
            archive.fp = window
            for entry in files:
                checked = archive.read(entry)
                members[entry.filename] = (
                    checked[:120000] if entry.filename.endswith(".JPG") else checked
                )
    result = {}
    for year in ("2022", "2023", "2024", "2025"):
        prefix = "data_to_zenodo/UAV/" + year + "/"
        controls = (
            members[prefix + "gcp_" + year + ".csv"].decode("utf-8-sig").splitlines()
        )
        gcps = controls_for_year(controls, year)
        events, images, obs = {}, {}, {}
        logs = {}
        for name, content in members.items():
            if not name.startswith(prefix):
                continue
            parent = name.rsplit("/", 1)[0]
            if name.endswith(".MRK"):
                parsed = parse_events(content)
                logs[parent] = parsed
                names = by_parent[parent]
                require(list(parsed) == list(range(1, len(names) + 1)), "Missing event")
                for idx, photo in enumerate(names, start=1):
                    suffix = f"_{idx:04d}" + ("_V.JPG" if year == "2025" else ".JPG")
                    require(photo.endswith(suffix), "Nonsequential JPEG")
                    events[photo] = parsed[idx]
            if name.endswith(".JPG"):
                images[name] = content
            if name.endswith(".obs"):
                obs[parent] = content
        expected = {
            x.filename
            for x in infos
            if x.filename.startswith(prefix) and x.filename.endswith(".JPG")
        }
        require(events.keys() == expected, "Incomplete event coverage")
        require(logs.keys() == obs.keys(), "Missing GNSS recording")
        suspect = sum(check_epochs(obs[k], v) for k, v in logs.items())
        result[year] = dict(
            controls=len(gcps),
            rinex=len(obs),
            epochs_1980=suspect,
            **summary(events, images),
        )
    return result


def check_epochs(data, events):
    """Check only elapsed GPS time and coverage. No position solution is computed."""
    require(b"RINEX VERSION / TYPE" in data[:120], "RINEX header")
    header, body = data.split(b"END OF HEADER", 1)
    require(
        any(
            b"TIME OF FIRST OBS" in line and b"GPS" in line
            for line in header.splitlines()
        ),
        "Missing GPS time basis",
    )
    epochs = []
    suspect = 0
    for line in body.splitlines():
        if line.startswith(b">"):
            fields = line.split()
            if fields[7] != b"0" or int(fields[8]) == 0:
                continue
            stamp = datetime(*map(int, fields[1:6]))
            suspect += stamp.year == 1980
            epochs.append(
                (stamp - datetime(1980, 1, 6)).total_seconds() + float(fields[6])
            )
    require(all(a < b for a, b in zip(epochs, epochs[1:])), "Disordered GNSS")
    for time_gps, *_ in events.values():
        i = bisect.bisect_left(epochs, time_gps)
        require(
            0 < i < len(epochs) and epochs[i] - epochs[i - 1] < 0.20001,
            "Missing GNSS bracket",
        )
    return suspect


def parse_events(data):
    rows = {}
    for line in data.decode().splitlines():
        fields = line.split()
        index = int(fields[0])
        require(index not in rows, "Duplicate event")
        timestamp = int(fields[2].strip("[]")) * 604800 + float(fields[1])
        if rows:
            require(
                timestamp > next(reversed(rows.values()))[0],
                "Non-increasing event time",
            )
        lat, lon, alt = (float(x.split(",")[0]) for x in fields[6:9])
        rows[index] = timestamp, lat, lon, alt, fields[-1]
    return rows


def summary(events, photos):
    offsets, pitches, flags = [], [], []
    for name, header in photos.items():
        t, lat, lon, alt, quality = events[name]
        tags = {
            k.decode(): v
            for k, v in re.findall(rb'drone-dji:([A-Za-z]+)="([^"]+)"', header)
        }
        require(
            all(
                tags.get(k)
                for k in (
                    "DewarpData",
                    "CalibratedFocalLength",
                    "CalibratedOpticalCenterX",
                    "CalibratedOpticalCenterY",
                    "GimbalRollDegree",
                    "GimbalYawDegree",
                )
            ),
            "Missing camera fields",
        )
        require(abs(float(tags["GpsLatitude"]) - lat) < 1e-7, "Latitude disagreement")
        require(
            abs(float(tags.get("GpsLongitude", tags.get("GpsLongtitude"))) - lon)
            < 1e-7,
            "Longitude disagreement",
        )
        require(
            abs(float(tags["AbsoluteAltitude"]) - alt) < 0.02, "Height disagreement"
        )
        require(
            tags["RtkFlag"].decode() == quality.split(",")[0], "Fix flag disagreement"
        )
        pitches.append(float(tags["GimbalPitchDegree"]))
        flags.append(tags["DewarpFlag"].decode())
        with Image.open(io.BytesIO(header)) as image:
            capture = image.getexif().get_ifd(34665)[36867]
        dt = datetime.strptime(capture, "%Y:%m:%d %H:%M:%S") - datetime(1980, 1, 6)
        offsets.append(dt.total_seconds() - t)
    return dict(
        events=len(events),
        flags=dict(collections.Counter(r[-1] for r in events.values())),
        checked_jpegs=len(photos),
        pitch=[min(pitches), max(pitches)],
        dewarp_flags=sorted(set(flags)),
        clock_offset_span_s=round(max(offsets) - min(offsets), 4),
    )


# Phase 2 is a solid 7z archive. The final LZMA2 stream starts at member 18 of
# the last Phantom series. The pinned directory gives these sizes and CRC32s.
UK_MEMBERS = [
    (8734883, 261899562),
    (8760296, 3131260917),
    (8634567, 4271038253),
    (9224993, 133159038),
    (9069638, 2203410165),
    (8991045, 1190561139),
    (8896319, 3810904606),
    (8837010, 4214032858),
    (8796576, 758248002),
    (8739575, 2074854951),
    (8692036, 1534447822),
    (8668382, 14194924),
    (8708846, 4216370541),
    (8766938, 2721758655),
    (8805594, 2017952402),
    (2048, 2656232345),
    (342784, 735533095),
    (128, 1554741304),
    (1884311, 1969874064),
    (4151, 3997651282),
]


def workbook(data):
    with zipfile.ZipFile(io.BytesIO(data)) as book:
        strings = ET.fromstring(book.read("xl/sharedStrings.xml")).findall(".//{*}t")
        rows = ET.fromstring(book.read("xl/worksheets/sheet1.xml")).findall(".//{*}row")
        labels = []
        coordinates = []
        for i, row in enumerate(rows, 1):
            values = {}
            for cell in row.findall("{*}c"):
                value = cell.find("{*}v")
                if value is None:
                    continue
                column = cell.get("r")[0]
                values[column] = (
                    strings[int(value.text)].text
                    if cell.get("t") == "s"
                    else value.text
                )
            if i > 1 and "A" in values:
                labels.append(i)
            if set("HIJ").issubset(values) and all(
                values[k].replace(".", "").isdigit() for k in "HIJ"
            ):
                coordinates.append(i)
        return dict(
            labels=len(labels),
            coordinates=len(coordinates),
            aligned=labels == coordinates,
        )


def england(fetch, parts):
    gcp = read_file(
        "GCPsandCPs_coords.xlsx",
        UK + "GCPsandCPs_coords.xlsx/content",
        fetch,
        pin=SHEET_PIN,
    )
    url = UK + "Phase2.7z/content"
    size = 9_904_885_993
    tail = read_file(
        "Phase2.-524288.bin", url, fetch, (size - 524288, size - 1, size), UK_PIN
    )
    directory = lzma.LZMADecompressor(
        format=lzma.FORMAT_RAW, filters=[dict(id=lzma.FILTER_LZMA1, dict_size=0x30000)]
    ).decompress(tail[-(39 + 0x2628) : -39], max_length=0x24A2A)
    require(zlib.crc32(directory) == 0x070DA8A5, "Changed 7z directory")
    decoder = lzma.LZMADecompressor(
        format=lzma.FORMAT_RAW, filters=[dict(id=lzma.FILTER_LZMA2, dict_size=1 << 24)]
    )
    payload = bytearray()
    for i in range(6):
        lo = 9_226_544_581 + i * 25_000_000
        hi = lo + 24_999_999
        key = f"uk-{lo}-{hi}"
        block = read_file("ranges/" + key, url, fetch, (lo, hi, size))
        parts[key] = digest(block)
        payload.extend(decoder.decompress(block, max_length=40_000_000))
    photos = {}
    pos = 0
    for index, (length, crc) in enumerate(UK_MEMBERS, 18):
        raw = bytes(payload[pos : pos + length])
        require(len(raw) == length and zlib.crc32(raw) == crc, "UK member CRC mismatch")
        pos += length
        if index <= 32:
            photos[index] = raw[:120000]
        elif index == 36:
            obs = raw
    events = parse_events(raw)
    require(list(events) == list(range(1, 33)), "Unexpected UK events")
    return dict(
        control_sheet=workbook(gcp),
        epochs_1980=check_epochs(obs, events),
        **summary(events, photos),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="Download missing ranges")
    args = parser.parse_args()
    parts = {}
    data = dict(norway=norway(args.fetch, parts), england=england(args.fetch, parts))
    aggregate = digest(json.dumps(parts, sort_keys=True).encode())
    require(aggregate == RANGE_PIN, "Unexpected range digest")
    print(json.dumps(dict(range_digest=aggregate, **data), indent=2))


if __name__ == "__main__":
    main()
