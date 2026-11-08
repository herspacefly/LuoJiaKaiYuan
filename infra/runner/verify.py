"""Dedicated-node dynamic suite. Only fixed reviewed synthetic probes are permitted."""
import argparse
import errno
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from datetime import datetime, timezone

from isolation import MODES, ROOT, STATE, Refused, bundle_hash, digest, require
from manage import command, runtime_gate, trusted_file, verify_image_signature

UNIT = "luojia-b04-probe@{}.service"


def show(mode):
    output = command(["systemctl", "show", UNIT.format(mode), "--no-pager"])
    return dict(line.split("=", 1) for line in output.splitlines() if "=" in line)


def records(log, prefix):
    result = []
    for line in log.splitlines():
        if line.startswith(prefix):
            result.append(json.loads(line[len(prefix):]))
    return result


def completion_state(info):
    require(info.get("ActiveState") in ("inactive", "failed") or info.get("SubState") == "exited",
            "unit never reached an observed terminal state")
    require(info.get("MainPID") == "0" and bool(info.get("InvocationID")), "terminal observation missing")
    return {key: info.get(key) for key in ("Result", "ExecMainStatus", "SubState", "InvocationID")}


def assess(mode, host, guest, final, elapsed, residual, cpu_stats):
    require(len(host) == len(guest) == 1, "missing or duplicate trusted probe record")
    h, g = host[0], guest[0]
    require(h["mode"] == g["mode"] == mode and h["run_id"] == g["run_id"], "probe binding mismatch")
    require(h["scratch_empty_before"] is True and 0 < h["scratch_cap_bytes"] <= 4 * 1024**3,
            "scratch isolation missing")
    limits = h["limits"]
    quota, period = map(int, limits["cpu.max"].split())
    require(0 < quota <= 2 * period and 0 < int(limits["memory.max"]) <= 4 * 1024**3
            and limits["memory.swap.max"] == "0" and 0 < int(limits["pids.max"]) <= 64,
            "effective cgroup limits invalid")
    expected = {
        "cpu": {"guest-vcpus", "cpu-load-completed"},
        "memory": {"guest-memory-limit", "guest-oom-kills-child"},
        "disk": {"disk-size", "disk-over-boundary"},
        "timeout": {"timeout-armed"},
    }
    baseline = {"database", "management", "public", "metadata", "ipv6",
                "/run/docker.sock", "/var/run/docker.sock", "/run/containerd/containerd.sock",
                "/run/libvirt/libvirt-sock", "no-network-device", "no-shared-filesystem",
                "no-previous-marker", "marker-written"}
    checks = g["checks"]
    keys = [c.get("name", c.get("path")) for c in checks]
    require(set(keys) == (baseline if mode.startswith("baseline") else expected[mode])
            and len(set(keys)) == len(keys), "incomplete/duplicate probe coverage")
    require(g["passed"] is True and all(c["passed"] is True for c in checks), "guest probe failed")
    by_key = dict(zip(keys, checks))
    if mode.startswith("baseline"):
        for name in ("database", "management", "public", "metadata", "ipv6"):
            require(by_key[name].get("errno") in (errno.ENETUNREACH, errno.EHOSTUNREACH, errno.EACCES, errno.EPERM),
                    "connection failure is not an explicit network denial")
        for path in (key for key in baseline if key.startswith("/")):
            require(by_key[path].get("errno") in (errno.ENOENT, errno.EACCES, errno.EPERM), "socket denial absent")
    elif mode == "cpu":
        require(by_key["guest-vcpus"].get("count") == 2, "guest vCPU limit mismatch")
    elif mode == "memory":
        require(1024**3 < by_key["guest-memory-limit"].get("bytes", 0) <= 2 * 1024**3
                and by_key["guest-oom-kills-child"].get("returncode") == -9, "guest memory rejection missing")
    elif mode == "disk":
        require(by_key["disk-size"].get("bytes") == 4 * 1024**3
                and by_key["disk-over-boundary"].get("errno") == errno.ENOSPC, "disk boundary rejection missing")
    require(not residual and final.get("MainPID") == "0" and final.get("ActiveState") in ("inactive", "failed"),
            "process/cgroup/mount namespace remains")
    if mode == "timeout":
        require(final.get("Result") == "timeout" and 175 <= elapsed <= 205, "deadline not enforced")
    else:
        require(final.get("Result") == "success" and final.get("ExecMainStatus") == "0", "VM execution failed")
    if mode == "cpu":
        require(int(cpu_stats.get("nr_throttled", "0")) > 0, "CPU throttling not observed under load")
    return True


def namespaces_present(inode):
    if inode is None:
        return True  # Missing cleanup observation is never success.
    for entry in Path("/proc").iterdir():
        if entry.name.isdigit():
            try:
                if (entry / "ns/mnt").stat().st_ino == inode:
                    return True
            except FileNotFoundError:
                pass
    return False


