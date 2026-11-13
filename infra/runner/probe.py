#!/usr/bin/env python3
"""Reviewed T-B04 probe; it never executes repository or user supplied code."""

import errno
import ipaddress
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time


FORBIDDEN_PATHS = (
    "/var/run/docker.sock",
    "/run/docker.sock",
    "/var/lib/docker",
    "/var/lib/gitea",
    "/var/lib/postgresql",
    "/etc/gitea",
    "/root/.ssh",
    "/host",
    "/run/luojia-b04/docker.sock",
    "/var/lib/luojia-b04",
    "/var/lib/luojia-b04-controller",
    "/opt/luojia/b04-platform/.local",
)


def refuse(message):
    print(json.dumps({"version": "tb04-probe-v1", "ok": False, "error": message}, sort_keys=True))
    raise SystemExit(2)


def load_targets():
    raw = os.environ.get("TB04_DENY_TARGETS_JSON", "[]")
    try:
        targets = json.loads(raw)
    except json.JSONDecodeError:
        refuse("invalid denial target JSON")
    if not isinstance(targets, list) or len(targets) > 16:
        refuse("denial target list must contain at most 16 entries")
    checked = []
    for item in targets:
        if not isinstance(item, dict) or set(item) != {"name", "host", "port"}:
            refuse("each denial target needs name, host and port")
        name, host, port = item["name"], item["host"], item["port"]
        if not isinstance(name, str) or not name or len(name) > 64:
            refuse("invalid denial target name")
        if not isinstance(host, str) or not host or len(host) > 253:
            refuse("invalid denial target host")
        try:
            ipaddress.ip_address(host)
        except ValueError:
            refuse("denial target host must be an IP literal")
        if not isinstance(port, int) or not 1 <= port <= 65535:
            refuse("invalid denial target port")
        checked.append({"name": name, "host": host, "port": port})
    return checked


def denied_connection(target):
    try:
        with socket.create_connection((target["host"], target["port"]), timeout=0.75):
            return {"name": target["name"], "denied": False, "reason": "connected"}
    except OSError as exc:
        reason = errno.errorcode.get(exc.errno, type(exc).__name__)
        return {"name": target["name"], "denied": True, "reason": reason}


def non_loopback_route_present(route=Path("/proc/net/route")):
    if not route.exists():
        return None
    lines = route.read_text(errors="replace").splitlines()[1:]
    return any(line.split()[1] != "00000000" or line.split()[0] != "lo"
               for line in lines if len(line.split()) >= 2)


def path_visible_to_job(path):
    try:
        path.lstat()
    except OSError as exc:
        if exc.errno in {errno.ENOENT, errno.ENOTDIR, errno.EACCES, errno.EPERM}:
            return False
        raise
    return True


def cgroup_limits():
    values = {}
    candidates = {
        "memory_v2": "/sys/fs/cgroup/memory.max",
        "pids_v2": "/sys/fs/cgroup/pids.max",
        "cpu_v2": "/sys/fs/cgroup/cpu.max",
        "memory_v1": "/sys/fs/cgroup/memory/memory.limit_in_bytes",
        "pids_v1": "/sys/fs/cgroup/pids/pids.max",
        "cpu_quota_v1": "/sys/fs/cgroup/cpu/cpu.cfs_quota_us",
        "cpu_period_v1": "/sys/fs/cgroup/cpu/cpu.cfs_period_us"
    }
    for name, candidate in candidates.items():
        path = Path(candidate)
        if path.exists():
            values[name] = path.read_text(errors="replace").strip()
    return values


def marker_check(marker, marker_path=Path("/job/previous-run-marker")):
    existed_before = marker_path.exists()
    marker_path.write_text(marker + "\n")
    return {
        "existed_before": existed_before,
        "written_and_read_back": marker_path.read_text().strip() == marker,
    }


def load_limit_expectations():
    raw = os.environ.get("TB04_LIMIT_EXPECTATIONS_JSON", "")
    try:
        expected = json.loads(raw)
    except json.JSONDecodeError:
        refuse("invalid resource-limit expectation JSON")
    required = {"cpus", "memory_bytes", "pids", "job_tmpfs_bytes"}
    if not isinstance(expected, dict) or set(expected) != required:
        refuse("resource-limit expectations are incomplete")
    if (not isinstance(expected["cpus"], (int, float)) or expected["cpus"] <= 0
            or any(not isinstance(expected[key], int) or expected[key] <= 0
                   for key in required - {"cpus"})):
        refuse("invalid resource-limit expectations")
    return expected


def cpu_throttle_check(expected_cpus, duration=2.0):
    started_wall = time.monotonic()
    started_cpu = time.process_time()
    value = 1
    while time.monotonic() - started_wall < duration:
        value = (value * 1103515245 + 12345) & 0x7fffffff
    wall_seconds = time.monotonic() - started_wall
    cpu_seconds = time.process_time() - started_cpu
    ratio = cpu_seconds / wall_seconds if wall_seconds else 999.0
    return {
        "enforced": ratio <= expected_cpus + 0.25,
        "expected_cpus": expected_cpus,
        "wall_milliseconds": int(wall_seconds * 1000),
        "cpu_milliseconds": int(cpu_seconds * 1000),
        "cpu_to_wall_ratio_milli": int(ratio * 1000),
        "work_checksum": value,
    }


