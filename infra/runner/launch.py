"""systemd-only supervisor of a fixed trusted VM probe, never a general job runner."""
import json
import os
from pathlib import Path
import subprocess
import sys

from isolation import (GIB, MODES, ROOT, STATE, Refused, bundle_hash, digest,
                       qemu_command, require)
from manage import runtime_gate, trusted_file


def cgroup_limits():
    groups = [row[3:] for row in Path("/proc/self/cgroup").read_text().splitlines() if row.startswith("0::/")]
    require(len(groups) == 1, "cgroup v2 membership required")
    group = Path("/sys/fs/cgroup") / groups[0].lstrip("/")
    values = {name: (group / name).read_text().strip() for name in
              ("cpu.max", "memory.max", "memory.swap.max", "pids.max")}
    quota, period = map(int, values["cpu.max"].split())
    require(0 < quota <= period * 2 and 0 < int(values["memory.max"]) <= 4 * GIB
            and values["memory.swap.max"] == "0" and 0 < int(values["pids.max"]) <= 64,
            "effective cgroup limits missing/weakened")
    return values


def main(mode):
    require(mode in MODES, "unknown probe mode")
    require(os.geteuid() != 0 and bool(os.environ.get("INVOCATION_ID")), "systemd DynamicUser context required")
    node = json.loads((STATE / "inventory.json").read_text())
    runtime_gate(node)
    manifest_path = ROOT / "seeds/manifest.json"
    trusted_file(manifest_path)
    manifest = json.loads(manifest_path.read_text())
    require(manifest["bundle_sha256"] == bundle_hash(ROOT, node), "seed review drift")
    seed = ROOT / "seeds" / (mode + ".iso")
    trusted_file(seed)
    require(digest(seed) == manifest["seeds"][mode], "seed hash mismatch")
    limits = cgroup_limits()
    # Refuse standalone launches or a writable persistent temp directory.
    mounts = Path("/proc/self/mountinfo").read_text().splitlines()
    require(any(row.split()[4] == "/scratch" and " - tmpfs " in row for row in mounts), "private tmpfs required")
    fs = os.statvfs("/scratch")
    require(fs.f_blocks * fs.f_frsize <= 4 * GIB, "scratch filesystem exceeds cap")
    require(not any(Path("/scratch").iterdir()), "scratch must start empty")
    fd = os.open("/scratch/data.raw", os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "wb") as disk:
        disk.truncate(4 * GIB)
    print("LJ_B04_HOST " + json.dumps({"mode": mode, "run_id": manifest["run_id"],
          "limits": limits, "scratch_empty_before": True, "scratch_cap_bytes": fs.f_blocks * fs.f_frsize}), flush=True)
    try:
        result = subprocess.run(qemu_command(mode), check=False,
                                env={"PATH": "/usr/bin:/bin", "TMPDIR": "/scratch", "LANG": "C"})
        return result.returncode
    finally:
        # systemd owns the tmpfs/mount namespace and kills the entire cgroup even
        # if this finally block is bypassed by SIGKILL or the deadline.
        Path("/scratch/data.raw").unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1] if len(sys.argv) == 2 else ""))
    except (Refused, OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        print("LJ_B04_REFUSED " + type(error).__name__, file=sys.stderr)
        sys.exit(2)
