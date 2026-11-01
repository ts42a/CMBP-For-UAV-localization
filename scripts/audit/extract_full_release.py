"""Validate and unpack the release into the canonical datasets/raw dataset layout."""
from __future__ import annotations

import os
import shutil
import stat
import tempfile
import zipfile
import zlib
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "datasets" / "raw" / "UAV_VisLoc_dataset.zip"
DEST = ROOT / "datasets" / "raw" / "UAV_VisLoc_dataset"


def file_crc(path: Path) -> int:
    crc = 0
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(8 * 1024 * 1024), b""):
            crc = zlib.crc32(chunk, crc)
    return crc & 0xFFFFFFFF


def extract_release(archive: Path, destination: Path) -> int:
    """Reject unsafe members before writing; resume only files with matching CRCs.

    Archives may contain region folders directly or inside one wrapper folder.
    Files are replaced atomically so interrupted extraction can be resumed.
    """
    destination = Path(destination).absolute()
    if destination.is_symlink():
        raise ValueError(f"Symlink extraction destination: {destination}")
    destination = destination.resolve()
    with zipfile.ZipFile(archive) as zf:
        entries = []
        for info in zf.infolist():
            name = info.filename
            path = PurePosixPath(name)
            mode = info.external_attr >> 16
            if (not path.parts or path.is_absolute() or ".." in path.parts
                    or "\\" in name or ":" in name
                    or stat.S_IFMT(mode) not in (0, stat.S_IFREG, stat.S_IFDIR)):
                raise ValueError(f"Unsafe archive member: {name}")
            entries.append((info, path))
        files = [(info, path) for info, path in entries if not info.is_dir()]
        if not files:
            raise ValueError("Empty dataset archive")
        # Remove a shared wrapper only when it isn't a region folder.
        first = {path.parts[0] for _, path in files}
        strip = int(len(first) == 1 and all(len(path.parts) > 1 for _, path in files)
                    and next(iter(first)) not in {f"{i:02d}" for i in range(1, 12)})
        seen = set()
        targets = []
        for info, path in entries:
            parts = path.parts[strip:]
            if not parts:
                continue
            relative = Path(*parts)
            normalized = relative.as_posix().casefold()
            if normalized in seen:
                raise ValueError(f"Duplicate archive member: {info.filename}")
            seen.add(normalized)
            target = destination / relative
            if any(p.is_symlink() for p in (target, *target.parents)):
                raise ValueError(f"Symlink in extraction path: {target}")
            if target.exists() and target.is_dir() != info.is_dir():
                raise ValueError(f"Conflicting extraction path: {target}")
            if any(p.exists() and not p.is_dir() for p in target.parents):
                raise ValueError(f"Non-directory extraction parent: {target}")
            targets.append((info, target))
        file_targets = {target for info, target in targets if not info.is_dir()}
        if any(parent in file_targets for _, target in targets for parent in target.parents):
            raise ValueError("Archive file conflicts with a directory path")
        pending = [(info, target) for info, target in targets if not info.is_dir()
                   and not (target.is_file() and target.stat().st_size == info.file_size
                            and file_crc(target) == info.CRC)]
        remaining = sum(info.file_size for info, _ in pending)
        destination.parent.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(destination.parent).free < remaining:
            raise OSError(f"Insufficient free space: need {remaining} bytes for extraction")
        for info, target in targets:
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
        for info, target in pending:
            target.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(prefix=target.name + ".", suffix=".tmp", dir=target.parent)
            try:
                with os.fdopen(fd, "wb") as out, zf.open(info) as source:
                    shutil.copyfileobj(source, out, 8 * 1024 * 1024)
                    out.flush()
                    os.fsync(out.fileno())
                os.replace(tmp, target)
            finally:
                if os.path.exists(tmp):
                    os.unlink(tmp)
        return len(pending)


def main() -> int:
    if not ARCHIVE.is_file():
        print("MISSING_ARCHIVE", ARCHIVE)
        return 2
    try:
        written = extract_release(ARCHIVE, DEST)
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print("EXTRACT_FAILED", exc)
        return 1
    print("EXTRACT_DONE", DEST, "files_written", written)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
