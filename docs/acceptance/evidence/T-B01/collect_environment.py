#!/usr/bin/env python3
"""Read-only snapshot; --engine queries an already running daemon, never starts services."""
import argparse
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", action="store_true", help="Query the already running Docker Engine")
    args = parser.parse_args()
    checks = []
    commands = COMMANDS + ([["docker", "version", "--format", "{{json .}}"]] if args.engine else [])
    for command in commands:
        try:
            p = subprocess.run(command, capture_output=True, text=True, timeout=15, check=False)
            checks.append(dict(command=command, exit_code=p.returncode,
                               stdout=p.stdout.strip(), stderr=p.stderr.strip()))
        except (OSError, subprocess.TimeoutExpired) as exc:
            checks.append(dict(command=command, exit_code=None, stdout="", stderr=str(exc)))
    engine = "NOT_RUN"
    if args.engine:
        engine = "FAIL"
        try:
            version = json.loads(checks[-1]["stdout"])
            if checks[-1]["exit_code"] == 0 and version.get("Client") and version.get("Server"):
                engine = "PASS"
        except (ValueError, TypeError):
            pass
    ports = subprocess.run(["ss", "-H", "-ltn"], capture_output=True, text=True, check=False)
    listeners = [line.split()[3] for line in ports.stdout.splitlines() if len(line.split()) >= 4]
    result = dict(checked_at=datetime.datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(),
                  scope="local WSL observation only; not a deployment or isolation acceptance",
                  checks=checks, tcp_listen_addresses=listeners,
                  windows_physical_disk="NOT_RUN: /mnt/c reports filesystem capacity, not device mapping",
                  docker_data_disk="NOT_RUN", engine=engine, independent_execution_node="NOT_RUN",
                  containers="NOT_RUN",
                  installations="NONE", services_started="NONE", model_calls="NONE")
    output = HERE / "environment.json"
    if output.exists():
        previous = json.loads(output.read_text())
        history = previous.pop("previous_snapshots", [])
        result["previous_snapshots"] = history + [previous]
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n")
    print(f"Snapshot recorded; Engine={engine}; containers/deployment NOT_RUN; previous snapshots retained")
    return 0 if not args.engine or engine == "PASS" else 1

if __name__ == "__main__":
    raise SystemExit(main())