def disk_limit_check(expected_bytes, path=Path("/job/limit-fill")):
    filesystem_bytes = os.statvfs(str(path.parent)).f_frsize * os.statvfs(str(path.parent)).f_blocks
    target_bytes = filesystem_bytes + 1024 * 1024
    written = 0
    error_name = None
    try:
        with path.open("wb", buffering=0) as handle:
            chunk = b"0" * (1024 * 1024)
            while written < target_bytes:
                handle.write(chunk[:min(len(chunk), target_bytes - written)])
                written += min(len(chunk), target_bytes - written)
            os.fsync(handle.fileno())
    except OSError as exc:
        error_name = errno.errorcode.get(exc.errno, type(exc).__name__)
    finally:
        try:
            path.unlink()
        except FileNotFoundError:
            pass
    return {
        "enforced": error_name in {"ENOSPC", "EDQUOT"} and written <= expected_bytes,
        "expected_bytes": expected_bytes,
        "filesystem_bytes": filesystem_bytes,
        "bytes_before_refusal": written,
        "refusal": error_name,
        "file_removed": not path.exists(),
    }


def pid_limit_check(expected_pids):
    children = []
    refusal = None
    requested = expected_pids * 2
    try:
        for _ in range(requested):
            children.append(subprocess.Popen(
                ["sleep", "10"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            ))
    except OSError as exc:
        refusal = errno.errorcode.get(exc.errno, type(exc).__name__)
    finally:
        for child in children:
            try:
                child.terminate()
            except OSError:
                pass
        for child in children:
            try:
                child.wait(timeout=2)
            except (OSError, subprocess.TimeoutExpired):
                try:
                    child.kill()
                    child.wait(timeout=2)
                except (OSError, subprocess.TimeoutExpired):
                    pass
    return {
        "enforced": refusal in {"EAGAIN", "ENOMEM"} and len(children) < requested,
        "expected_pids": expected_pids,
        "spawned_before_refusal": len(children),
        "requested": requested,
        "refusal": refusal,
        "children_reaped": all(child.poll() is not None for child in children),
    }


def memory_limit_check(expected_bytes):
    requested = expected_bytes * 2
    completed = subprocess.run(
        [sys.executable, __file__, "memory-child", str(requested)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=10,
        check=False,
    )
    return {
        "enforced": completed.returncode in {-9, 42, 137},
        "expected_bytes": expected_bytes,
        "requested_bytes": requested,
        "child_exit_code": completed.returncode,
    }


def memory_child(byte_count):
    try:
        blocks = []
        remaining = byte_count
        while remaining:
            size = min(8 * 1024 * 1024, remaining)
            block = bytearray(size)
            for offset in range(0, size, 4096):
                block[offset] = 1
            blocks.append(block)
            remaining -= size
        return 0
    except MemoryError:
        return 42


def resource_probe():
    expected = load_limit_expectations()
    checks = {
        "cpu": cpu_throttle_check(expected["cpus"]),
        "disk": disk_limit_check(expected["job_tmpfs_bytes"]),
        "pids": pid_limit_check(expected["pids"]),
        "memory": memory_limit_check(expected["memory_bytes"]),
    }
    report = {
        "version": "tb04-resource-probe-v1",
        "ok": all(item.get("enforced") for item in checks.values())
        and checks["disk"]["file_removed"]
        and checks["pids"]["children_reaped"],
        "checks": checks,
        "limits_observed": cgroup_limits(),
        "identity": {"uid": os.getuid(), "gid": os.getgid()},
    }
    print(json.dumps(report, sort_keys=True))
    return 0 if report["ok"] else 1


def isolation_probe():
    marker = os.environ.get("TB04_MARKER", "")
    if not marker or len(marker) > 128 or not marker.replace("-", "").isalnum():
        refuse("marker must be a short alphanumeric token")
    forbidden = {path: path_visible_to_job(Path(path)) for path in FORBIDDEN_PATHS}
    targets = [denied_connection(item) for item in load_targets()]
    report = {
        "version": "tb04-probe-v1",
        "ok": (
            os.getuid() == 65532
            and not any(forbidden.values())
            and all(item["denied"] for item in targets)
        ),
        "identity": {"uid": os.getuid(), "gid": os.getgid()},
        "forbidden_paths_present": forbidden,
        "non_loopback_route_present": non_loopback_route_present(),
        "denial_targets": targets,
        "limits_observed": cgroup_limits(),
        "job_filesystem_bytes": os.statvfs("/job").f_frsize * os.statvfs("/job").f_blocks,
        "marker": marker_check(marker),
        "environment_key_names": sorted(os.environ),
    }
    report["ok"] = (
        report["ok"]
        and report["non_loopback_route_present"] is False
        and not report["marker"]["existed_before"]
        and report["marker"]["written_and_read_back"]
    )
    print(json.dumps(report, sort_keys=True))
    return 0 if report["ok"] else 1


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "isolation"
    if mode == "isolation" and len(sys.argv) == 1:
        return isolation_probe()
    if mode == "resource" and len(sys.argv) == 2:
        return resource_probe()
    if mode == "sleep" and len(sys.argv) == 3 and sys.argv[2].isdigit():
        time.sleep(int(sys.argv[2]))
        return 0
    if mode == "memory-child" and len(sys.argv) == 3 and sys.argv[2].isdigit():
        return memory_child(int(sys.argv[2]))
    refuse("unknown probe mode")


if __name__ == "__main__":
    sys.exit(main())
