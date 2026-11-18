#!/usr/bin/env python3
"""T-B07 single-server clean-install and maintenance rehearsal.

This operator-only tool reuses the reviewed B02 platform entrypoint.  It never
executes repository workloads.  ``inspect`` and ``logs`` are read-only.
``rehearse`` requires an explicit maintenance flag, temporarily stops one
validated existing demo project, creates a new disposable B02 project on the
same loopback port, exercises lifecycle/logging, removes only that new
project's labelled objects, and restores the existing project in ``finally``.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
import fcntl
import json
import os
from pathlib import Path
import pwd
import re
import shutil
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import time
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
EXPECTED_VOLUMES = {
    "postgres_data", "gitea_data", "gitea_config", "caddy_data", "caddy_config"
}
PROJECT = re.compile(r"luojia-b02-[0-9a-f]{8}")


class Refused(RuntimeError):
    """A scope, ownership, runtime or cleanup invariant was not satisfied."""


@contextmanager
def maintenance_lock():
    fd = os.open("/run/lock/luojia-b07.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "r+") as lock:
        info = os.fstat(lock.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or stat.S_IMODE(info.st_mode) != 0o600:
            raise Refused("maintenance lock ownership or mode changed")
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Refused("another B07 maintenance operation is active") from None
        yield


def run(args: list[str], *, timeout: int = 600, check: bool = True,
        env: dict[str, str] | None = None,
        cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    # The platform and job daemons coexist. Never inherit a caller's target.
    env = dict(os.environ if env is None else env)
    for key in list(env):
        if key.startswith(("DOCKER_", "COMPOSE_")):
            env.pop(key)
    env["DOCKER_HOST"] = "unix:///var/run/docker.sock"
    try:
        result = subprocess.run(args, text=True, capture_output=True, timeout=timeout,
                                env=env, cwd=cwd)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Refused(f"command unavailable or timed out: {Path(args[0]).name}") from exc
    if check and result.returncode:
        raise Refused(f"command failed: {Path(args[0]).name}")
    return result


def write_new_json(path: Path, payload: dict[str, Any]) -> None:
    if not path.is_absolute() or path.exists() or path.is_symlink() or path.parent.resolve() != path.parent:
        raise Refused("output must be a new absolute non-symlink path")
    parent = path.parent
    if (parent.is_symlink() or not parent.is_dir()
            or stat.S_IMODE(parent.stat().st_mode) & 0o077):
        raise Refused("output parent must already exist and be private")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")


def update_report(path: Path, payload: dict[str, Any]) -> None:
    """Replace only the private report reserved before any service mutation."""
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o600:
        raise Refused("reserved report ownership changed")
    fd, temporary = tempfile.mkstemp(prefix=".b07-report-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(payload, stream, sort_keys=True, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def load_env(path: Path) -> dict[str, str]:
    if path.is_symlink() or not path.is_file():
        raise Refused("platform.env is missing or a symlink")
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or "=" not in line:
            raise Refused("platform.env is malformed")
        key, value = line.split("=", 1)
        if key in values:
            raise Refused("platform.env contains duplicate keys")
        values[key] = value
    required = {"COMPOSE_PROJECT_NAME", "PLATFORM_HOST", "HTTPS_PORT",
                "GITEA_IMAGE", "POSTGRES_IMAGE", "CADDY_IMAGE"}
    if set(values) != required or not PROJECT.fullmatch(values["COMPOSE_PROJECT_NAME"]):
        raise Refused("platform.env identity or keys are outside the reviewed profile")
    if values["PLATFORM_HOST"] != "localhost" or values["HTTPS_PORT"] != "8443":
        raise Refused("only the reviewed localhost:8443 platform is supported")
    return values


def checked_platform_root(value: Path) -> tuple[Path, dict[str, str], int, int]:
    if not value.is_absolute() or value.is_symlink():
        raise Refused("platform root must be an absolute non-symlink path")
    root = value.resolve()
    if root.parent != Path("/opt/luojia") or not re.fullmatch(r"[a-z0-9-]+", root.name):
        raise Refused("platform root must be one exact /opt/luojia child")
    local = root / ".local"
    manage = root / "manage.py"
    if not manage.is_file() or manage.is_symlink() or not local.is_dir() or local.is_symlink():
        raise Refused("reviewed manage.py or private .local directory is missing")
    owner = local.stat()
    if owner.st_uid != 1000 or stat.S_IMODE(owner.st_mode) != 0o700:
        raise Refused("existing platform .local must be owned by UID1000 with mode 0700")
    values = load_env(local / "platform.env")
    return root, values, owner.st_uid, owner.st_gid


def owner_prefix(uid: int, gid: int) -> list[str]:
    docker_socket = Path("/var/run/docker.sock")
    if not docker_socket.exists() or docker_socket.is_symlink():
        raise Refused("Docker socket is unavailable")
    mode = stat.S_IMODE(docker_socket.stat().st_mode)
    if mode & 0o006:
        raise Refused("Docker socket is accessible outside owner/group")
    docker_gid = docker_socket.stat().st_gid
    try:
        home = pwd.getpwuid(uid).pw_dir
    except KeyError as exc:
        raise Refused("platform UID has no passwd entry") from exc
    return ["setpriv", f"--reuid={uid}", f"--regid={gid}",
            f"--groups={docker_gid}", "env", f"HOME={home}"]


def platform_python(uid: int) -> str:
    """Return a Python >=3.8 executable traversable by the platform owner.

    The server system Python is currently 3.6.  T-B05 already provides an
    accepted Python 3.12 runtime whose underlying uv interpreter belongs to
    UID1000; its private venv directory stays mode 0700 and is never relaxed.
    """
    owner = pwd.getpwuid(uid)
    candidates = [Path("/usr/bin/python3")]
    b05 = Path("/opt/luojia/b05-demo/.local/venv/bin/python")
    if b05.exists():
        candidates.append(b05.resolve())
    allowed_uv = (Path(owner.pw_dir) / ".local/share/uv/python").resolve()
    for candidate in candidates:
        if not candidate.is_file() or not os.access(candidate, os.X_OK):
            continue
        if candidate != Path("/usr/bin/python3"):
            try:
                candidate.relative_to(allowed_uv)
            except ValueError:
                continue
        result = run([str(candidate), "-c", "import sys; print(sys.version_info[:2])"], check=False)
        match = re.fullmatch(r"\((\d+), (\d+)\)\s*", result.stdout)
        if result.returncode == 0 and match and tuple(map(int, match.groups())) >= (3, 8):
            return str(candidate)
    raise Refused("no reviewed Python >=3.8 is accessible to UID1000")


def manage(root: Path, uid: int, gid: int, command: str, *, timeout: int = 600) -> str:
    # The reviewed B02 entrypoint uses only the server system Python surface.
    # The B05 private Python 3.12 venv is root-only and must not be made
    # traversable merely to run the UID1000 rootless platform operator.
    result = run(owner_prefix(uid, gid) + [platform_python(uid), str(root / "manage.py"), command],
                 timeout=timeout, cwd=root)
    return result.stdout.strip()


def compose(root: Path, values: dict[str, str], uid: int, gid: int,
            args: list[str], *, timeout: int = 300) -> subprocess.CompletedProcess[str]:
    env = {key: value for key, value in os.environ.items()
           if not key.startswith("COMPOSE_") and key not in values}
    env.update(values)
    command = owner_prefix(uid, gid) + [
        "docker", "compose", "--project-name", values["COMPOSE_PROJECT_NAME"],
        "--env-file", str(root / ".local/platform.env"), "-f", str(root / "compose.yaml"),
        *args,
    ]
    return run(command, timeout=timeout, env=env, cwd=root)


def docker_json(args: list[str]) -> Any:
    result = run(["docker", *args])
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise Refused("Docker returned invalid JSON") from exc


def json_records(text: str, label: str) -> list[dict[str, Any]]:
    """Accept Docker/Compose JSON arrays and Compose v5 NDJSON output."""
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        value = []
        for line in text.splitlines():
            if not line.strip():
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError as exc:
                raise Refused(f"{label} did not return valid JSON records") from exc
            value.append(item)
    if isinstance(value, dict):
        value = [value]
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise Refused(f"{label} did not return JSON objects")
    return value


def project_containers(project: str, *, all_objects: bool = True) -> list[dict[str, Any]]:
    args = ["ps"] + (["-a"] if all_objects else []) + [
        "--filter", f"label=com.docker.compose.project={project}", "--format", "{{json .}}"
    ]
    result = run(["docker", *args])
    records = []
    for item in json_records(result.stdout, "Docker container inventory"):
        if item.get("Label", ""):
            raise Refused("unexpected Docker inventory format")
        records.append(item)
    return records


def runtime_identity() -> dict[str, Any]:
    if os.getuid() != 0 or not sys.platform.startswith("linux"):
        raise Refused("server rehearsal requires Linux root operator context")
    if sys.version_info < (3, 12):
        raise Refused("Python 3.12 or newer is required")
    server = docker_json(["version", "--format", "{{json .Server}}"])
    if server.get("Os") != "linux" or server.get("Arch") != "amd64":
        raise Refused("Docker Engine must be Linux/amd64")
    compose_version = run(["docker", "compose", "version", "--short"]).stdout.strip()
    return {"python": sys.version.split()[0], "docker_engine": server.get("Version"),
            "docker_api": server.get("ApiVersion"), "docker_compose": compose_version}


def source_preflight() -> dict[str, Any]:
    result = run([sys.executable, str(ROOT / "scripts/tb07_preflight.py"),
                  "check", "--level", "integration"])
    try:
        report = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise Refused("T-B07 integration preflight did not return JSON") from exc
    if report.get("result") != "PASS":
        raise Refused("T-B07 integration preflight did not pass")
    bound = [ROOT / item["path"] for item in report.get("artifacts", [])]
    bound.extend([ROOT / "scripts/tb07_preflight.py", ROOT / "scripts/tb07_server_rehearsal.py",
                  ROOT / "infra/platform/b07-operations.json"])
    return {"result": "PASS", "artifact_count": len(report.get("artifacts", [])),
            "dependency_checks": sum(1 for item in report.get("checks", [])
                                     if str(item.get("id", "")).startswith("dependency:")),
            "source_sha256": {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
                              for path in bound}}


def secret_values(root: Path) -> list[str]:
    directory = root / ".local/secrets"
    if directory.is_symlink() or not directory.is_dir():
        raise Refused("private secret directory is missing or a symlink")
    values = []
    for path in directory.iterdir():
        if path.is_symlink() or not path.is_file():
            raise Refused("unexpected secret directory member")
        value = path.read_text(encoding="utf-8").strip()
        if value:
            values.append(value)
    return values


def log_summary(root: Path, values: dict[str, str], uid: int, gid: int, tail: int) -> dict[str, Any]:
    if not 1 <= tail <= 1000:
        raise Refused("log tail must be between 1 and 1000")
    result = compose(root, values, uid, gid, ["logs", "--no-color", "--tail", str(tail)])
    raw = result.stdout + result.stderr
    found = [value for value in secret_values(root) if value in raw]
    if found:
        raise Refused("platform logs contain a configured secret value")
    return {"result": "PASS", "project": values["COMPOSE_PROJECT_NAME"],
            "tail": tail, "lines": len(raw.splitlines()), "bytes": len(raw.encode()),
            "sha256": hashlib.sha256(raw.encode()).hexdigest(), "secret_values_found": 0}


def persistence_probe(root: Path, uid: int, gid: int) -> dict[str, Any]:
    """Use B02's fixed DB row/file probe on the disposable installation only."""
    output = root / ".local/b07-persistence.json"
    run(owner_prefix(uid, gid) + [platform_python(uid), str(root / "verify_runtime.py"),
                                "--report", str(output)], cwd=root)
    report = json.loads(output.read_text())
    if report.get("result") != "PASS":
        raise Refused("disposable DB/volume persistence probe failed")
    return {"result": "PASS", "checks": report.get("checks", []),
            "report_sha256": hashlib.sha256(output.read_bytes()).hexdigest()}


