"""Run the frozen model in a read-restricted macOS process with one outstanding request."""

from pathlib import Path
import os
import sys
import json
import hashlib
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "build/p1"
MAPS = ROOT / "build/p0_next/maps"
PRIVATE = ROOT / "build/p0_next/custody"
DINO = Path.home() / ".cache/torch/hub"
PIN = ROOT / "configs/p0_next_lock.json"
TRUST = "1cf658f72d1dc8e5c25e87f68b666c71c2ff116615f74577803282471aa1f4e7"
SITES = ("yverdon", "vufflens")
STATIC = BASE / "static"
RUN = BASE / "run"
EXEC = ROOT / "configs/p1_execution.json"
ROLES = ("smoke", "embeddings", "texture", "predict", "match")


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def check(condition, message):
    if not condition:
        raise ValueError(message)


def profile(role, site, scratch):
    check(role in ROLES and site in SITES, "Unexpected role or site")
    allowed = [
        ROOT / ".venv",
        ROOT / "build/python",
        ROOT / "scripts",
        ROOT / "configs/runtime_settings_v1.json",
        ROOT / "configs/dinov2_artifacts_v1.json",
        ROOT / "configs/matcher_stage4_frozen.yaml",
    ]
    if role in ("embeddings", "smoke", "match"):
        allowed.extend(
            [
                DINO / "facebookresearch_dinov2_main",
                DINO / "checkpoints/dinov2_vits14_pretrain.pth",
            ]
        )
    if role in ("smoke", "predict"):
        allowed.extend(
            ROOT / "build/p0/transfer" / k
            for k in ("frozen_model.json", "selection.json")
        )
    if role in ("embeddings", "texture", "predict", "match"):
        allowed.extend(MAPS / (site + ext) for ext in (".npy", ".json"))
    if role in ("predict", "match"):
        allowed.append(
            STATIC / (site + (".embedding.npy" if role == "match" else ".texture.npy"))
        )

    # No user files, other projects, old runs, custody files, raw archives, streams or result files.
    def quote(x):
        return json.dumps(str(x))

    rules = [
        "(version 1)",
        "(allow default)",
        "(deny network*)",
        "(deny file-write*)",
        '(deny file-read* (subpath "/Volumes") (subpath "/Users") (subpath "/private"))',
    ]
    rules.append(f"(allow file-read* (literal {quote(ROOT)}))")
    rules.append(f"(allow file-read* file-write* (subpath {quote(scratch)}))")
    for p in allowed:
        rules.append(f"(allow file-read* (subpath {quote(p)}))")
        for parent in p.parents:
            if parent != Path("/"):
                rules.append(f"(allow file-read-metadata (literal {quote(parent)}))")
    rules.extend(
        [
            '(allow file-read* (subpath "/private/etc"))',
            '(allow file-read* (subpath "/private/var/db/timezone"))',
        ]
    )
    return "\n".join(dict.fromkeys(rules))


def start(role, site, args=(), *, threads=2):
    scratch = tempfile.TemporaryDirectory(prefix="isolated-", dir=BASE)
    env = {
        "TMPDIR": scratch.name,
        "PATH": "/usr/bin:/bin",
        "LANG": "en_US.UTF-8",
        "HOME": str(Path.home()),
        "TORCH_HOME": str(DINO.parent),
        "CMBL_EXECUTION_BACKEND": "mac-cpu",
        "PYTHONDONTWRITEBYTECODE": "1",
        "OMP_NUM_THREADS": str(threads),
        "VECLIB_MAXIMUM_THREADS": str(threads),
        "OPENBLAS_NUM_THREADS": str(threads),
        "MKL_NUM_THREADS": str(threads),
        "LOKY_MAX_CPU_COUNT": str(threads),
        "MPLCONFIGDIR": scratch.name,
        "PYTHONHASHSEED": "0",
    }
    child = subprocess.Popen(
        [
            "/usr/bin/sandbox-exec",
            "-p",
            profile(role, site, scratch.name),
            sys.executable,
            "-B",
            "-m",
            "scripts.p1.worker",
            role,
            site,
            *map(str, args),
        ],
        cwd=ROOT,
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        close_fds=True,
    )

    child.scratch = scratch
    return child


def probe():
    # Open actual paths, never consume their contents. ENOENT would not establish isolation.
    for path in [
        PRIVATE / "attempts.csv",
        PRIVATE / "local.key",
        PRIVATE / "photos.csv",
        ROOT / "datasets/raw/p0_navigation/ign6XL.zip",
        ROOT / "build/p0/reference_v1/ledger.csv",
        ROOT / "build/p0_next/UAV-P0-Swiss-Evidence/SHA256.json",
    ]:
        try:
            with path.open("rb"):
                raise PermissionErrorTest("Unauthorized read")
        except PermissionError:
            pass
    check(not os.access(BASE, os.W_OK), "Worker may write to run directory")


class PermissionErrorTest(RuntimeError):
    pass
