#!/usr/bin/env python3
"""Read-only preflight for the dedicated T-B04 execution node."""

import json
import os
from pathlib import Path
import platform
import shutil
import socket
import subprocess
import sys


MIN_MEMORY_BYTES = 2 * 1024**3
MIN_DISK_FREE_BYTES = 10 * 1024**3
ALLOWED_LISTEN_PORTS = {22}


def command(args):
    try:
        completed = subprocess.run(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"ok": False, "error": type(exc).__name__}
    return {
        "ok": completed.returncode == 0,
        "exit_code": completed.returncode,
        "stdout": completed.stdout.strip(),
    }


def listen_ports(ss_output):
    ports = set()
    for line in ss_output.splitlines():
        fields = line.split()
        if len(fields) < 4:
            continue
        endpoint = fields[3]
        try:
            ports.add(int(endpoint.rsplit(":", 1)[1]))
        except (IndexError, ValueError):
            continue
    return sorted(ports)


def evaluate(facts):
    checks = {
        "linux": facts["system"] == "Linux",
        "root_controller": facts["effective_uid"] == 0,
        "cpu_capacity": facts["cpu_count"] >= 2,
        "memory_capacity": facts["memory_bytes"] >= MIN_MEMORY_BYTES,
        "disk_capacity": facts["disk_free_bytes"] >= MIN_DISK_FREE_BYTES,
        "docker_available": facts["docker_server"]["ok"],
        "seccomp_available": facts["docker_security"]["ok"]
        and "seccomp" in facts["docker_security"]["stdout"].lower(),
        "no_existing_containers": facts["docker_containers"]["ok"]
        and not facts["docker_containers"]["stdout"],
        "listen_probe_available": facts["listen_probe_ok"],
        "no_platform_listener": set(facts["listen_ports"]) <= ALLOWED_LISTEN_PORTS,
    }
    return checks, all(checks.values())


def main():
    memory_bytes = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    disk = shutil.disk_usage("/")
    ss = command(["ss", "-H", "-lnt"])
    facts = {
        "version": "tb04-node-preflight-v1",
        "hostname": socket.gethostname(),
        "system": platform.system(),
        "kernel": platform.release(),
        "effective_uid": os.geteuid(),
        "cpu_count": os.cpu_count() or 0,
        "memory_bytes": memory_bytes,
        "disk_free_bytes": disk.free,
        "cgroup_v2": Path("/sys/fs/cgroup/cgroup.controllers").exists(),
        "kvm_available": Path("/dev/kvm").exists(),
        "docker_socket_on_controller": Path("/var/run/docker.sock").exists(),
        "docker_server": command(["docker", "version", "--format", "{{json .Server}}"]),
        "docker_security": command(["docker", "info", "--format", "{{json .SecurityOptions}}"]),
        "docker_containers": command(["docker", "ps", "-aq"]),
        "listen_ports": listen_ports(ss.get("stdout", "")) if ss["ok"] else [],
        "listen_probe_ok": ss["ok"],
    }
    checks, ready = evaluate(facts)
    report = {"version": facts.pop("version"), "ready": ready, "checks": checks, "facts": facts}
    print(json.dumps(report, sort_keys=True))
    return 0 if ready else 1


if __name__ == "__main__":
    sys.exit(main())
