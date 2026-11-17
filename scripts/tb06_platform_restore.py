#!/usr/bin/env python3
"""Apply a verified T-B06 bundle to a new isolated Compose project.

The command restores named-volume content and logical database dumps but leaves
all services stopped.  Starting or opening the restored instance is a separate
verification step so old queues, leases, sessions, and one-time identities are
never revived merely by applying a backup.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
from typing import Any

import tb06_recovery as recovery


ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / "infra/platform/b06-policy.json"
REQUIRED_CONFIG = {"compose.yaml", "images.lock.json", "gitea.app.ini", "Caddyfile",
                   "postgres-init.sh", "b08-policy.json", "b08.Caddyfile", "b08_hook.sh",
                   "b08_sentinel.sh", "b08_admission.py", "b08_hooks.py", "verify_b08_receive.py",
                   "b06-restore.override.json"}


class Runner:
    def run(self, command: list[str], *, env: dict[str, str], timeout: int = 300,
            input_bytes: bytes | None = None) -> subprocess.CompletedProcess:
        try:
            return subprocess.run(command, env=env, timeout=timeout, check=False,
                                  capture_output=True, input=input_bytes)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise recovery.Refused(f"command unavailable or timed out: {command[0]}") from exc


def checked(runner: Runner, command: list[str], environment: dict[str, str],
            *, timeout: int = 300, input_bytes: bytes | None = None) -> bytes:
    result = runner.run(command, env=environment, timeout=timeout, input_bytes=input_bytes)
    if result.returncode:
        raise recovery.Refused(f"command failed: {command[-1]}")
    return result.stdout


def copy_tree(source: Path, destination: Path, *, secret: bool) -> None:
    recovery.ensure_private_directory(source)
    destination.mkdir(mode=0o700)
    for relative, item in recovery.iter_tree(source):
        output = destination.joinpath(*Path(relative).parts)
        output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                     0o600 if secret else stat.S_IMODE(item.stat().st_mode) & 0o700)
        with item.open("rb") as reader, os.fdopen(fd, "wb") as writer:
            shutil.copyfileobj(reader, writer)


def rewrite_exact_line(path: Path, key: str, value: str) -> None:
    lines = path.read_text(encoding="utf-8").splitlines()
    matched = [index for index, line in enumerate(lines) if line.startswith(key + " = ")]
    if len(matched) != 1:
        raise recovery.Refused(f"expected one {key} setting")
    lines[matched[0]] = f"{key} = {value}"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.chmod(path, 0o600)


def validate_destination_identity(project: str, https_port: int) -> None:
    if not re.fullmatch(r"luojia-b06-[0-9a-f]{8}", project):
        raise recovery.Refused("restore project must be a new luojia-b06-<8 hex> name")
    if not 1024 <= https_port <= 65535 or https_port == 8443:
        raise recovery.Refused("restore HTTPS port must be a non-default unprivileged port")


def require_restore_identity() -> None:
    if os.getuid() not in {0, 1000}:
        raise recovery.Refused("reviewed restore requires root or host UID 1000")


def ensure_blank_engine_project(runner: Runner, project: str) -> None:
    """Refuse existing exact project resources before consuming a restore target."""
    environment = {key: value for key, value in os.environ.items()
                   if not key.startswith("COMPOSE_")}
    inventories = (
        ["docker", "ps", "--all", "--quiet", "--filter",
         f"label=com.docker.compose.project={project}"],
        ["docker", "volume", "ls", "--quiet", "--filter",
         f"label=com.docker.compose.project={project}"],
        ["docker", "network", "ls", "--quiet", "--filter",
         f"label=com.docker.compose.project={project}"],
    )
    if any(checked(runner, command, environment).strip() for command in inventories):
        raise recovery.Refused("restore project is not blank in Docker Engine")


def materialize(target: Path, target_id: str, project: str, https_port: int) -> tuple[Path, dict[str, Any]]:
    require_restore_identity()
    validate_destination_identity(project, https_port)
    recovery.ensure_private_directory(target)
    marker = recovery.load_json(target / "TB06_BLANK_TARGET.json")
    lock = recovery.load_json(target / "RESTORE_LOCKED.json")
    if marker.get("target_id") != target_id or lock.get("target_id") != target_id:
        raise recovery.Refused("target authorization does not match restore lock")
    if lock.get("controls", {}).get("writers_enabled") is not False:
        raise recovery.Refused("restored target is not writer-locked")
    restored = target / "restored"
    public, secret = restored / "public", restored / "secrets"
    config = public / "platform_config"
    if {item.name for item in config.iterdir()} != REQUIRED_CONFIG:
        raise recovery.Refused("restored platform config inventory mismatch")
    if (public / "gitea_data/data/sessions").exists():
        raise recovery.Refused("session state must not be restored")
    duplicate_app_ini = secret / "gitea_config/app.ini"
    if duplicate_app_ini.exists():
        bind_app_ini = secret / "platform_local/app.ini"
        if (duplicate_app_ini.is_symlink() or bind_app_ini.is_symlink()
                or duplicate_app_ini.read_bytes() != bind_app_ini.read_bytes()):
            raise recovery.Refused("volume and bind-mounted app.ini snapshots disagree")
        # Docker correctly refuses overwriting the read-only bind at this path.
        # The identical volume view is redundant; the protected bind is the
        # authoritative restored configuration.
        duplicate_app_ini.unlink()
    for volume_tree in (public / "gitea_data", secret / "gitea_config",
                        secret / "caddy_data", secret / "caddy_config"):
        if not volume_tree.exists():
            volume_tree.mkdir(mode=0o700)
        if volume_tree.is_symlink() or not volume_tree.is_dir():
            raise recovery.Refused("restored volume tree is not a real directory")
    instance = target / "instance"
    if instance.exists() or instance.is_symlink():
        raise recovery.Refused("instance directory already exists")
    instance.mkdir(mode=0o700)
    for name in REQUIRED_CONFIG:
        source = config / name
        destination = instance / name
        shutil.copyfile(source, destination)
        os.chmod(destination, 0o755 if name.endswith((".sh", ".py")) else 0o600)
    copy_tree(secret / "platform_local", instance / ".local", secret=True)
    if os.getuid() == 0:
        for tree in (instance / ".local", public / "gitea_data", secret / "gitea_config"):
            for path in [tree, *tree.rglob("*")]:
                if not path.is_symlink():
                    os.chown(path, 1000, 1000)
        os.chown(instance / "postgres-init.sh", 1000, 1000)
    env_path = instance / ".local/platform.env"
    values: dict[str, str] = {}
    for line in env_path.read_text(encoding="utf-8").splitlines():
        if not line or "=" not in line:
            raise recovery.Refused("invalid restored platform.env")
        key, value = line.split("=", 1)
        values[key] = value
    expected = {"COMPOSE_PROJECT_NAME", "PLATFORM_HOST", "HTTPS_PORT",
                "GITEA_IMAGE", "POSTGRES_IMAGE", "CADDY_IMAGE"}
    if set(values) != expected:
        raise recovery.Refused("restored platform.env keys changed")
    values["COMPOSE_PROJECT_NAME"] = project
    values["PLATFORM_HOST"] = "localhost"
    values["HTTPS_PORT"] = str(https_port)
    env_path.write_text("".join(f"{key}={values[key]}\n" for key in sorted(values)), encoding="utf-8")
    os.chmod(env_path, 0o600)
    rewrite_exact_line(instance / ".local/app.ini", "ROOT_URL", f"https://localhost:{https_port}/")
    rewrite_exact_line(instance / ".local/app.ini", "DOMAIN", "localhost")
    state = {
        "version": "tb06-materialized-v1",
        "target_id": target_id,
        "checkpoint_id": lock["checkpoint_id"],
        "project": project,
        "https_port": https_port,
        "services_started": False,
        "writers_enabled": False,
    }
    recovery.write_private(instance / "MATERIALIZED_LOCKED.json", recovery.canonical(state))
    return instance, state


def compose_context(instance: Path, state: dict[str, Any]) -> tuple[list[str], dict[str, str]]:
    env_path = instance / ".local/platform.env"
    values = dict(line.split("=", 1) for line in env_path.read_text().splitlines())
    if values.get("COMPOSE_PROJECT_NAME") != state["project"]:
        raise recovery.Refused("materialized project binding changed")
    environment = {key: value for key, value in os.environ.items()
                   if not key.startswith("COMPOSE_") and key not in values}
    environment.update(values)
    prefix = ["docker", "compose", "--project-name", state["project"],
              "--env-file", str(env_path), "-f", str(instance / "compose.yaml"),
              "-f", str(instance / "b06-restore.override.json")]
    return prefix, environment


def copy_into_container(runner: Runner, environment: dict[str, str], prefix: list[str],
                        service: str, source: Path, destination: str) -> None:
    output = checked(runner, prefix + ["ps", "--all", "--quiet", service], environment)
    ids = [line for line in output.decode().splitlines() if line]
    if len(ids) != 1 or not re.fullmatch(r"[0-9a-f]{12,64}", ids[0]):
        raise recovery.Refused(f"expected one blank {service} container")
    checked(runner, ["docker", "cp", "--archive", str(source) + "/.",
                     f"{ids[0]}:{destination}/"], environment, timeout=600)


def apply(target: Path, target_id: str, project: str, https_port: int, runner: Runner) -> dict[str, Any]:
    validate_destination_identity(project, https_port)
    require_restore_identity()
    ensure_blank_engine_project(runner, project)
    instance, state = materialize(target, target_id, project, https_port)
    prefix, environment = compose_context(instance, state)
    existing = checked(runner, prefix + ["ps", "--all", "--quiet"], environment)
    volumes = checked(runner, ["docker", "volume", "ls", "--quiet", "--filter",
                               f"label=com.docker.compose.project={project}"], environment)
    if existing.strip() or volumes.strip():
        raise recovery.Refused("restore project is not blank in Docker Engine")
    checked(runner, prefix + ["create"], environment, timeout=300)
    restored = target / "restored"
    copy_into_container(runner, environment, prefix, "gitea",
                        restored / "public/gitea_data", "/var/lib/gitea")
    copy_into_container(runner, environment, prefix, "gitea",
                        restored / "secrets/gitea_config", "/etc/gitea")
    copy_into_container(runner, environment, prefix, "caddy",
                        restored / "secrets/caddy_data", "/data")
    copy_into_container(runner, environment, prefix, "caddy",
                        restored / "secrets/caddy_config", "/config")
    # A failed ``up --wait`` may still have started PostgreSQL before Docker
    # reports a health/timeout error.  Record the attempt before invoking it so
    # every path issues an exact stop and never reports a false stopped state.
    postgres_start_attempted = False
    try:
        postgres_start_attempted = True
        checked(runner, prefix + ["up", "-d", "--wait", "--wait-timeout", "180", "postgres"],
                environment, timeout=240)
        for database in ("gitea", "integration"):
            dump = (restored / f"public/postgres/{database}.dump").read_bytes()
            owner = {"gitea": "gitea", "integration": "integration"}[database]
            checked(runner, prefix + ["exec", "-T", "postgres", "pg_restore", "-U", "postgres",
                                      "-d", database, "--clean", "--if-exists", "--no-owner",
                                      "--no-privileges", "--exit-on-error", "--role", owner],
                    environment, timeout=900, input_bytes=dump)
        c04_tables = checked(
            runner,
            prefix + ["exec", "-T", "postgres", "psql", "-U", "postgres", "-d", "integration",
                      "-Atqc", "SELECT count(*) FROM pg_tables WHERE schemaname=current_schema() AND tablename LIKE 'c04_%'"],
            environment)
        if c04_tables.strip() != b"0":
            raise recovery.Refused("restored C04 state requires its trusted lease/session invalidation adapter")
        # API tokens and OAuth grants are one-time identities.  Persistent user
        # accounts remain, but a restored operator must mint fresh scoped tokens.
        sanitize = """DO $$
