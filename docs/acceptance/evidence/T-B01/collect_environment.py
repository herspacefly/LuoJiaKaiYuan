#!/usr/bin/env python3
"""Read-only tool/resource snapshot; never contact the Docker daemon or start services."""
import datetime
import json
import pathlib
import subprocess
from zoneinfo import ZoneInfo

HERE = pathlib.Path(__file__).resolve().parent
COMMANDS = [
    ["uname", "-srmo"], ["cat", "/etc/os-release"], ["nproc"],
    ["free", "-m"], ["df", "-B1", ".", "/mnt/c"], ["git", "--version"],
    ["python3", "--version"], ["docker", "--version"], ["docker", "compose", "version"],
    ["git", "check-ignore", ".env", ".local/example", "secrets/example"],
]

def main():
    checks = []
    for args in COMMANDS:
        try:
            p = subprocess.run(args, capture_output=True, text=True, timeout=15, check=False)
            checks.append(dict(command=args, exit_code=p.returncode,
                               stdout=p.stdout.strip(), stderr=p.stderr.strip()))
        except (OSError, subprocess.TimeoutExpired) as exc:
            checks.append(dict(command=args, exit_code=None, stdout="", stderr=str(exc)))
    ports = subprocess.run(["ss", "-H", "-ltn"], capture_output=True, text=True, check=False)
    listeners = [line.split()[3] for line in ports.stdout.splitlines() if len(line.split()) >= 4]
    result = dict(checked_at=datetime.datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(),
                  scope="local WSL observation only; not a deployment or isolation acceptance",
                  checks=checks, tcp_listen_addresses=listeners,
                  windows_physical_disk="NOT_RUN: /mnt/c reports filesystem capacity, not device mapping",
                  docker_data_disk="NOT_RUN", engine="NOT_RUN", independent_execution_node="NOT_RUN",
                  installations="NONE", services_started="NONE", model_calls="NONE")
    (HERE / "environment.json").write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n")
    print("Snapshot recorded; tool failures remain in environment.json; Engine/deployment NOT_RUN")

if __name__ == "__main__":
    main()
