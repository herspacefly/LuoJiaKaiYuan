"""Build and gate the reviewed probe bundle. Never installs or starts a service."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import stat
import subprocess
import sys
import uuid

from isolation import (BUNDLE, GIB, IMAGE, MODES, PACKAGES, ROOT, STATE, Refused,
                       bundle_hash, cloud_config, digest, require, validate)


def command(argv):
    return subprocess.run(argv, check=True, capture_output=True, text=True, timeout=30,
                          env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"}).stdout


def trusted_file(path):
    path = Path(path)
    require(path.is_absolute(), "absolute trusted path required")
    for item in (path, *path.parents):
        info = item.lstat()
        require(not stat.S_ISLNK(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022,
                "root-owned non-writable non-symlink path required: " + str(item))
    require(path.is_file(), "regular trusted file required")


def runtime_gate(node, root=ROOT):
    validate(node, executable=True)
    require(root == ROOT, "execute from installed /opt/luojia-b04 only")
    require(node["review"]["bundle_sha256"] == bundle_hash(root, node), "reviewed bundle changed")
    require(platform.machine() == "x86_64" and sys.platform == "linux", "Linux amd64 KVM required")
    machine = hashlib.sha256(Path("/etc/machine-id").read_text().strip().encode()).hexdigest()
    require(machine == node["node_machine_id_sha256"], "not the inventoried execution node")
    require(machine != node["platform_machine_id_sha256"], "platform host refused")
    require(Path("/dev/kvm").is_char_device(), "KVM device missing; no TCG fallback")
    require(Path("/sys/fs/cgroup/cgroup.controllers").is_file(), "cgroup v2 required")
    require(Path("/proc/1/comm").read_text().strip() == "systemd", "systemd PID 1 required")
    for package in PACKAGES:
        actual = command(["dpkg-query", "-W", "-f=${Version}", package]).strip()
        require(actual == node["packages"][package], "host package drift: " + package)
    lock_path = STATE / "host-packages.lock"
    trusted_file(lock_path)
    require(digest(lock_path) == node["host_packages_sha256"], "reviewed full package lock changed")
    actual_lock = "\n".join(sorted(command(["dpkg-query", "-W", "-f=${binary:Package}\t${Version}\n"]).splitlines())) + "\n"
    require(actual_lock.encode() == lock_path.read_bytes(), "installed transitive package drift")
    for name in BUNDLE:
        trusted_file(root / name)
    trusted_file(STATE / "inventory.json")
    trusted_file(IMAGE)
    lock = json.loads((root / "image.lock.json").read_text())
    require(digest(IMAGE) == lock["sha256"], "base image digest mismatch")


def verify_image_signature(root=ROOT):
    base = IMAGE.parent
    for path in (base / "SHA256SUMS", base / "SHA256SUMS.gpg",
                 Path("/usr/share/keyrings/ubuntu-cloudimage-keyring.gpg")):
        trusted_file(path)
    command(["gpgv", "--keyring", "/usr/share/keyrings/ubuntu-cloudimage-keyring.gpg",
             str(base / "SHA256SUMS.gpg"), str(base / "SHA256SUMS")])
    lock = json.loads((root / "image.lock.json").read_text())
    filename = lock["url"].rsplit("/", 1)[1]
    rows = [line.split() for line in (base / "SHA256SUMS").read_text().splitlines()]
    matches = [row[0] for row in rows if len(row) == 2 and row[1].lstrip("*") == filename]
    require(matches == [lock["sha256"]], "signed checksum does not match image lock")
    info = json.loads(command(["qemu-img", "info", "--output=json", str(IMAGE)]))
    require(info["format"] == "qcow2" and "backing-filename" not in info, "standalone qcow2 required")
    require(0 < info["virtual-size"] <= 16 * GIB, "unexpected guest root disk size")


def prepare(node):
    require(os.geteuid() == 0, "prepare requires dedicated-node operator root")
    runtime_gate(node)
    verify_image_signature()
    seeds = ROOT / "seeds"
    require(not seeds.exists(), "seeds already exist; preserve evidence, remove only confirmed old probe seeds")
    seeds.mkdir(mode=0o755)
    run_id = uuid.uuid4().hex
    manifest = {"bundle_sha256": bundle_hash(ROOT, node), "run_id": run_id, "seeds": {}}
    # All inputs are reviewed local source + operator inventory. No repository data.
    try:
        for mode in MODES:
            work = seeds / mode
            work.mkdir(mode=0o700)
            (work / "user-data").write_text(cloud_config(node, mode, (ROOT / "guest_probe.py").read_text(), run_id))
            (work / "meta-data").write_text(json.dumps({"instance-id": run_id + "-" + mode,
                                                       "local-hostname": "luojia-b04-probe"}))
            output = seeds / (mode + ".iso")
            command(["cloud-localds", str(output), str(work / "user-data"), str(work / "meta-data")])
            output.chmod(0o444)
            manifest["seeds"][mode] = digest(output)
            shutil.rmtree(work)
        (seeds / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        (seeds / "manifest.json").chmod(0o444)
    except Exception:
        # Nothing was launched. Only this newly created directory is removed.
        shutil.rmtree(seeds)
        raise
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "gate", "prepare"))
    parser.add_argument("--inventory", type=Path, default=STATE / "inventory.json")
    args = parser.parse_args()
    node = json.loads(args.inventory.read_text())
    validate(node)
    root = Path(__file__).resolve().parent
    if args.action == "plan":
        print(json.dumps({"version": node["version"], "bundle_sha256": bundle_hash(root, node),
                          "modes": MODES, "network": "no NIC; no endpoints allowed",
                          "vm": {"vcpu": 2, "memory_mib": 2048, "scratch_bytes": 4 * GIB},
                          "host": {"cpu_quota_percent": 200, "memory_max_bytes": 4 * GIB,
                                   "swap_max_bytes": 0, "tasks_max": 64, "runtime_seconds": 180},
                          "execution": "NOT_RUN", "review": node["review"]["status"]}, indent=2))
    else:
        require(args.inventory == STATE / "inventory.json", "fixed installed inventory required")
        require(root == ROOT, "installed directory required; never deploy on the platform")
        if args.action == "prepare":
            print(json.dumps(prepare(node), indent=2))
        else:
            runtime_gate(node)
            verify_image_signature()
            print(json.dumps({"gate": "PASS", "execution": "NOT_RUN"}))


if __name__ == "__main__":
    try:
        main()
    except (Refused, OSError, ValueError, subprocess.SubprocessError) as error:
        print(json.dumps({"result": "BLOCKED", "error_type": type(error).__name__,
                          "reason": str(error) if isinstance(error, Refused) else "required local input/tool failed"}),
              file=sys.stderr)
        sys.exit(2)
