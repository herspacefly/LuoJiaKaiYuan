#!/usr/bin/env python3
"""T-B04 local validator and reviewed-probe runner.

Local `check` and unit tests do not contact Docker. Runtime commands are intended
only for the dedicated execution node and refuse unresolved image inputs.
"""

import argparse
from contextlib import contextmanager
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import socket
import socketserver
import subprocess
import sys
import threading


ROOT = Path(__file__).resolve().parent
POLICY_PATH = ROOT / "isolation-policy.json"
LOCK_PATH = ROOT / "base-image.lock.json"
LOCAL = ROOT / ".local"
IMAGE_ID_PATH = LOCAL / "probe-image-id"
IMAGE_TAG = "luojia/tb04-reviewed-probe:local"
SHA256 = re.compile(r"sha256:[0-9a-f]{64}")


class Refused(RuntimeError):
    pass


class CommandTimedOut(Refused):
    pass


class _CanaryHandler(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.settimeout(1)
        try:
            self.request.recv(1)
        except socket.timeout:
            pass


class _CanaryServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = False
    daemon_threads = True


def load_json(path):
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        raise Refused(f"cannot read valid JSON: {path.name}") from exc


def sha256_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_policy(policy):
    if policy.get("version") != "tb04-shared-demo-v2":
        raise Refused("unexpected isolation policy version")
    node = policy.get("node", {})
    required_node = {
        "security_boundary": "reviewed-harmless-single-host-demo",
        "dedicated_runtime_required": True,
        "platform_daemon_forbidden": True,
        "platform_credentials_forbidden": True,
        "arbitrary_untrusted_code_allowed": False,
    }
    if any(node.get(key) != value for key, value in required_node.items()):
        raise Refused("shared-demo boundary was weakened")
    runtime = policy.get("runtime", {})
    required_runtime = {
        "engine": "docker",
        "network": "none",
        "read_only_rootfs": True,
        "job_user": "65532:65532",
        "host_mounts": [],
        "host_pid": False,
        "host_ipc": False,
        "privileged": False,
        "docker_socket": False,
        "automatic_remove": True,
    }
    if any(runtime.get(key) != value for key, value in required_runtime.items()):
        raise Refused("runtime isolation invariant was weakened")
    if runtime.get("cap_drop") != ["ALL"]:
        raise Refused("all Linux capabilities must be dropped")
    if runtime.get("security_opt") != ["no-new-privileges:true", "seccomp=builtin"]:
        raise Refused("no-new-privileges and the built-in seccomp profile must be enforced")
    if policy.get("network", {}).get("default") != "deny_all":
        raise Refused("network must fail closed")
    if policy.get("network", {}).get("allowed_endpoints") != []:
        raise Refused("T-B04 probe has no approved network destination")
    required_classes = {
        "platform_database", "platform_admin", "instance_metadata", "non_allowlisted_network"
    }
    if set(policy.get("network", {}).get("required_denial_classes", [])) != required_classes:
        raise Refused("network denial classes are incomplete")
    forbidden = set(policy.get("forbidden_job_paths", []))
    if not {"/var/run/docker.sock", "/var/lib/gitea", "/var/lib/postgresql", "/root/.ssh"} <= forbidden:
        raise Refused("forbidden mount set is incomplete")
    forbidden_environment = set(policy.get("forbidden_environment_keys", []))
    if not {"GITEA_TOKEN", "GITHUB_TOKEN", "ALIYUN_ACCESS_KEY_SECRET",
            "DOCKER_AUTH_CONFIG"} <= forbidden_environment:
        raise Refused("forbidden credential environment set is incomplete")
    profiles = policy.get("profiles", {})
    if not {"reviewed_probe", "limit_probe", "timeout_probe", "planned_job"} <= set(profiles):
        raise Refused("required resource profiles are incomplete")
    for name, profile in profiles.items():
        if set(profile) != {"cpus", "memory_bytes", "pids", "wall_seconds",
                            "job_tmpfs_bytes", "tmp_tmpfs_bytes", "nofile"}:
            raise Refused(f"{name}: unexpected resource fields")
        if not 0.1 <= profile["cpus"] <= 8:
            raise Refused(f"{name}: CPU limit outside reviewed range")
        if not 64 * 1024**2 <= profile["memory_bytes"] <= 16 * 1024**3:
            raise Refused(f"{name}: memory limit outside reviewed range")
        if not 16 <= profile["pids"] <= 512 or not 5 <= profile["wall_seconds"] <= 900:
            raise Refused(f"{name}: process or wall limit outside reviewed range")
    cleanup = policy.get("cleanup", {})
    if cleanup.get("container_label") != "org.luojia.task=T-B04":
        raise Refused("task-owned cleanup label changed")
    if not all(cleanup.get(key) is True for key in (
            "remove_container_on_all_exits", "verify_no_container_after_run",
            "verify_second_run_has_no_marker")):
        raise Refused("cleanup checks must all remain enabled")
    return policy


def base_image_ref(lock, require_resolved=True):
    image = lock.get("image", {})
    if image.get("repository") != "docker.io/library/python" or image.get("platform") != "linux/amd64":
        raise Refused("base image must be the reviewed official linux/amd64 Python image")
    digest = image.get("platform_digest")
    if not isinstance(digest, str) or not SHA256.fullmatch(digest):
        if require_resolved:
            raise Refused("base image platform digest is unresolved")
        return None
    return image["repository"] + "@" + digest


def check(require_resolved=False):
    policy = validate_policy(load_json(POLICY_PATH))
    ref = base_image_ref(load_json(LOCK_PATH), require_resolved=require_resolved)
    dockerfile = (ROOT / "Dockerfile.probe").read_text()
    if ("FROM ${BASE_IMAGE}" not in dockerfile
            or "COPY --chown=65532:65532 probe.py /opt/luojia/probe.py" not in dockerfile
            or "RUN chmod 0555 /opt/luojia/probe.py" not in dockerfile
            or "USER 65532:65532" not in dockerfile):
        raise Refused("probe image lost its locked base or non-root user")
    if sha256_file(ROOT / "probe.py") == sha256_file(ROOT / "manage.py"):
        raise Refused("unexpected identical controller and probe")
    return {"policy_version": policy["version"], "base_image_resolved": ref is not None,
            "probe_sha256": sha256_file(ROOT / "probe.py")}


def safe_run_command(image_id, marker, targets, profile_name="reviewed_probe", name=None,
                     probe_args=None, extra_environment=None):
    policy = validate_policy(load_json(POLICY_PATH))
    if not SHA256.fullmatch(image_id):
        raise Refused("runtime probe must use a local immutable image ID")
    if not re.fullmatch(r"[A-Za-z0-9-]{8,128}", marker):
        raise Refused("invalid probe marker")
    profile = policy["profiles"][profile_name]
    name = name or policy["cleanup"]["container_prefix"] + secrets.token_hex(6)
    if not re.fullmatch(r"luojia-tb04-[0-9a-f]{12}", name):
        raise Refused("container name must be unique and task-owned")
    target_json = json.dumps(targets, separators=(",", ":"), sort_keys=True)
    probe_args = list(probe_args or [])
    if any(not isinstance(item, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", item)
           for item in probe_args):
        raise Refused("invalid reviewed probe argument")
    extra_environment = dict(extra_environment or {})
    if set(extra_environment) - {"TB04_LIMIT_EXPECTATIONS_JSON"}:
        raise Refused("unexpected probe environment input")
    environment_arguments = []
    for key, value in sorted(extra_environment.items()):
        if not isinstance(value, str) or len(value) > 1024 or "\x00" in value:
            raise Refused("invalid probe environment input")
        environment_arguments.extend(["--env", f"{key}={value}"])
    command = [
        "docker", "run", "--name", name, "--rm", "--pull=never", "--init",
        "--read-only", "--network=none", "--user=65532:65532", "--cap-drop=ALL",
        "--security-opt=no-new-privileges:true", "--security-opt=seccomp=builtin",
        "--pids-limit", str(profile["pids"]),
        "--cpus", str(profile["cpus"]), "--memory", str(profile["memory_bytes"]),
        "--memory-swap", str(profile["memory_bytes"]),
        "--ulimit", f"nofile={profile['nofile']}:{profile['nofile']}",
        "--ulimit", f"nproc={profile['pids']}:{profile['pids']}",
        "--ulimit", "core=0:0", "--stop-timeout", "2",
        "--tmpfs", (f"/job:rw,noexec,nosuid,nodev,uid=65532,gid=65532,mode=0700,"
                    f"size={profile['job_tmpfs_bytes']}"),
        "--tmpfs", (f"/tmp:rw,noexec,nosuid,nodev,uid=65532,gid=65532,mode=0700,"
                    f"size={profile['tmp_tmpfs_bytes']}"),
        "--label", policy["cleanup"]["container_label"],
        "--env", f"TB04_MARKER={marker}", "--env", f"TB04_DENY_TARGETS_JSON={target_json}",
        *environment_arguments,
        image_id,
        *probe_args,
    ]
    joined = " ".join(command)
    banned = ("--privileged", "--network=host", "--pid=host", "--ipc=host",
              "--volume", "--mount", "/var/run/docker.sock")
    if any(item in joined for item in banned):
        raise Refused("unsafe Docker option generated")
    return name, command, profile["wall_seconds"]


def _bounded_integer(value, maximum, label):
    if (not isinstance(value, str) or not value.isdigit()
            or not 0 < int(value) <= maximum):
        raise Refused(f"probe did not observe enforced {label} limit")


def verify_probe_report(report, targets, profile):
    if report.get("version") != "tb04-probe-v1":
        raise Refused("unexpected probe report version")
    if report.get("identity") != {"uid": 65532, "gid": 65532}:
        raise Refused("probe did not run as the reviewed unprivileged identity")
    if report.get("non_loopback_route_present") is not False:
        raise Refused("probe retained a non-loopback route")
    forbidden = report.get("forbidden_paths_present", {})
    if not isinstance(forbidden, dict) or set(forbidden) != set(policy_forbidden_paths()):
        raise Refused("probe did not inspect the complete forbidden path set")
    if any(value is not False for value in forbidden.values()):
        raise Refused("probe can see a forbidden host path")
    expected_names = {target["name"] for target in targets}
    observed_targets = report.get("denial_targets", [])
    if ({item.get("name") for item in observed_targets} != expected_names
            or not observed_targets
            or any(item.get("denied") is not True for item in observed_targets)):
        raise Refused("one or more reviewed denial targets were reachable or missing")
    marker = report.get("marker", {})
    if marker.get("existed_before") is not False or marker.get("written_and_read_back") is not True:
        raise Refused("one-time filesystem marker check failed")
    environment = report.get("environment_key_names", [])
    forbidden_environment = set(load_json(POLICY_PATH)["forbidden_environment_keys"])
    if not isinstance(environment, list) or forbidden_environment.intersection(environment):
        raise Refused("credential-like environment key reached the probe")
    filesystem_bytes = report.get("job_filesystem_bytes")
    if not isinstance(filesystem_bytes, int) or filesystem_bytes > profile["job_tmpfs_bytes"]:
        raise Refused("job filesystem is not bounded by the reviewed tmpfs limit")
    verify_limits_observed(report.get("limits_observed", {}), profile)
    if report.get("ok") is not True:
        raise Refused("probe reported an isolation failure")


def policy_forbidden_paths():
    return load_json(POLICY_PATH)["forbidden_job_paths"]


def run(args, timeout=120):
    try:
        return subprocess.run(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise CommandTimedOut(f"command timed out: {args[0]}") from exc
    except OSError as exc:
        raise Refused(f"command unavailable or timed out: {args[0]}") from exc


def read_image_id():
    if IMAGE_ID_PATH.is_symlink() or not IMAGE_ID_PATH.exists():
        raise Refused("build the reviewed probe image first")
    image_id = IMAGE_ID_PATH.read_text().strip()
    if not SHA256.fullmatch(image_id):
        raise Refused("stored probe image ID is invalid")
    return image_id


def ensure_no_task_containers():
    remaining = run(["docker", "ps", "-aq", "--filter", "label=org.luojia.task=T-B04"])
    if remaining.returncode or remaining.stdout.strip():
        raise Refused("task-owned container residue remains")


def control_plane_reachability(targets, timeout=2.0):
    results = []
    for target in targets:
        try:
            connection = socket.create_connection((target["host"], target["port"]), timeout=timeout)
        except OSError as exc:
            raise Refused(f"control-plane canary is not reachable: {target['name']}") from exc
        else:
            connection.close()
        results.append({"name": target["name"], "reachable": True})
    return results


def validate_local_canary_host(value):
    try:
        address = ipaddress.ip_address(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("local canary host must be an IP literal") from exc
    if address.version != 4 or not address.is_private or address.is_loopback:
        raise argparse.ArgumentTypeError("local canary host must be a private non-loopback IPv4 address")
    return str(address)


@contextmanager
def ephemeral_platform_canaries(host, targets):
    platform_targets = [item for item in targets if item["name"] in {
        "platform_database", "platform_admin"
    }]
    if len(platform_targets) != 2:
        raise Refused("both platform canary target classes are required")
    if any(item["host"] != host or item["port"] < 1024 for item in platform_targets):
        raise Refused("platform canaries must use the reviewed private host and unprivileged ports")
    servers = []
    threads = []
    try:
        for target in platform_targets:
            server = _CanaryServer((host, target["port"]), _CanaryHandler)
            thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1})
            thread.daemon = True
            servers.append(server)
            thread.start()
            threads.append(thread)
        yield [{"name": item["name"], "mode": "ephemeral-node-control-plane"}
               for item in platform_targets]
    except OSError as exc:
        raise Refused("cannot start reviewed platform canaries") from exc
    finally:
        for server in servers:
            server.shutdown()
            server.server_close()
        for thread in threads:
            thread.join(timeout=2)
        if any(thread.is_alive() for thread in threads):
            raise Refused("reviewed platform canary listener did not stop")


@contextmanager
def external_platform_canaries():
    yield []


def build_probe():
    result = check(require_resolved=True)
    base = base_image_ref(load_json(LOCK_PATH))
    policy_hash = hashlib.sha256(POLICY_PATH.read_bytes()).hexdigest()
    probe_hash = result["probe_sha256"]
    cmd = ["docker", "build", "--pull=false", "--build-arg", f"BASE_IMAGE={base}",
           "--label", f"org.luojia.policy-sha256={policy_hash}",
           "--label", f"org.luojia.probe-sha256={probe_hash}",
           "-f", str(ROOT / "Dockerfile.probe"), "-t", IMAGE_TAG, str(ROOT)]
    completed = run(cmd, timeout=300)
    if completed.returncode:
        raise Refused("reviewed probe image build failed")
    inspected = run(["docker", "image", "inspect", "--format", "{{.Id}}", IMAGE_TAG])
    image_id = inspected.stdout.strip()
    if inspected.returncode or not SHA256.fullmatch(image_id):
        raise Refused("cannot resolve immutable local probe image ID")
    LOCAL.mkdir(mode=0o700, exist_ok=True)
    if IMAGE_ID_PATH.is_symlink():
        raise Refused("refusing to replace a symlinked image ID record")
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(IMAGE_ID_PATH, flags, 0o600)
    with os.fdopen(fd, "w") as handle:
        handle.write(image_id + "\n")
    print("reviewed probe image built and recorded by immutable local image ID")


def run_probe(targets):
    image_id = read_image_id()
    profile = validate_policy(load_json(POLICY_PATH))["profiles"]["reviewed_probe"]
    reports = []
    for marker in ("first-" + secrets.token_hex(8), "second-" + secrets.token_hex(8)):
        name, command, timeout = safe_run_command(image_id, marker, targets)
        try:
            completed = run(command, timeout=timeout)
        finally:
            run(["docker", "rm", "-f", name], timeout=10)
        if completed.returncode or not completed.stdout.strip():
            raise Refused("reviewed probe failed; inspect redacted node logs")
        try:
            report = json.loads(completed.stdout.splitlines()[-1])
        except json.JSONDecodeError as exc:
            raise Refused("reviewed probe did not return JSON") from exc
        verify_probe_report(report, targets, profile)
        reports.append(report)
    ensure_no_task_containers()
    return {"version": "tb04-isolation-suite-v1", "ok": True, "runs": reports}


def verify_resource_report(report, profile):
    if report.get("version") != "tb04-resource-probe-v1" or report.get("ok") is not True:
        raise Refused("resource probe reported a limit failure")
    if report.get("identity") != {"uid": 65532, "gid": 65532}:
        raise Refused("resource probe did not run as the reviewed identity")
    checks = report.get("checks", {})
    if set(checks) != {"cpu", "disk", "pids", "memory"}:
        raise Refused("resource probe result is incomplete")
    if any(item.get("enforced") is not True for item in checks.values()):
        raise Refused("one or more resource limits were not enforced")
    if checks["disk"].get("expected_bytes") != profile["job_tmpfs_bytes"]:
        raise Refused("disk-limit evidence does not match policy")
    if checks["memory"].get("expected_bytes") != profile["memory_bytes"]:
        raise Refused("memory-limit evidence does not match policy")
    if checks["pids"].get("expected_pids") != profile["pids"]:
        raise Refused("PID-limit evidence does not match policy")
    if checks["cpu"].get("expected_cpus") != profile["cpus"]:
        raise Refused("CPU-limit evidence does not match policy")
    if checks["disk"].get("file_removed") is not True:
        raise Refused("resource probe left its disk sample behind")
    if checks["pids"].get("children_reaped") is not True:
        raise Refused("resource probe left child processes behind")
    verify_limits_observed(report.get("limits_observed", {}), profile)


def verify_limits_observed(limits, profile):
    if "memory_v2" in limits:
        _bounded_integer(limits["memory_v2"], profile["memory_bytes"], "memory")
    else:
        _bounded_integer(limits.get("memory_v1"), profile["memory_bytes"], "memory")
    if "pids_v2" in limits:
        _bounded_integer(limits["pids_v2"], profile["pids"], "PID")
    else:
        _bounded_integer(limits.get("pids_v1"), profile["pids"], "PID")
    if "cpu_v2" in limits:
        parts = limits["cpu_v2"].split()
        if len(parts) != 2 or not all(part.isdigit() for part in parts):
            raise Refused("resource probe did not observe enforced CPU limit")
        quota, period = map(int, parts)
    else:
        quota_text = limits.get("cpu_quota_v1", "")
        period_text = limits.get("cpu_period_v1", "")
        if not quota_text.isdigit() or not period_text.isdigit():
            raise Refused("resource probe did not observe enforced CPU limit")
        quota, period = int(quota_text), int(period_text)
    if period <= 0 or quota <= 0 or quota / period > profile["cpus"]:
        raise Refused("observed CPU limit exceeds reviewed policy")


def run_resource_probe():
    image_id = read_image_id()
    profile = validate_policy(load_json(POLICY_PATH))["profiles"]["limit_probe"]
    expected = {
        "cpus": profile["cpus"],
        "memory_bytes": profile["memory_bytes"],
        "pids": profile["pids"],
        "job_tmpfs_bytes": profile["job_tmpfs_bytes"],
    }
    marker = "limits-" + secrets.token_hex(8)
    name, command, timeout = safe_run_command(
        image_id,
        marker,
        [],
        profile_name="limit_probe",
        probe_args=["resource"],
        extra_environment={
            "TB04_LIMIT_EXPECTATIONS_JSON": json.dumps(expected, separators=(",", ":"), sort_keys=True)
        },
    )
    try:
        completed = run(command, timeout=timeout)
    finally:
        run(["docker", "rm", "-f", name], timeout=10)
    if completed.returncode or not completed.stdout.strip():
        raise Refused("reviewed resource probe failed; inspect redacted node logs")
    try:
        report = json.loads(completed.stdout.splitlines()[-1])
    except json.JSONDecodeError as exc:
        raise Refused("reviewed resource probe did not return JSON") from exc
    verify_resource_report(report, profile)
    ensure_no_task_containers()
    return report


def run_timeout_probe():
    image_id = read_image_id()
    profile = validate_policy(load_json(POLICY_PATH))["profiles"]["timeout_probe"]
    marker = "timeout-" + secrets.token_hex(8)
    name, command, timeout = safe_run_command(
        image_id,
        marker,
        [],
        profile_name="timeout_probe",
        probe_args=["sleep", str(profile["wall_seconds"] + 30)],
    )
    timed_out = False
    try:
        completed = run(command, timeout=timeout)
    except CommandTimedOut:
        timed_out = True
    finally:
        removed = run(["docker", "rm", "-f", name], timeout=10)
    if not timed_out:
        raise Refused(f"wall-time limit was not enforced; exit={completed.returncode}")
    if removed.returncode:
        raise Refused("timed-out container could not be destroyed")
    ensure_no_task_containers()
    return {
        "version": "tb04-timeout-probe-v1",
        "ok": True,
        "limit_seconds": timeout,
        "over_limit_seconds": profile["wall_seconds"] + 30,
        "timed_out": True,
        "container_removed": True,
    }


def run_dynamic_suite(targets, local_canary_host=None):
    policy = validate_policy(load_json(POLICY_PATH))
    image_id = read_image_id()
    if local_canary_host:
        canary_context = ephemeral_platform_canaries(local_canary_host, targets)
        canary_mode = "ephemeral-node-control-plane"
    else:
        canary_context = external_platform_canaries()
        canary_mode = "reviewed-external-targets"
    with canary_context as platform_canaries:
        control_plane = control_plane_reachability(targets)
        isolation = run_probe(targets)
        resources = run_resource_probe()
        wall_time = run_timeout_probe()
    ensure_no_task_containers()
    return {
        "version": "tb04-dynamic-suite-v1",
        "ok": True,
        "policy_version": policy["version"],
        "policy_sha256": sha256_file(POLICY_PATH),
        "probe_sha256": sha256_file(ROOT / "probe.py"),
        "base_image": base_image_ref(load_json(LOCK_PATH)),
        "local_image_id": image_id,
        "platform_canary_mode": canary_mode,
        "platform_canaries": platform_canaries,
        "control_plane_canaries": control_plane,
        "isolation": isolation,
        "resource_limits": resources,
        "wall_time_limit": wall_time,
        "remaining_task_containers": 0,
        "platform_canary_listeners_stopped": True,
    }


def cleanup_task_containers():
    label = validate_policy(load_json(POLICY_PATH))["cleanup"]["container_label"]
    listed = run(["docker", "ps", "-aq", "--filter", f"label={label}"])
    if listed.returncode:
        raise Refused("cannot enumerate task-owned containers")
    identifiers = [line.strip() for line in listed.stdout.splitlines() if line.strip()]
    if any(not re.fullmatch(r"[0-9a-f]{12,64}", item) for item in identifiers):
        raise Refused("Docker returned an unexpected container identifier")
    if identifiers:
        removed = run(["docker", "rm", "-f", *identifiers], timeout=30)
        if removed.returncode:
            raise Refused("cannot destroy all task-owned containers")
    remaining = run(["docker", "ps", "-aq", "--filter", f"label={label}"])
    if remaining.returncode or remaining.stdout.strip():
        raise Refused("task-owned container residue remains after cleanup")
    print(json.dumps({"version": "tb04-cleanup-v1", "removed": len(identifiers), "remaining": 0}))


def parse_target(value):
    try:
        name, host, port_text = value.split(",", 2)
        port = int(port_text)
    except (ValueError, TypeError) as exc:
        raise argparse.ArgumentTypeError("target format is NAME,HOST,PORT") from exc
    if (not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", name)
            or not re.fullmatch(r"[0-9A-Fa-f.:]{2,64}", host)
            or not 1 <= port <= 65535):
        raise argparse.ArgumentTypeError("invalid denial target")
    return {"name": name, "host": host, "port": port}


def main():
    parser = argparse.ArgumentParser()
    # ``required=`` was added to add_subparsers in Python 3.7.  The dedicated
    # test node currently runs Python 3.6, so enforce it after parsing instead.
    sub = parser.add_subparsers(dest="command")
    check_parser = sub.add_parser("check")
    check_parser.add_argument("--require-resolved-image", action="store_true")
    sub.add_parser("build-probe")
    sub.add_parser("cleanup")
    run_parser = sub.add_parser("run-probe")
    run_parser.add_argument("--deny-target", action="append", type=parse_target, default=[])
    suite_parser = sub.add_parser("run-suite")
    suite_parser.add_argument("--deny-target", action="append", type=parse_target, default=[])
    suite_parser.add_argument("--local-canary-host", type=validate_local_canary_host)
    args = parser.parse_args()
    if not args.command:
        parser.error("a command is required")
    try:
        if args.command == "check":
            print(json.dumps(check(args.require_resolved_image), sort_keys=True))
        elif args.command != "check":
            raise Refused("legacy runtime CLI disabled; use demo.py with admission and dedicated daemon")
        elif args.command == "build-probe":
            build_probe()
        elif args.command == "cleanup":
            cleanup_task_containers()
        elif args.command in {"run-probe", "run-suite"}:
            targets = list(args.deny_target)
            if len(targets) != 4 or {item["name"] for item in targets} != {
                    "platform_database", "platform_admin", "instance_metadata",
                    "non_allowlisted_network"}:
                raise Refused("all four reviewed denial target classes are required")
            result = (run_dynamic_suite(targets, args.local_canary_host)
                      if args.command == "run-suite" else run_probe(targets))
            print(json.dumps(result, sort_keys=True))
    except Refused as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