DECLARE item text;
BEGIN
  FOREACH item IN ARRAY ARRAY['access_token','oauth2_grant','oauth2_authorization_code'] LOOP
    IF to_regclass('public.' || item) IS NOT NULL THEN
      EXECUTE format('TRUNCATE TABLE %I', item);
    END IF;
  END LOOP;
END $$;
"""
        checked(runner, prefix + ["exec", "-T", "postgres", "psql", "-U", "postgres", "-d", "gitea",
                                  "--no-psqlrc", "--set", "ON_ERROR_STOP=1"],
                environment, input_bytes=sanitize.encode())
    finally:
        if postgres_start_attempted:
            try:
                checked(runner, prefix + ["stop", "postgres"], environment, timeout=180)
            except recovery.Refused as exc:
                raise recovery.Refused(
                    "failed to stop restored postgres; restored service state is unknown"
                ) from exc
    running = checked(runner, prefix + ["ps", "--status", "running", "--services"], environment)
    if running.strip():
        raise recovery.Refused("restored services failed to return to stopped state")
    applied = dict(state)
    applied.update({"version": "tb06-applied-locked-v1", "database_restore": "PASS",
                    "persistent_trees_restored": ["gitea_data", "gitea_config",
                                                  "caddy_data", "caddy_config"],
                    "services_started": False})
    recovery.write_private(instance / "APPLIED_LOCKED.json", recovery.canonical(applied))
    return applied


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    command = sub.add_parser("apply", help="restore into a new project and leave it stopped")
    command.add_argument("--target", type=Path, required=True)
    command.add_argument("--target-id", required=True)
    command.add_argument("--project", required=True)
    command.add_argument("--https-port", type=int, required=True)
    args = parser.parse_args()
    try:
        result = apply(args.target.resolve(), args.target_id, args.project, args.https_port, Runner())
        print(json.dumps({"result": "PASS", "checkpoint_id": result["checkpoint_id"],
                          "project": result["project"], "services_started": False,
                          "writers_enabled": False}, sort_keys=True))
    except recovery.Refused as exc:
        print(json.dumps({"result": "REFUSED", "error": str(exc),
                          "services_started": None, "writers_enabled": False}, sort_keys=True))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
