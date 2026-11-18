#!/usr/bin/env python3
"""Read-only T-B07 source preflight and reproducible operations inventory.

The tool validates the already-delivered B02/B05/B08 deployment surfaces.  It
does not start Docker, read secret files, contact a server, or execute any
repository workload.  Integration mode additionally requires the exact B06
backup/recovery files to be present in the checked-out tree.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sys
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "infra/platform/b07-operations.json"
LEVELS = {"local": 0, "integration": 1}
READY_KEYS = {"implementation_ready", "integration_ready", "acceptance_ready"}


class Invalid(RuntimeError):
    """A reproducibility or safety invariant is not satisfied."""


def load_object(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise Invalid(f"invalid JSON: {path.relative_to(ROOT)}") from exc
    if not isinstance(value, dict):
        raise Invalid(f"JSON object required: {path.relative_to(ROOT)}")
    return value


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_repository_path(value: str) -> Path:
    pure = PurePosixPath(value)
    if not value or pure.is_absolute() or ".." in pure.parts or "\\" in value:
        raise Invalid(f"unsafe repository path: {value!r}")
    path = ROOT.joinpath(*pure.parts)
    if path.is_symlink() or any(parent.is_symlink() for parent in path.parents if parent != ROOT and ROOT in parent.parents):
        raise Invalid(f"source path must not be a symlink: {value}")
    if not path.resolve().is_relative_to(ROOT.resolve()):
        raise Invalid(f"source path escapes repository: {value}")
    return path


def exact_keys(value: dict[str, Any], expected: set[str], label: str) -> None:
    if set(value) != expected:
        raise Invalid(f"{label} keys changed")


def validate_profile(profile: dict[str, Any]) -> None:
    exact_keys(
        profile,
        {"version", "scope", "dependencies", "platform", "credentials", "components", "operations", "forbidden_fragments"},
        "profile",
    )
    if profile["version"] != "tb07-operations-v2":
        raise Invalid("unsupported operations profile")
    if profile["scope"] != "single-server-reviewed-fixed-harmless-demo":
        raise Invalid("operations scope was widened")
    dependencies = profile["dependencies"]
    if not isinstance(dependencies, list) or {item.get("task_id") for item in dependencies} != {
        "T-A05", "T-B02", "T-B05", "T-B06", "T-B08"
    }:
        raise Invalid("dependency inventory is incomplete")
    for dependency in dependencies:
        expected = {"task_id", "record_path", "required_readiness"}
        if dependency.get("task_id") == "T-B06":
            expected.add("acceptance_path")
        exact_keys(dependency, expected, "dependency")
        safe_repository_path(dependency["record_path"])
        if dependency.get("acceptance_path"):
            safe_repository_path(dependency["acceptance_path"])
        readiness = dependency["required_readiness"]
        if not isinstance(readiness, list) or not readiness or not set(readiness) <= READY_KEYS:
            raise Invalid("invalid dependency readiness requirement")
    platform = profile["platform"]
    exact_keys(
        platform,
        {"compose_project_pattern", "public_endpoints", "internal_endpoints", "persistent_volumes", "resource_budget"},
        "platform",
    )
    if platform["public_endpoints"] != ["127.0.0.1:8443"]:
        raise Invalid("only the reviewed loopback endpoint is allowed")
    if set(platform["persistent_volumes"]) != {
        "postgres_data", "gitea_data", "gitea_config", "caddy_data", "caddy_config"
    }:
        raise Invalid("persistent volume inventory changed")
    if not re.fullmatch(r"luojia-b02-\[0-9a-f\]\{8\}", platform["compose_project_pattern"]):
        raise Invalid("unexpected Compose project pattern")

    components = profile["components"]
    if not isinstance(components, list) or {item.get("id") for item in components} != {
        "platform", "runner", "receive-protection", "backup-recovery"
    }:
        raise Invalid("component inventory is incomplete")
    for component in components:
        exact_keys(component, {"id", "required_level", "dependency", "paths"}, "component")
        if component["required_level"] not in LEVELS or not component["paths"]:
            raise Invalid("invalid component level or empty path inventory")
        for value in component["paths"]:
            safe_repository_path(value)

    forbidden = profile["forbidden_fragments"]
    if not isinstance(forbidden, list) or not forbidden:
        raise Invalid("forbidden command fragments are required")
    operations = profile["operations"]
    if not isinstance(operations, dict) or not operations:
        raise Invalid("operation catalog is empty")
    for name, operation in operations.items():
        exact_keys(operation, {"risk", "steps"}, f"operation {name}")
        if not operation["risk"] or not operation["steps"]:
            raise Invalid(f"operation {name} is incomplete")
        for step in operation["steps"]:
            if not isinstance(step, str) or not step.strip():
                raise Invalid(f"operation {name} has an invalid step")
            if any(fragment in step for fragment in forbidden):
                raise Invalid(f"operation {name} contains forbidden command fragment")

    for credential in profile["credentials"]:
        exact_keys(
            credential,
            {"location", "classification", "required_mode", "committed"},
            "credential",
        )
        if credential["committed"] is not False:
            raise Invalid("credential material must never be committed")


def check_platform_sources() -> list[dict[str, Any]]:
    compose = (ROOT / "infra/platform/compose.yaml").read_text(encoding="utf-8")
    required = [
        '"127.0.0.1:${HTTPS_PORT:-8443}:8443"',
        "read_only: true",
        "cap_drop: [ALL]",
        "security_opt: [no-new-privileges:true]",
        "postgres_data:/var/lib/postgresql/data",
        "gitea_data:/var/lib/gitea",
    ]
    if any(item not in compose for item in required):
        raise Invalid("reviewed Compose safety or persistence invariant changed")
    if "/var/run/docker.sock" in compose or "privileged: true" in compose:
        raise Invalid("platform Compose exposes a forbidden runtime capability")
    if compose.count("ports:") != 1:
        raise Invalid("only the proxy may publish a host port")

    images = load_object(ROOT / "infra/platform/images.lock.json")
    if images.get("platform") != "linux/amd64" or set(images.get("images", {})) != {
        "gitea", "postgres", "caddy"
    }:
        raise Invalid("platform image lock inventory changed")
    for name, image in images["images"].items():
        digest = image.get("digest", "")
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
            raise Invalid(f"{name} image is not digest locked")
        if not image.get("ref", "").endswith("@" + digest):
            raise Invalid(f"{name} image ref does not bind its digest")

    runner = load_object(ROOT / "infra/runner/isolation-policy.json")
    runtime = runner.get("runtime", {})
    if runtime.get("docker_socket") is not False or runtime.get("privileged") is not False:
        raise Invalid("runner runtime exposes a forbidden capability")
    if runtime.get("network") != "none" or runtime.get("host_mounts") != []:
        raise Invalid("runner isolation boundary changed")

    b08 = load_object(ROOT / "infra/platform/b08-policy.json")
    entries = b08.get("entries", {})
    enabled = set(entries.get("enabled_for_demo", []))
    closed = set(entries.get("kept_closed", []))
    if enabled & closed or not {"pull_request_merge", "repository_auto_init", "tag_release_write"} <= closed:
        raise Invalid("B08 entry policy is incomplete or contradictory")
    return [
        {"id": "compose-safety", "result": "PASS"},
        {"id": "platform-image-locks", "result": "PASS"},
        {"id": "runner-isolation", "result": "PASS"},
        {"id": "b08-entry-policy", "result": "PASS"},
    ]


def check_dependencies(profile: dict[str, Any], level: str) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    checks: list[dict[str, Any]] = []
    missing: list[dict[str, str]] = []
    for dependency in profile["dependencies"]:
        task_id = dependency["task_id"]
        record_path = safe_repository_path(dependency["record_path"])
        required = level == "integration" or task_id in {"T-A05", "T-B02"}
        try:
            record = load_object(record_path)
            readiness = record.get("readiness")
            source_commit = record.get("source_commit")
            valid = (
                record.get("task_id") == task_id
                and record.get("status") == "done"
                and isinstance(readiness, dict)
                and all(readiness.get(key) is True for key in dependency["required_readiness"])
                and isinstance(source_commit, str)
                and re.fullmatch(r"[0-9a-f]{40}", source_commit) is not None
            )
            if not valid:
                raise Invalid(f"dependency handoff is not ready: {task_id}")
            details: dict[str, Any] = {"source_commit": source_commit}
            if task_id == "T-B06" and required:
                acceptance = load_object(safe_repository_path(dependency["acceptance_path"]))
                if (acceptance.get("task_id") != task_id
                        or acceptance.get("result") != "PASS_RESTRICTED_DEMO"
                        or acceptance.get("source_commit") != source_commit):
                    raise Invalid("T-B06 acceptance does not match its ready handoff")
                bindings = acceptance.get("source_binding")
                if not isinstance(bindings, list) or not bindings:
                    raise Invalid("T-B06 acceptance source binding is missing")
                for binding in bindings:
                    if not isinstance(binding, dict) or set(binding) != {"path", "sha256", "result"}:
                        raise Invalid("T-B06 acceptance source binding is malformed")
                    path = safe_repository_path(binding["path"])
                    if (binding["result"] != "PASS" or not path.is_file()
                            or sha256(path) != binding["sha256"]):
                        raise Invalid(f"T-B06 accepted source drifted: {binding['path']}")
                details["acceptance_result"] = acceptance["result"]
                details["bound_files"] = len(bindings)
            checks.append({"id": f"dependency:{task_id}", "required": required,
                           "result": "PASS", **details})
        except Invalid as exc:
            if required:
                missing.append({"component": "dependency-contract", "path": dependency["record_path"]})
                checks.append({"id": f"dependency:{task_id}", "required": True,
                               "result": "BLOCKED", "reason": str(exc)})
            else:
                checks.append({"id": f"dependency:{task_id}", "required": False,
                               "result": "NOT_RUN", "reason": str(exc)})
    return checks, missing


def source_check(level: str) -> tuple[dict[str, Any], int]:
    profile = load_object(PROFILE)
    validate_profile(profile)
    checks: list[dict[str, Any]] = [{"id": "operations-profile", "result": "PASS"}]
    artifacts: list[dict[str, Any]] = []
    missing: list[dict[str, str]] = []
    unavailable: list[dict[str, str]] = []
    dependency_checks, dependency_missing = check_dependencies(profile, level)
    checks.extend(dependency_checks)
    missing.extend(dependency_missing)
    for component in profile["components"]:
        required = LEVELS[component["required_level"]] <= LEVELS[level]
        component_missing: list[dict[str, str]] = []
        for value in component["paths"]:
            path = safe_repository_path(value)
            if not path.is_file():
                item = {"component": component["id"], "path": value}
                component_missing.append(item)
                if required:
                    missing.append(item)
                else:
                    unavailable.append(item)
                continue
            artifacts.append({"path": value, "sha256": sha256(path), "bytes": path.stat().st_size})
        checks.append({
            "id": f"component:{component['id']}",
            "dependency": component["dependency"],
            "required": required,
            "result": "BLOCKED" if required and component_missing else (
                "NOT_RUN" if component_missing else "PASS"
            ),
        })
    checks.extend(check_platform_sources())
    result = "PASS" if not missing else "BLOCKED"
    report = {
        "version": "tb07-preflight-report-v1",
        "scope": profile["scope"],
        "level": level,
        "result": result,
        "checks": checks,
        "missing": missing,
        "unavailable": unavailable,
        "artifacts": sorted(artifacts, key=lambda item: item["path"]),
        "notes": [
            "read-only source inspection; Docker and remote services were not contacted",
            "PASS at local level is not deployment, integration, recovery, upgrade, or acceptance evidence",
        ],
    }
    return report, 0 if result == "PASS" else 3


def write_report(path: Path, report: dict[str, Any]) -> None:
    if path.exists() or path.is_symlink():
        raise Invalid("report path must not already exist")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def show_operation(name: str) -> dict[str, Any]:
    profile = load_object(PROFILE)
    validate_profile(profile)
    try:
        operation = profile["operations"][name]
    except KeyError as exc:
        raise Invalid(f"unknown operation: {name}") from exc
    return {"version": profile["version"], "operation": name, **operation}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="run the read-only source preflight")
    check.add_argument("--level", choices=sorted(LEVELS), default="local")
    check.add_argument("--output", type=Path)
    show = sub.add_parser("show", help="print one reviewed operation without executing it")
    show.add_argument("operation")
    args = parser.parse_args()
    try:
        if args.command == "check":
            report, status = source_check(args.level)
            if args.output:
                write_report(args.output.resolve(), report)
            print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2))
            return status
        print(json.dumps(show_operation(args.operation), ensure_ascii=False, sort_keys=True, indent=2))
        return 0
    except Invalid as exc:
        print(json.dumps({"version": "tb07-preflight-report-v1", "result": "FAIL", "error": str(exc)}, ensure_ascii=False, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
