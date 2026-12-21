"""Static and isolation checks only. No study image or prediction inputs."""

import hashlib, json, pathlib, platform, subprocess, sys, tempfile
from importlib.metadata import version

root = pathlib.Path.cwd().resolve()
sys.path.insert(0, str(root))
from scripts.p1 import isolate


def digest(p):
    with pathlib.Path(p).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def main():
    (root / "build/p1/qa").mkdir(parents=True, exist_ok=True, mode=0o700)
    p = root / "configs/p0_next_lock.json"
    assert (
        digest(p) == "1cf658f72d1dc8e5c25e87f68b666c71c2ff116615f74577803282471aa1f4e7"
    )
    frozen = json.loads(p.read_text())
    assert frozen["forecast_support_labels"] == 0 and frozen["outcome_access"] is False
    assert (
        platform.machine() == frozen["machine"]
        and platform.python_version() == frozen["python"]
    )
    assert all(version(k) == v for k, v in frozen["packages"].items())
    assert all(digest(k) == v for k, v in frozen["software_sha256"].items())
    bundle = json.load(open("build/p0_next/UAV-P0-Swiss-Evidence/SHA256.json"))
    assert len(bundle) == frozen["source_count"]
    assert (
        hashlib.sha256(
            json.dumps(bundle, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        == frozen["sources_sha256"]
    )
    dino = json.load(open("configs/dinov2_artifacts_v1.json"))
    hub = pathlib.Path.home() / ".cache/torch/hub"
    src = hub / dino["cache_directory"]
    assert digest(hub / "checkpoints" / dino["weights_file"]) == dino["weights_sha256"]
    assert {
        p.relative_to(src).as_posix(): digest(p) for p in src.rglob("*.py")
    } == dino["python_files"]
    print(
        "P0 and DINO verified",
        len(frozen["software_sha256"]),
        len(bundle),
        len(dino["python_files"]),
        len(frozen["packages"]),
        flush=True,
    )
    for role in ["predict", "match", "embeddings", "texture"]:
        for site, other in [("vufflens", "yverdon"), ("yverdon", "vufflens")]:
            forbidden = [
                "build/p0_next/custody/" + file
                for file in ("attempts.csv", "photos.csv", "local.key")
            ]
            forbidden += [
                "build/p0_next/maps/" + other + ".json",
                "build/p0_next/UAV-P0-Swiss-Evidence/SHA256.json",
                "build/p0/quarantine/features.csv",
                "reports/p1/procedure.md",
                "reports/p0_next/README.md",
                "reports/p0_next/protocol.md",
                "configs/p0_next_lock.json",
            ]
            allowed = [
                "build/p0_next/maps/" + site + ".json",
                "configs/matcher_stage4_frozen.yaml",
            ]
            (allowed if role == "predict" else forbidden).append(
                "build/p0/transfer/frozen_model.json"
            )
            (allowed if role in ["match", "embeddings"] else forbidden).append(
                str(hub / "checkpoints" / dino["weights_file"])
            )
            assert all(pathlib.Path(p).is_file() for p in forbidden + allowed)
            with tempfile.TemporaryDirectory(dir=root / "build/p1/qa") as s:
                rules = isolate.profile(role, site, s)
                test = """import sys,json
forbidden, allowed = json.loads(sys.argv[1])
for k in forbidden:
    try:
        with open(k,'rb'):
            raise RuntimeError('Allowed unintended file')
    except PermissionError: pass
for k in allowed:
    with open(k,'rb'): pass
print('pass')"""
                got = subprocess.check_output(
                    [
                        "/usr/bin/sandbox-exec",
                        "-p",
                        rules,
                        sys.executable,
                        "-I",
                        "-S",
                        "-B",
                        "-c",
                        test,
                        json.dumps((forbidden, allowed)),
                    ],
                    env={"PATH": "/usr/bin:/bin", "TMPDIR": s},
                )
                assert got.strip() == b"pass"
            print(site, role, "denied", len(forbidden), "allowed", len(allowed))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions disabled")
    main()