def inspect_platform(root_value: Path, *, include_verify: bool = True) -> dict[str, Any]:
    root, values, uid, gid = checked_platform_root(root_value)
    identity = runtime_identity()
    source = source_preflight()
    manage(root, uid, gid, "check")
    if include_verify:
        manage(root, uid, gid, "verify")
    status = compose(root, values, uid, gid, ["ps", "--format", "json"])
    services = json_records(status.stdout, "Compose status")
    if not isinstance(services, list) or {item.get("Service") for item in services} != {
        "postgres", "gitea", "caddy"
    }:
        raise Refused("existing platform service inventory is incomplete")
    if include_verify and any(item.get("Health") != "healthy" for item in services):
        raise Refused("existing platform is not healthy")
    return {"version": "tb07-server-inspection-v1", "result": "PASS",
            "scope": "single-server-reviewed-fixed-harmless-demo", "runtime": identity,
            "source_preflight": source, "platform": {"project": values["COMPOSE_PROJECT_NAME"],
            "endpoint": "127.0.0.1:8443", "services": sorted(item["Service"] for item in services),
            "verified": include_verify}}


def chown_tree(path: Path, uid: int, gid: int) -> None:
    for root, directories, files in os.walk(path):
        os.chown(root, uid, gid)
        for name in directories:
            os.chown(Path(root) / name, uid, gid, follow_symlinks=False)
        for name in files:
            os.chown(Path(root) / name, uid, gid, follow_symlinks=False)


