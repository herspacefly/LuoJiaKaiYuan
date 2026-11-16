"""Build the reviewed D08 fixed-object pack consumed by the T-B08 demo.

This operator tool only materializes object bodies already produced and checked
by ``infra.scanner.prepare.fixed_packets``. It disables hooks and inherited Git
configuration and never checks out or executes repository content.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from infra.scanner.prepare import fixed_packets, sha


CASES = (
    "clean-first-scan",
    "native-github-pat-negative",
    "native-github-pat-positive",
    "native-github-pat-ignore-attempt",
    "native-history-removed",
    "native-history-renamed",
    "native-tag",
    "native-new-ref",
    "native-new-tag",
    "native-cross-ref",
    "native-multi-ref",
    "native-incremental",
    "clean-delete",
    "fault-incomplete-objects",
    "fault-missing-rules",
    "fault-object-limit",
    "fault-scan-timeout",
    "fault-tool",
    "fault-tool-exit",
    "fault-tool-timeout",
    "lifecycle-timeout",
)


def git(args, *, cwd=None, data=None):
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": "/tmp",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_TERMINAL_PROMPT": "0",
    }
    result = subprocess.run(
        ["git", "-c", "core.hooksPath=/dev/null", *args], cwd=cwd, input=data,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, timeout=30, check=False,
    )
    if result.returncode != 0:
        raise RuntimeError("FIXTURE_GIT_FAILED:" + result.stderr.decode("utf-8", "replace")[:300])
    return result.stdout


def build(pack_path: Path, manifest_path: Path):
    if pack_path.exists() or manifest_path.exists():
        raise FileExistsError("fixture output already exists")
    packets, expectations = fixed_packets()
    objects = {}
    for name in CASES:
        packet = packets[name]
        for oid, row in packet["snapshot"]["objects"].items():
            current = (row["type"], row["data"])
            if oid in objects and objects[oid] != current:
                raise RuntimeError("FIXTURE_OBJECT_COLLISION")
            objects[oid] = current
    with tempfile.TemporaryDirectory(prefix="luojia-b08-fixture-") as temp:
        repo = Path(temp) / "objects.git"
        git(["init", "--bare", str(repo)])
        for oid, (kind, encoded) in sorted(objects.items()):
            body = base64.b64decode(encoded, validate=True)
            actual = git(["--git-dir", str(repo), "hash-object", "--literally", "-t", kind, "-w", "--stdin"], data=body).decode().strip()
            if actual != oid:
                raise RuntimeError("FIXTURE_OID_DRIFT")
        object_list = "".join(oid + "\n" for oid in sorted(objects)).encode()
        pack = git(["--git-dir", str(repo), "pack-objects", "--stdout"], data=object_list)
    pack_path.write_bytes(pack)
    manifest = {
        "version": "tb08-fixed-fixture-v1",
        "pack_sha256": sha(pack),
        "object_count": len(objects),
        "cases": {name: {
            "packet": packets[name],
            "expected": expectations[name],
        } for name in CASES},
    }
    manifest_path.write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    args = parser.parse_args()
    result = build(args.pack, args.manifest)
    print(json.dumps({"version": result["version"], "pack_sha256": result["pack_sha256"],
                      "object_count": result["object_count"]}, sort_keys=True))


if __name__ == "__main__":
    main()