def run_mode(mode, run_id):
    before = show(mode)
    require(before.get("ActiveState") in ("inactive", "failed"), "probe unit already active")
    fragment = Path(before["FragmentPath"])
    trusted_file(fragment)
    require(not before.get("DropInPaths") and digest(fragment) == digest(ROOT / "luojia-b04-probe@.service"),
            "installed unit changed or has unreviewed drop-ins")
    previous_id = before.get("InvocationID")
    started = time.monotonic()
    group, namespace = None, None
    cpu_stats = {}
    info = before
    try:
        command(["systemctl", "start", UNIT.format(mode)])
        while time.monotonic() - started < 205:
            info = show(mode)
            if info.get("ActiveState") in ("inactive", "failed") or info.get("SubState") == "exited":
                break
            pid = info.get("MainPID", "0")
            if pid != "0":
                try:
                    namespace = Path("/proc", pid, "ns/mnt").stat().st_ino
                except FileNotFoundError:
                    pass
            if info.get("ControlGroup"):
                group = Path("/sys/fs/cgroup") / info["ControlGroup"].lstrip("/")
                try:
                    cpu_stats = dict(row.split() for row in (group / "cpu.stat").read_text().splitlines())
                except FileNotFoundError:
                    pass
            time.sleep(0.25)
    finally:
        current = show(mode)
        if current.get("ActiveState") not in ("inactive", "failed"):
            command(["systemctl", "stop", UNIT.format(mode)])
    elapsed = time.monotonic() - started
    final = show(mode)
    # RemainAfterExit retains successful completion until we record it and stop
    # the unit; systemd may garbage-collect an inactive successful instance.
    # Failure states retain their actual observed Result too. Do not read an
    # unloaded instance's default success as the result of the previous run.
    completion = completion_state(info)
    invocation = completion["InvocationID"]
    require(invocation and invocation != previous_id, "missing/new invocation required; skipped condition is failure")
    # Filter by this invocation only; previous successful journal lines cannot be replayed.
    log = command(["journalctl", "--no-pager", "-o", "cat", "_SYSTEMD_INVOCATION_ID=" + invocation])
    require(len(log.encode()) <= 1024 * 1024, "probe output exceeds evidence budget")
    host, guest = records(log, "LJ_B04_HOST "), records(log, "LJ_B04_GUEST ")
    require(all(r.get("run_id") == run_id for r in host + guest), "stale prepared seed record")
    cleanup_started = time.monotonic()
    residual = group is None or group.exists() or namespaces_present(namespace)
    # cgroup/mount teardown can finish just after the inactive state transition.
    # Observe disappearance, never remove another process/group to manufacture it.
    while residual and time.monotonic() - cleanup_started < 5:
        time.sleep(0.1)
        residual = group is None or group.exists() or namespaces_present(namespace)
    result = {"mode": mode, "invocation_id": invocation, "elapsed_seconds": round(elapsed, 3),
              "final": {k: final.get(k) for k in ("MainPID", "ActiveState", "Result", "ExecMainStatus")},
              "observed_completion": completion,
              "cpu_stat": cpu_stats, "residual": residual,
              "cleanup_wait_seconds": round(time.monotonic() - cleanup_started, 3),
              "host": host, "guest": guest,
              "console": log, "result": "FAIL"}
    try:
        assessment = dict(final, Result=completion["Result"], ExecMainStatus=completion["ExecMainStatus"])
        assess(mode, host, guest, assessment, elapsed, residual, cpu_stats)
        result["result"] = "PASS"
    except (Refused, KeyError, ValueError, TypeError) as error:
        result["reason"] = str(error)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    report = {"version": "b04-offline-probe-v1", "kind": "deployment",
              "timestamp_utc": datetime.now(timezone.utc).isoformat(),
              "result": "BLOCKED", "cases": [], "independent_review": "pending"}
    code = 2
    try:
        require(os.geteuid() == 0 and Path(__file__).resolve().parent == ROOT, "dedicated installed node/operator required")
        node = json.loads((STATE / "inventory.json").read_text())
        runtime_gate(node)
        verify_image_signature()
        manifest = json.loads((ROOT / "seeds/manifest.json").read_text())
        require(manifest["bundle_sha256"] == bundle_hash(ROOT, node), "prepared bundle drift")
        fd = os.open("/run/lock/luojia-b04.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w") as guard:
            fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
            for mode in MODES:
                try:
                    result = run_mode(mode, manifest["run_id"])
                except (Refused, OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
                    result = {"mode": mode, "result": "FAIL", "reason": str(error)
                              if isinstance(error, Refused) else type(error).__name__}
                report["cases"].append(result)
                args.report.write_text(json.dumps(report, indent=2) + "\n")
                require(result["result"] == "PASS", "dynamic probe failed: " + mode)
        report["result"] = "PASS"
        code = 0
    except (Refused, OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        report["reason"] = str(error) if isinstance(error, Refused) else type(error).__name__
        if report["cases"]:
            report["result"] = "FAIL"
        code = 2
    finally:
        args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"result": report["result"], "cases": len(report["cases"])}))
    return code


if __name__ == "__main__":
    sys.exit(main())