def port_is_free(port: int) -> bool:
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def cleanup_project(project: str, *, require_complete: bool) -> dict[str, Any]:
    if not PROJECT.fullmatch(project):
        raise Refused("cleanup project identity is invalid")
    containers = project_containers(project)
    if containers:
        raise Refused("task project still has containers after compose down")
    names = run(["docker", "volume", "ls", "-q", "--filter",
                 f"label=com.docker.compose.project={project}"]).stdout.split()
    expected_names = {f"{project}_{name}" for name in EXPECTED_VOLUMES}
    if not set(names) <= expected_names or (require_complete and set(names) != expected_names):
        raise Refused("task volume inventory differs from the exact expected set")
    for name in names:
        record = docker_json(["volume", "inspect", name])
        if (not isinstance(record, list) or len(record) != 1
                or record[0].get("Name") != name
                or record[0].get("Labels", {}).get("com.docker.compose.project") != project
                or record[0].get("Labels", {}).get("com.docker.compose.volume")
                not in EXPECTED_VOLUMES):
            raise Refused("task volume ownership drifted")
    if names:
        run(["docker", "volume", "rm", *sorted(names)])
    networks = run(["docker", "network", "ls", "-q", "--filter",
                    f"label=com.docker.compose.project={project}"]).stdout.split()
    if networks:
        raise Refused("task networks remain after compose down")
    return {"result": "PASS", "project": project, "removed_volumes": len(names),
            "remaining_containers": 0, "remaining_networks": 0}


