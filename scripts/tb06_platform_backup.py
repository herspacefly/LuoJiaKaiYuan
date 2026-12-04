#!/usr/bin/env python3
"""Collect a consistent T-B06 snapshot from the reviewed B02 Compose layout.

The operator must first provide a fresh maintenance receipt showing that all
external writers/queues are paused and job residue is zero.  This adapter then
stops ingress and Gitea, takes PostgreSQL logical dumps, stops PostgreSQL, and
copies the four non-database persistent volume trees from stopped containers.
It never copies PGDATA, job containers, workspaces, caches, or Docker state.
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
import tempfile
from typing import Any

import tb06_recovery as recovery


ROOT = Path(__file__).resolve().parents[1]
PLATFORM = ROOT / "infra/platform"
POLICY = PLATFORM / "b06-policy.json"


class Runner:
    def run(self, command: list[str], *, env: dict[str, str], timeout: int = 300,
            binary: bool = False) -> subprocess.CompletedProcess:
        try:
            return subprocess.run(command, env=env, timeout=timeout, check=False,
                                  capture_output=True, text=not binary)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise recovery.Refused(f"command unavailable or timed out: {command[0]}") from exc


def read_env(path: Path) -> dict[str, str]:
    if path.is_symlink() or not path.is_file() or stat.S_IMODE(path.stat().st_mode) & 0o077:
        raise recovery.Refused("platform.env must be a private regular file")
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#") or "=" not in line:
            raise recovery.Refused("invalid platform.env")
        key, value = line.split("=", 1)
        if key in values or not re.fullmatch(r"[A-Z][A-Z0-9_]+", key):
            raise recovery.Refused("duplicate or invalid platform.env key")
        values[key] = value
    required = {"COMPOSE_PROJECT_NAME", "PLATFORM_HOST", "HTTPS_PORT",
                "GITEA_IMAGE", "POSTGRES_IMAGE", "CADDY_IMAGE"}
    if set(values) != required or not re.fullmatch(r"luojia-b02-[0-9a-f]{8}", values["COMPOSE_PROJECT_NAME"]):
        raise recovery.Refused("unexpected source project settings")
    validate_images(values)
    return values


def validate_images(values: dict[str, str]) -> None:
    lock = recovery.load_json(PLATFORM / "images.lock.json")
    for service in ("gitea", "postgres", "caddy"):
        image = lock["images"][service]
        if values.get(service.upper() + "_IMAGE") != image["repository"] + "@" + image["platform_digest"]:
            raise recovery.Refused("platform image differs from reviewed lock")


def compose_prefix(platform: Path, compose_files: list[Path],
                   values: dict[str, str]) -> tuple[list[str], dict[str, str]]:
    environment = {key: value for key, value in os.environ.items()
                   if not key.startswith("COMPOSE_") and key not in values}
    environment.update(values)
    prefix = ["docker", "compose", "--project-name", values["COMPOSE_PROJECT_NAME"],
              "--env-file", str(platform / ".local/platform.env")]
    for compose_file in compose_files:
        prefix += ["-f", str(compose_file)]
    return prefix, environment


def checked(runner: Runner, command: list[str], environment: dict[str, str],
            *, timeout: int = 300, binary: bool = False) -> bytes | str:
    result = runner.run(command, env=environment, timeout=timeout, binary=binary)
    if result.returncode:
        # Command output can contain paths or database diagnostics.  Do not echo
        # it because this tool also handles secret-bearing source configuration.
        raise recovery.Refused(f"command failed: {command[-1]}")
    return result.stdout


def copy_regular_tree(source: Path, destination: Path) -> None:
    if source.is_symlink() or not source.is_dir():
        raise recovery.Refused(f"missing source directory: {source.name}")
    destination.mkdir(mode=0o700)
    for relative, item in recovery.iter_tree(source):
        output = destination.joinpath(*Path(relative).parts)
        output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with item.open("rb") as reader, os.fdopen(fd, "wb") as writer:
            shutil.copyfileobj(reader, writer)


def copy_platform_local(source: Path, destination: Path) -> None:
    """Copy only restore-required configuration/secrets, never local tools/cache."""
    recovery.ensure_private_directory(source)
    destination.mkdir(mode=0o700)
    for name in ("platform.env", "app.ini"):
        item = source / name
        if item.is_symlink() or not item.is_file():
            raise recovery.Refused(f"missing private platform file: {name}")
        recovery.write_private(destination / name, item.read_bytes())
    secret_source = source / "secrets"
    expected = {"postgres_admin_password", "gitea_db_password", "integration_db_password",
                "gitea_secret_key", "gitea_internal_token", "oauth2_jwt_secret",
                "lfs_jwt_secret"}
    if secret_source.is_symlink() or not secret_source.is_dir():
        raise recovery.Refused("missing platform secret directory")
    actual = {item.name for item in secret_source.iterdir()}
    if actual != expected:
        raise recovery.Refused("platform secret inventory mismatch")
    target = destination / "secrets"
    target.mkdir(mode=0o700)
    for name in expected:
        item = secret_source / name
        if item.is_symlink() or not item.is_file():
            raise recovery.Refused("platform secret must be a regular file")
        recovery.write_private(target / name, item.read_bytes())


def container_id(prefix: list[str], environment: dict[str, str], runner: Runner,
                 service: str) -> str:
    output = checked(runner, prefix + ["ps", "--all", "--quiet", service], environment)
    lines = [line.strip() for line in str(output).splitlines() if line.strip()]
    if len(lines) != 1 or not re.fullmatch(r"[0-9a-f]{12,64}", lines[0]):
        raise recovery.Refused(f"expected exactly one task-owned {service} container")
    return lines[0]


def docker_cp(runner: Runner, environment: dict[str, str], container: str,
              source: str, destination: Path) -> None:
    destination.mkdir(mode=0o700)
    checked(runner, ["docker", "cp", f"{container}:{source}/.", str(destination)], environment,
            timeout=600)


def remove_known_runtime_path(root: Path, relative: str) -> None:
    target = root.joinpath(*Path(relative).parts)
    if not target.exists():
        return
    if target.is_symlink() or root.resolve() not in target.resolve().parents:
        raise recovery.Refused("unsafe excluded runtime path")
    if target.is_dir():
        shutil.rmtree(target)
    else:
        target.unlink()


def plan() -> dict[str, Any]:
    policy = recovery.load_json(POLICY)
    recovery.validate_policy(policy)
    return {
        "version": "tb06-compose-collector-v1",
        "source": "reviewed B02 three-service Compose project",
        "order": [
            "validate fresh maintenance and zero-residue receipt",
            "stop caddy and gitea; verify only postgres remains running",
            "logical dump gitea and integration with PostgreSQL 17 client",
            "stop postgres and copy Gitea/Caddy persistent trees",
            "remove known sessions, split secrets, pack and read-back verify",
        ],
        "persistent": ["gitea DB", "integration DB", "gitea_data", "gitea_config",
                       "caddy_data", "caddy_config", "platform config/policy/hooks", "local secrets"],
        "excluded": policy["excluded_categories"],
        "failure": "source remains stopped; no writer is automatically reopened",
    }


def validate_source_model(prefix: list[str], environment: dict[str, str], runner: Runner,
                          platform: Path, config_source: Path) -> None:
    """Only resource-limit overrides may be omitted from the restore bundle.

    Compare rendered Compose models so a live extra volume, endpoint or writer
    cannot silently disappear from the supposedly complete backup.
    """
    actual = json.loads(str(checked(runner, prefix + ["config", "--format", "json"], environment)))
    expected_prefix = prefix[:prefix.index("-f")] + [
        "--project-directory", str(platform), "-f", str(config_source / "compose.yaml")]
    expected = json.loads(str(checked(runner, expected_prefix + ["config", "--format", "json"], environment)))
    for model in (actual, expected):
        if set(model.get("services", {})) != {"gitea", "postgres", "caddy"}:
            raise recovery.Refused("unsupported source Compose service inventory")
        for name, service in model["services"].items():
            for limit in ("mem_limit", "cpus"):
                service.pop(limit, None)
    if actual != expected:
        raise recovery.Refused("effective Compose differs from reviewed backup layout; unsupported override")


def collect(receipt_path: Path, output: Path, runner: Runner, *, platform: Path = PLATFORM,
            config_source: Path = PLATFORM, compose_files: list[Path] | None = None) -> dict[str, Any]:
    platform = platform.resolve()
    config_source = config_source.resolve()
    compose_files = [path.resolve() for path in (compose_files or [platform / "compose.yaml"])]
    if (platform.is_symlink() or config_source.is_symlink()
            or not platform.is_dir() or not config_source.is_dir()
            or any(path.is_symlink() or not path.is_file() for path in compose_files)):
        raise recovery.Refused("platform/config/Compose sources must be real existing paths")
    values = read_env(platform / ".local/platform.env")
    policy = recovery.load_json(POLICY)
    recovery.validate_policy(policy)
    receipt = recovery.load_json(receipt_path)
    recovery.validate_maintenance(receipt, policy)
    if receipt["source_project"] != values["COMPOSE_PROJECT_NAME"]:
        raise recovery.Refused("maintenance receipt belongs to another project")
    if output.exists() or output.is_symlink():
        raise recovery.Refused("backup output must not already exist")
    if output.parent.is_symlink() or not output.parent.is_dir():
        raise recovery.Refused("backup parent must be a real directory")
    if stat.S_IMODE(output.parent.stat().st_mode) & 0o077:
        raise recovery.Refused("backup parent must be private (0700)")

    prefix, environment = compose_prefix(platform, compose_files, values)
    validate_source_model(prefix, environment, runner, platform, config_source)
    staging = Path(tempfile.mkdtemp(prefix=".tb06-snapshot-", dir=output.parent))
    os.chmod(staging, 0o700)
    public, secret = staging / "public", staging / "secrets"
    public.mkdir(mode=0o700)
    secret.mkdir(mode=0o700)
    recovery.write_private(staging / "maintenance-receipt.json", recovery.canonical(receipt))

    # Do not resume automatically on failure or success.  A separate operator
    # decision is required after bundle read-back and current policy checks.
    checked(runner, prefix + ["stop", "caddy", "gitea"], environment, timeout=180)
    running = str(checked(runner, prefix + ["ps", "--status", "running", "--services"], environment))
    if {line.strip() for line in running.splitlines() if line.strip()} != {"postgres"}:
        raise recovery.Refused("writers did not quiesce to postgres-only state")

    # A maintenance receipt alone cannot prove another DB client has stopped.
    # No application connection may remain while separate logical dumps run.
    clients = checked(runner, prefix + ["exec", "-T", "postgres", "psql", "-U", "postgres",
        "-d", "postgres", "--no-psqlrc", "-Atqc",
        "SELECT count(*) FROM pg_stat_activity WHERE pid <> pg_backend_pid() "
        "AND backend_type='client backend' AND datname IN ('gitea','integration')"], environment)
    if str(clients).strip() != "0":
        raise recovery.Refused("database clients remain after maintenance pause")

    postgres = public / "postgres"
    postgres.mkdir(mode=0o700)
    roles = checked(runner, prefix + ["exec", "-T", "postgres", "pg_dumpall", "-U", "postgres",
                                      "--roles-only", "--no-role-passwords"], environment, binary=True)
    recovery.write_private(postgres / "roles.sql", bytes(roles))
    for database in policy["databases"]:
        dump = checked(runner, prefix + ["exec", "-T", "postgres", "pg_dump", "-U", "postgres",
                                         "-d", database, "--format=custom", "--no-owner",
                                         "--no-privileges"], environment, timeout=900, binary=True)
        recovery.write_private(postgres / f"{database}.dump", bytes(dump))
    checked(runner, prefix + ["stop", "postgres"], environment, timeout=180)
    if str(checked(runner, prefix + ["ps", "--status", "running", "--services"], environment)).strip():
        raise recovery.Refused("a platform service is still running after checkpoint")

    gitea_id = container_id(prefix, environment, runner, "gitea")
    caddy_id = container_id(prefix, environment, runner, "caddy")
    docker_cp(runner, environment, gitea_id, "/var/lib/gitea", public / "gitea_data")
    docker_cp(runner, environment, gitea_id, "/etc/gitea", secret / "gitea_config")
    docker_cp(runner, environment, caddy_id, "/data", secret / "caddy_data")
    docker_cp(runner, environment, caddy_id, "/config", secret / "caddy_config")
    copy_platform_local(platform / ".local", secret / "platform_local")
    duplicate_app_ini = secret / "gitea_config/app.ini"
    if duplicate_app_ini.exists():
        if (duplicate_app_ini.is_symlink()
                or duplicate_app_ini.read_bytes() != (secret / "platform_local/app.ini").read_bytes()):
            raise recovery.Refused("container and bind-mounted app.ini snapshots disagree")
        duplicate_app_ini.unlink()

    config = public / "platform_config"
    config.mkdir(mode=0o700)
    for name in policy["public_config_files"]:
        source = config_source / name
        if source.is_symlink() or not source.is_file():
            raise recovery.Refused(f"required platform config missing: {name}")
        shutil.copyfile(source, config / name)
        os.chmod(config / name, 0o600)
    for relative in policy["excluded_runtime_paths"]:
        remove_known_runtime_path(public, relative)

    result = recovery.pack(staging, output, POLICY)
    shutil.rmtree(staging)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("plan", help="print the reviewed object/order plan without contacting Docker")
    backup = sub.add_parser("backup", help="stop the source and create a verified split bundle")
    backup.add_argument("--maintenance-receipt", type=Path, required=True)
    backup.add_argument("--output", type=Path, required=True)
    backup.add_argument("--platform-dir", type=Path, default=PLATFORM,
                        help="deployed platform directory containing private .local")
    backup.add_argument("--config-source", type=Path, default=PLATFORM,
                        help="reviewed source directory for policy/hooks/public config")
    backup.add_argument("--compose-file", action="append", type=Path,
                        help="effective source Compose files in order; defaults to platform-dir/compose.yaml")
    args = parser.parse_args()
    try:
        if args.command == "plan":
            print(json.dumps(plan(), ensure_ascii=False, sort_keys=True, indent=2))
        else:
            result = collect(args.maintenance_receipt.resolve(), args.output.resolve(), Runner(),
                             platform=args.platform_dir,
                             config_source=args.config_source,
                             compose_files=args.compose_file)
            print(json.dumps({"result": "PASS", "checkpoint_id": result["checkpoint_id"],
                              "source_state": "stopped"}, sort_keys=True))
    except recovery.Refused as exc:
        print(json.dumps({"result": "REFUSED", "error": str(exc),
                          "source_state": "do-not-assume-resumed"}, sort_keys=True))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