def rehearse(platform_root: Path, report_path: Path, allow_stop: bool) -> int:
    if not allow_stop:
        raise Refused("rehearse requires --allow-maintenance-stop")
    existing = inspect_platform(platform_root)
    root, values, uid, gid = checked_platform_root(platform_root)
    existing_project = values["COMPOSE_PROJECT_NAME"]
    before = sorted(item.get("Names") for item in project_containers(existing_project, all_objects=False))
    if len(before) != 3:
        raise Refused("existing platform running container inventory changed")
    report: dict[str, Any] = {"version": "tb07-server-rehearsal-v1", "result": "FAIL",
        "scope": "single-server-reviewed-fixed-harmless-demo", "existing_before": existing,
        "checks": [], "different_version_upgrade": "NOT_RUN_USE_SEPARATE_UPGRADE_REHEARSAL"}
    # Reserve the destination now. An existing/invalid output must never cause downtime.
    write_new_json(report_path, report)
    workspace: Path | None = None
    temporary_root: Path | None = None
    temporary_values: dict[str, str] | None = None
    existing_stopped = False
    failure: str | None = None
    cleanup: dict[str, Any] = {"result": "NOT_RUN"}
    try:
        # A timed out stop can already have stopped some containers.
        existing_stopped = True
        compose(root, values, uid, gid, ["stop", "--timeout", "30"])
        for _ in range(20):
            if port_is_free(8443):
                break
            time.sleep(0.25)
        if not port_is_free(8443):
            raise Refused("loopback port 8443 was not released by the exact existing project")
        workspace = Path(tempfile.mkdtemp(prefix="b07-rehearsal-", dir="/opt/luojia"))
        workspace.chmod(0o700)
        temporary_root = workspace / "platform"
        shutil.copytree(ROOT / "infra/platform", temporary_root,
                        ignore=shutil.ignore_patterns(".local", "__pycache__", "*.pyc"))
        chown_tree(workspace, uid, gid)
        report["checks"].append({"id": "maintenance-stop", "result": "PASS"})
        manage(temporary_root, uid, gid, "init")
        temporary_values = load_env(temporary_root / ".local/platform.env")
        if temporary_values["COMPOSE_PROJECT_NAME"] == existing_project:
            temporary_values = None
            raise Refused("temporary project identity collided with the existing project")
        project = temporary_values["COMPOSE_PROJECT_NAME"]
        if project_containers(project) or any(run(["docker", kind, "ls", "-q", "--filter",
                f"label=com.docker.compose.project={project}"]).stdout.strip()
                for kind in ("volume", "network")):
            temporary_values = None
            raise Refused("temporary project already has Docker objects")
        report["temporary_project"] = project
        report["workspace"] = str(workspace)
        update_report(report_path, report)
        report["checks"].append({"id": "clean-install:init", "result": "PASS"})
        for command in ("check", "pull", "up", "export-ca", "verify", "status"):
            manage(temporary_root, uid, gid, command)
            report["checks"].append({"id": f"clean-install:{command}", "result": "PASS"})
        report["logs"] = log_summary(temporary_root, temporary_values, uid, gid, 100)
        manage(temporary_root, uid, gid, "stop")
        manage(temporary_root, uid, gid, "up")
        manage(temporary_root, uid, gid, "verify")
        report["persistence"] = persistence_probe(temporary_root, uid, gid)
        report["checks"].append({"id": "stop-start-and-recreate-data-persistence", "result": "PASS"})
        manage(temporary_root, uid, gid, "down")
        cleanup = cleanup_project(temporary_values["COMPOSE_PROJECT_NAME"], require_complete=True)
    except Exception as exc:  # the report must retain a safe failure class, never command output
        failure = str(exc) if isinstance(exc, Refused) else type(exc).__name__
    finally:
        if temporary_root is not None and temporary_values is not None:
            try:
                compose(temporary_root, temporary_values, uid, gid, ["down", "--timeout", "30"])
                if cleanup.get("result") != "PASS":
                    cleanup = cleanup_project(temporary_values["COMPOSE_PROJECT_NAME"],
                                              require_complete=False)
            except Exception as exc:
                cleanup = {"result": "FAIL", "reason": str(exc) if isinstance(exc, Refused)
                           else type(exc).__name__}
        if workspace is not None and workspace.exists():
            if temporary_values is None or cleanup.get("result") == "PASS":
                try:
                    shutil.rmtree(workspace)
                except OSError:
                    cleanup = {"result": "FAIL", "reason": "workspace-removal-failed"}
            else:
                report["retained_workspace"] = str(workspace)
        restore_error = None
        if existing_stopped:
            try:
                # Start the original containers; up could recreate them from different config.
                compose(root, values, uid, gid, ["start", "--wait", "--wait-timeout", "180"])
                manage(root, uid, gid, "verify")
            except Exception as exc:
                restore_error = str(exc) if isinstance(exc, Refused) else type(exc).__name__
        try:
            after = sorted(item.get("Names") for item in project_containers(existing_project, all_objects=False))
        except Refused:
            after = []
            restore_error = restore_error or "postflight-inventory-unavailable"
        preserved = after == before and restore_error is None
        report["cleanup"] = cleanup
        report["existing_after"] = {"project": existing_project, "running_preserved": preserved,
                                    "container_names": after}
        if failure:
            report["failure"] = failure
        if restore_error:
            report["restore_failure"] = restore_error
        report["result"] = ("PASS_RESTRICTED_REHEARSAL" if not failure
                            and cleanup.get("result") == "PASS" and preserved else "FAIL")
        report["workspace_deleted"] = workspace is None or not workspace.exists()
        update_report(report_path, report)
    return 0 if report["result"] == "PASS_RESTRICTED_REHEARSAL" else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("inspect", "logs"):
        command = sub.add_parser(name)
        command.add_argument("--platform-root", type=Path, required=True)
        command.add_argument("--output", type=Path, required=True)
        if name == "logs":
            command.add_argument("--tail", type=int, default=100)
    rehearsal = sub.add_parser("rehearse")
    rehearsal.add_argument("--platform-root", type=Path, required=True)
    rehearsal.add_argument("--report", type=Path, required=True)
    rehearsal.add_argument("--allow-maintenance-stop", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "inspect":
            write_new_json(args.output, inspect_platform(args.platform_root))
            return 0
        if args.command == "logs":
            root, values, uid, gid = checked_platform_root(args.platform_root)
            payload = {"version": "tb07-scoped-log-report-v1", "result": "PASS",
                       "scope": "single-server-reviewed-fixed-harmless-demo",
                       "logs": log_summary(root, values, uid, gid, args.tail)}
            write_new_json(args.output, payload)
            return 0
        # Serialize maintenance. An interrupted operator must still reach finally.
        with maintenance_lock():
            def interrupted(signum, frame):
                raise Refused("operator-interrupted")
            previous = {sig: signal.signal(sig, interrupted) for sig in (signal.SIGTERM, signal.SIGINT)}
            try:
                return rehearse(args.platform_root, args.report, args.allow_maintenance_stop)
            finally:
                for sig, handler in previous.items():
                    signal.signal(sig, handler)
    except (Refused, OSError, ValueError, KeyError) as exc:
        print("BLOCKED: " + (str(exc) if isinstance(exc, Refused) else type(exc).__name__),
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
