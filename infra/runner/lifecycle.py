#!/usr/bin/env python3
"""Fixed-probe lifecycle for the single-host B04 demonstration.

This controller never accepts shell commands, repository code, mounts or secrets.
Its exclusive lock, journal and audit belong to the trusted control plane. Docker
access always names the dedicated socket; the platform daemon is never selected.
"""
import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import threading
import time


_ADMISSION_SPEC = importlib.util.spec_from_file_location(
    "b04_controller_admission", Path(__file__).resolve().parent / "admission.py")
admission = importlib.util.module_from_spec(_ADMISSION_SPEC)
_ADMISSION_SPEC.loader.exec_module(admission)
_MANAGE_SPEC = importlib.util.spec_from_file_location(
    "b04_controller_report_verification", Path(__file__).resolve().parent / "manage.py")
report_verification = importlib.util.module_from_spec(_MANAGE_SPEC)
_MANAGE_SPEC.loader.exec_module(report_verification)


class Refused(RuntimeError):
    """A required invariant or operation could not be established."""


PROFILES = {
    "reviewed_probe": {"cpus": .5, "memory_bytes": 268435456, "pids": 64,
                       "wall_seconds": 30, "job_tmpfs_bytes": 134217728,
                       "tmp_tmpfs_bytes": 33554432, "nofile": 1024},
    "limit_probe": {"cpus": .5, "memory_bytes": 134217728, "pids": 32,
                    "wall_seconds": 15, "job_tmpfs_bytes": 8388608,
                    "tmp_tmpfs_bytes": 8388608, "nofile": 128},
    "timeout_probe": {"cpus": .25, "memory_bytes": 67108864, "pids": 16,
                      "wall_seconds": 5, "job_tmpfs_bytes": 4194304,
                      "tmp_tmpfs_bytes": 4194304, "nofile": 64},
}
SHA = re.compile(r"sha256:[a-f0-9]{64}")
HEX = re.compile(r"[a-f0-9]{64}")
ENVIRONMENT = re.compile(r"[a-f0-9]{32}")
SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
DENIAL_CLASSES = {"platform_database", "platform_admin", "instance_metadata", "non_allowlisted_network"}


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Controller:
    def __init__(self, config_path, state_dir, runner=subprocess.run,
                 clock=time.monotonic, sleeper=time.sleep, bundle_root=None, lock_path=None):
        self.config_path = Path(config_path)
        self.bundle_root = (Path(bundle_root) if bundle_root is not None
                            else Path(__file__).resolve().parent)
        metadata = self.config_path.lstat()
        if (not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.getuid()
                or metadata.st_mode & 0o022):
            raise Refused("configuration must be owned, regular and not group/world writable")
        self.state = Path(state_dir)
        self.runner = runner
        self.clock = clock
        self.sleeper = sleeper
        self.cancel_event = threading.Event()
        self.config_bytes = self.config_path.read_bytes()
        self.config = json.loads(self.config_bytes)
        self._validate_config()
        # lock_path is trusted dependency injection for local tests only. The
        # CLI always uses the one runtime lock, independent of state_dir/owner.
        self.lock_path = Path(lock_path) if lock_path is not None else Path("/run/luojia-b04/controller.lock")
        self.state.mkdir(mode=0o700, parents=True, exist_ok=True)
        state_stat = self.state.lstat()
        if (not stat.S_ISDIR(state_stat.st_mode) or state_stat.st_uid != os.getuid()
                or state_stat.st_mode & 0o077):
            raise Refused("controller state must be an owned private directory")
        self.prefix = "luojia-b04-" + digest(self.config["owner"].encode())[:8] + "-"
        self.env = {"PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
                    "HOME": str(self.state), "DOCKER_CONFIG": str(self.state / "docker-config"),
                    "LANG": "C.UTF-8"}
        (self.state / "docker-config").mkdir(mode=0o700, exist_ok=True)
        self._write("docker-config/config.json", {})

    def _validate_config(self):
        fields = {"schema_version", "owner", "docker_socket", "docker_data_root",
                  "daemon_id", "image_id", "policy_sha256", "probe_sha256"}
        c = self.config
        if set(c) != fields or c["schema_version"] != 1:
            raise Refused("unexpected controller configuration")
        if not isinstance(c["owner"], str) or not SAFE_ID.fullmatch(c["owner"]):
            raise Refused("invalid controller owner")
        if (not isinstance(c["docker_socket"], str)
                or not re.fullmatch(r"unix:///run/luojia-b04/[A-Za-z0-9_.-]+\.sock", c["docker_socket"])):
            raise Refused("only the dedicated B04 Unix socket is allowed")
        if (not isinstance(c["docker_data_root"], str)
                or not re.fullmatch(r"/var/lib/luojia-b04(?:/[A-Za-z0-9_.-]+)?", c["docker_data_root"])):
            raise Refused("dedicated B04 Docker data root required")
        if not isinstance(c["daemon_id"], str) or not c["daemon_id"].strip():
            raise Refused("dedicated daemon identity required")
        if not isinstance(c["image_id"], str) or not SHA.fullmatch(c["image_id"]):
            raise Refused("immutable local image ID required")
        if any(not isinstance(c[k], str) or not HEX.fullmatch(c[k])
               for k in ("policy_sha256", "probe_sha256")):
            raise Refused("policy and probe content hashes required")

    def _open(self, path, flags, mode=0o600):
        return os.open(self.state / path, flags | os.O_NOFOLLOW, mode)

    def _write(self, name, value):
        target = self.state / name
        if target.is_symlink():
            raise Refused("symlinked controller state refused")
        temporary = name + ".tmp-" + secrets.token_hex(6)
        fd = self._open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
        try:
            with os.fdopen(fd, "w") as handle:
                json.dump(value, handle, sort_keys=True)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(self.state / temporary, target)
            directory = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        finally:
            (self.state / temporary).unlink(missing_ok=True)

    def _pause(self, reason):
        # This separate marker is checked even if the journal/audit is damaged.
        self._write("paused.json", {"reason": reason, "time": time.time()})

    def _audit(self, event, **values):
        try:
            path = self.state / "audit.jsonl"
            if path.exists() and path.stat().st_size >= 8 * 1024**2:
                raise OSError("audit capacity exhausted")
            fd = self._open("audit.jsonl", os.O_WRONLY | os.O_CREAT | os.O_APPEND)
            with os.fdopen(fd, "w") as handle:
                handle.write(json.dumps({"event": event, "time": time.time(), **values},
                                        sort_keys=True) + "\n")
                handle.flush()
                os.fsync(handle.fileno())
        except (OSError, ValueError) as exc:
            self._pause("audit_failure")
            raise Refused("audit could not be persisted; execution paused") from exc

    @contextmanager
    def _lock(self):
        fd = os.open(self.lock_path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        metadata = os.fstat(fd)
        if (not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.getuid()
                or metadata.st_mode & 0o077):
            os.close(fd)
            raise Refused("runtime lock must be owned, private and regular")
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise Refused("concurrency limit reached") from exc
            yield
        finally:
            os.close(fd)

    def _docker(self, *args, check=True):
        try:
            result = self.runner(["docker", "--host", self.config["docker_socket"], *args],
                                 text=True, capture_output=True, timeout=15, env=self.env)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise Refused("dedicated runtime command unavailable or timed out") from exc
        if check and result.returncode:
            raise Refused("dedicated runtime command failed: " + args[0])
        return result

    def _json(self, *args):
        try:
            return json.loads(self._docker(*args).stdout)
        except (ValueError, TypeError) as exc:
            raise Refused("invalid dedicated runtime response") from exc

    def _admit(self, descriptor=None):
        try:
            policy = admission.load_policy(root=self.bundle_root)
            supplied = descriptor if descriptor is not None else admission.reviewed_descriptor(policy)
            result = admission.admit(supplied, root=self.bundle_root)
        except (admission.AdmissionError, OSError, ValueError) as exc:
            raise Refused("fixed-probe admission refused") from exc
        if (result["workflow_sha256"] != self.config["probe_sha256"]
                or result["config_sha256"]["isolation-policy.json"] != self.config["policy_sha256"]):
            raise Refused("controller hashes differ from admitted physical artifacts")
        return result

    def _runtime_identity(self):
        if self.config_path.read_bytes() != self.config_bytes:
            raise Refused("controller configuration drift")
        info = self._json("info", "--format", "{{json .}}")
        if (info.get("ID") != self.config["daemon_id"]
                or info.get("DockerRootDir") != self.config["docker_data_root"]):
            raise Refused("runtime identity/data-root drift")
        if info.get("Containerd") != {
                "Address": "/run/luojia-b04/containerd.sock",
                "Namespaces": {"Containers": "luojia-b04", "Plugins": "luojia-b04-plugins"}}:
            raise Refused("private containerd address/namespace drift")
        return info

    def _preflight(self):
        info = self._runtime_identity()
        if not any("seccomp" in x for x in info.get("SecurityOptions", [])):
            raise Refused("runtime seccomp unavailable")
        images = self._json("image", "inspect", self.config["image_id"])
        if not isinstance(images, list) or len(images) != 1:
            raise Refused("immutable image not found")
        image = images[0]
        config = image.get("Config", {})
        labels = config.get("Labels") or {}
        if (image.get("Id") != self.config["image_id"]
                or labels.get("org.luojia.policy-sha256") != self.config["policy_sha256"]
                or labels.get("org.luojia.probe-sha256") != self.config["probe_sha256"]
                or config.get("User") != "65532:65532"
                or config.get("Entrypoint") != ["python3", "/opt/luojia/probe.py"]
                or config.get("Volumes") not in (None, {})):
            raise Refused("image/configuration digest drift")

    def _inventory(self):
        response = self._docker("ps", "-aq", "--filter", "label=org.luojia.task=T-B04",
                                "--filter", "label=org.luojia.owner=" + self.config["owner"])
        ids = response.stdout.split()
        if any(not re.fullmatch(r"[a-f0-9]{12,64}", item) for item in ids):
            raise Refused("invalid runtime inventory")
        return ids

    def _inspect(self, identifier):
        data = self._json("inspect", identifier)
        if not isinstance(data, list) or len(data) != 1:
            raise Refused("container inspect unavailable")
        return data[0]

    def _owned(self, data):
        labels = data.get("Config", {}).get("Labels") or {}
        environment = labels.get("org.luojia.environment", "")
        job = labels.get("org.luojia.job", "")
        if (labels.get("org.luojia.task") != "T-B04"
                or labels.get("org.luojia.owner") != self.config["owner"]
                or not ENVIRONMENT.fullmatch(environment) or not SAFE_ID.fullmatch(job)
                or data.get("Name") != "/" + self.prefix + environment):
            raise Refused("container ownership could not be proven")
        return {"environment_id": environment, "job_id": job,
                "name": self.prefix + environment}

    def _destroy(self, record):
        # Inventory first makes repeated destruction idempotent without treating
        # a daemon outage as the Docker 'No such container' success case.
        found = False
        for identifier in self._inventory():
            data = self._inspect(identifier)
            owned = self._owned(data)
            if owned["name"] == record["name"]:
                if owned != {key: record[key] for key in ("environment_id", "job_id", "name")}:
                    raise Refused("container ownership drift during cleanup")
                self._docker("rm", "-f", identifier)
                found = True
        for identifier in self._inventory():
            if self._owned(self._inspect(identifier))["name"] == record["name"]:
                raise Refused("container residue remains")
        self._audit("destroyed", environment_id=record["environment_id"], removed=found)
        return {"status": "clean", "container_removed": found, "residue": False}

    def _recover_locked(self):
        recovered = []
        try:
            self._runtime_identity()
            for identifier in self._inventory():
                record = self._owned(self._inspect(identifier))
                recovered.append({**record, "cleanup": self._destroy(record)})
            self._write("journal.json", {"phase": "idle", "recovered": recovered})
            self._audit("startup_recovered", containers=len(recovered))
            self._preflight()
            (self.state / "paused.json").unlink(missing_ok=True)
            return recovered
        except BaseException:
            self._pause("recovery_failed")
            raise

    def startup_recover(self):
        """Call at controller startup; also the explicit paused-state recovery."""
        with self._lock():
            return self._recover_locked()

    def pause_for_maintenance(self):
        """Fail closed, reclaim precisely owned residue, and keep execution paused.

        T-B06 calls this before the platform checkpoint.  ``startup_recover``
        remains the only resume path and repeats runtime/preflight/residue checks
        before removing the marker.
        """
        with self._lock():
            self._pause("tb06_consistent_backup")
            recovered = []
            try:
                self._runtime_identity()
                for identifier in self._inventory():
                    record = self._owned(self._inspect(identifier))
                    recovered.append({**record, "cleanup": self._destroy(record)})
                if self._inventory():
                    raise Refused("task-owned container residue remains")
                self._write("journal.json", {"phase": "maintenance_paused", "recovered": recovered})
                self._audit("maintenance_paused", containers_recovered=len(recovered))
                self._preflight()
                return {"status": "paused", "reason": "tb06_consistent_backup",
                        "containers_recovered": len(recovered), "residue": False}
            except BaseException:
                self._pause("tb06_maintenance_failed")
                raise

    def destroy(self, record):
        """Idempotent removal for a precisely owned record, under the job lock."""
        with self._lock():
            self._runtime_identity()
            try:
                return self._destroy(record)
            except BaseException:
                self._pause("cleanup_failed")
                raise

    def cancel(self):
        """Signal from a trusted controller thread/signal handler only."""
        self.cancel_event.set()

    def _create_args(self, record, marker, targets, mode, profile):
        p = PROFILES[profile]
        args = ["create", "--name", record["name"], "--pull=never", "--init",
                "--read-only", "--network=none", "--user=65532:65532", "--cap-drop=ALL",
                "--security-opt=no-new-privileges:true", "--security-opt=seccomp=builtin",
                "--pids-limit", str(p["pids"]), "--cpus", str(p["cpus"]),
                "--memory", str(p["memory_bytes"]), "--memory-swap", str(p["memory_bytes"]),
                "--ulimit", "nofile={0}:{0}".format(p["nofile"]), "--ulimit", "core=0:0",
                "--restart=no", "--stop-timeout", "2", "--log-driver=json-file",
                "--log-opt", "max-size=256k", "--log-opt", "max-file=1"]
        for target, size in (("/job", p["job_tmpfs_bytes"]), ("/tmp", p["tmp_tmpfs_bytes"])):
            args += ["--tmpfs", target + ":rw,noexec,nosuid,nodev,uid=65532,gid=65532,mode=0700,size=" + str(size)]
        for key, value in (("task", "T-B04"), ("owner", self.config["owner"]),
                           ("environment", record["environment_id"]), ("job", record["job_id"])):
            args += ["--label", "org.luojia." + key + "=" + value]
        args += ["--env", "TB04_MARKER=" + marker, "--env",
                 "TB04_DENY_TARGETS_JSON=" + json.dumps(targets, separators=(",", ":"))]
        if mode == "resource":
            expectations = {k: p[k] for k in ("cpus", "memory_bytes", "pids", "job_tmpfs_bytes")}
            args += ["--env", "TB04_LIMIT_EXPECTATIONS_JSON=" + json.dumps(expectations)]
        args += [self.config["image_id"]]
        if mode == "resource":
            args += ["resource"]
        elif mode == "sleep":
            args += ["sleep", str(p["wall_seconds"] + 30)]
        return args

    def _ready(self, record, profile):
        data = self._inspect(record["name"])
        if self._owned(data) != {k: record[k] for k in ("environment_id", "job_id", "name")}:
            raise Refused("created container identity drift")
        hc, cfg, p = data.get("HostConfig", {}), data.get("Config", {}), PROFILES[profile]
        security = set(hc.get("SecurityOpt") or [])
        if ("seccomp=builtin" not in security
                or not security.intersection({"no-new-privileges", "no-new-privileges:true"})
                or any("unconfined" in option for option in security)):
            raise Refused("created container seccomp/security configuration drift")
        tmpfs = hc.get("Tmpfs") or {}
        if set(tmpfs) != {"/job", "/tmp"}:
            raise Refused("created container ephemeral storage missing")
        for destination, size in (("/job", p["job_tmpfs_bytes"]), ("/tmp", p["tmp_tmpfs_bytes"])):
            expected = {"rw", "noexec", "nosuid", "nodev", "uid=65532", "gid=65532", "mode=0700", "size=" + str(size)}
            if not isinstance(tmpfs[destination], str) or set(tmpfs[destination].split(",")) != expected:
                raise Refused("created container ephemeral storage configuration drift")
        mounts = data.get("Mounts") or []
        if (not isinstance(mounts, list)
                or any(mount.get("Type") != "tmpfs" or mount.get("Destination") not in {"/job", "/tmp"}
                       or mount.get("RW") is not True for mount in mounts)):
            raise Refused("created container has a forbidden mount")
        if (cfg.get("Image") != self.config["image_id"] or cfg.get("User") != "65532:65532"
                or hc.get("ReadonlyRootfs") is not True or hc.get("Privileged") is not False
                or hc.get("NetworkMode") != "none" or hc.get("Binds") not in (None, [])
                or hc.get("Mounts") not in (None, []) or hc.get("VolumesFrom") not in (None, [])
                or cfg.get("Volumes") not in (None, {}) or hc.get("CapAdd") not in (None, [])
                or hc.get("Devices") not in (None, []) or hc.get("DeviceRequests") not in (None, [])
                or hc.get("PidMode") not in (None, "") or hc.get("IpcMode") == "host"
                or hc.get("Memory") != p["memory_bytes"]
                or hc.get("MemorySwap") != p["memory_bytes"]
                or hc.get("NanoCpus") != int(p["cpus"] * 1e9)
                or hc.get("PidsLimit") != p["pids"] or hc.get("CapDrop") != ["ALL"]
                or not any("no-new-privileges" in x for x in hc.get("SecurityOpt", []))):
            raise Refused("created container isolation/configuration drift")
        return data

    def _verify_success_report(self, logs, targets, mode, profile):
        try:
            report = admission._parse_json(logs)
            if not isinstance(report, dict):
                raise Refused("probe report must be a complete JSON object")
            if mode == "probe":
                required = {"version", "ok", "identity", "forbidden_paths_present",
                            "non_loopback_route_present", "denial_targets", "limits_observed",
                            "job_filesystem_bytes", "marker", "environment_key_names"}
                if not required <= set(report):
                    raise Refused("probe report material missing")
                observed = report["denial_targets"]
                if (not isinstance(observed, list) or len(observed) != 4
                        or any(not isinstance(item, dict) for item in observed)
                        or {item.get("name") for item in observed} != DENIAL_CLASSES):
                    raise Refused("probe report denial coverage is incomplete")
                if (type(report["job_filesystem_bytes"]) is not int
                        or report["job_filesystem_bytes"] <= 0
                        or not isinstance(report["environment_key_names"], list)
                        or not {"TB04_MARKER", "TB04_DENY_TARGETS_JSON"} <= set(report["environment_key_names"])):
                    raise Refused("probe report storage/environment evidence missing")
                report_verification.verify_probe_report(report, targets, PROFILES[profile])
            elif mode == "resource":
                if not {"version", "ok", "identity", "checks", "limits_observed"} <= set(report):
                    raise Refused("resource probe report material missing")
                report_verification.verify_resource_report(report, PROFILES[profile])
            else:
                raise Refused("fixed timeout probe exited without enforced timeout")
        except (ValueError, TypeError, KeyError, AttributeError, report_verification.Refused) as exc:
            raise Refused("successful exit lacked valid complete probe evidence") from exc
        return report

    def run_probe(self, job_id, marker, targets, mode="probe", profile="reviewed_probe", cancel_event=None, descriptor=None):
        """Run only the fixed reviewed probe, returning separate execution/cleanup states.

        The external admission gate always checks the real fixed bundle before
        Docker is contacted. No repository payload or executable workflow is accepted.
        """
        if (not isinstance(job_id, str) or not SAFE_ID.fullmatch(job_id)
                or not isinstance(marker, str) or not re.fullmatch(r"[A-Za-z0-9-]{8,128}", marker)):
            raise Refused("invalid job identity or marker")
        if (mode, profile) not in {("probe", "reviewed_probe"), ("resource", "limit_probe"),
                                  ("sleep", "timeout_probe")}:
            raise Refused("only fixed reviewed probe modes/profiles are executable")
        if not isinstance(targets, list) or len(targets) > 16:
            raise Refused("invalid probe target list")
        import ipaddress
        for target in targets:
            if (not isinstance(target, dict) or set(target) != {"name", "host", "port"}
                    or not SAFE_ID.fullmatch(target.get("name", ""))
                    or type(target.get("port")) is not int or not 1 <= target["port"] <= 65535):
                raise Refused("invalid probe target")
            try:
                ipaddress.ip_address(target["host"])
            except ValueError as exc:
                raise Refused("probe targets must be IP literals") from exc
        if mode == "probe" and (len(targets) != 4 or {item["name"] for item in targets} != DENIAL_CLASSES):
            raise Refused("fixed probe requires complete unique four-class denial coverage")
        if mode != "probe" and targets:
            raise Refused("resource and timeout probe targets must be empty")
        with self._lock():
            # cancel() applies to the active job only. A previous job's event
            # must not leak into this newly admitted environment.
            self.cancel_event.clear()
            if (self.state / "paused.json").exists():
                raise Refused("execution paused; explicit startup_recover required")
            admitted = self._admit(descriptor)
            self._preflight()
            if self._inventory():
                self._pause("startup_recovery_required")
                raise Refused("orphan containers require startup_recover")
            environment = secrets.token_hex(16)
            record = {"environment_id": environment, "job_id": job_id,
                      "name": self.prefix + environment, "phase": "creating",
                      "config_sha256": digest(self.config_bytes)}
            outcome = {"environment_id": environment, "job_id": job_id,
                       "execution": {"status": "failed"}, "cleanup": {"status": "unknown"},
                       "logs": "", "admission": admitted}
            self._write("journal.json", record)
            self._audit("creating", environment_id=environment, job_id=job_id)
            try:
                self._docker(*self._create_args(record, marker, targets, mode, profile))
                self._ready(record, profile)
                record["phase"] = "ready"
                self._write("journal.json", record)
                self._audit("ready", environment_id=environment)
                # Docker may start the process before its CLI response arrives;
                # include that response latency in the job's wall-clock budget.
                deadline = self.clock() + PROFILES[profile]["wall_seconds"]
                self._docker("start", record["name"])
                record["phase"] = "running"
                self._write("journal.json", record)
                self._audit("started", environment_id=environment)
                while True:
                    if self.cancel_event.is_set() or (cancel_event and cancel_event.is_set()):
                        outcome["execution"] = {"status": "cancelled"}
                        break
                    if self.clock() >= deadline:
                        outcome["execution"] = {"status": "timed_out"}
                        break
                    data = self._inspect(record["name"])
                    self._owned(data)
                    if self.clock() >= deadline:
                        outcome["execution"] = {"status": "timed_out"}
                        break
                    state = data.get("State", {})
                    if state.get("Running") is False:
                        code = state.get("ExitCode")
                        if type(code) is not int:
                            raise Refused("container exit status unavailable")
                        outcome["execution"] = {"status": "succeeded" if code == 0 else "failed", "exit_code": code}
                        break
                    self.sleeper(.1)
                # Stop before log collection for cancel/timeout: no user process
                # can keep writing while logs and cleanup evidence are collected.
                if outcome["execution"]["status"] in {"cancelled", "timed_out"}:
                    self._docker("stop", "--time", "1", record["name"])
                logs = self._docker("logs", "--tail", "1000", record["name"])
                if len(logs.stdout.encode()) + len(logs.stderr.encode()) > 512 * 1024:
                    raise Refused("probe logs exceeded bounded collection")
                outcome["logs"] = logs.stdout
                if outcome["execution"]["status"] == "succeeded":
                    outcome["report"] = self._verify_success_report(logs.stdout, targets, mode, profile)
                self._audit("execution_finished", environment_id=environment, **outcome["execution"])
            except (Refused, ValueError, OSError) as exc:
                outcome["execution"] = {"status": "failed", "reason": type(exc).__name__}
                self._audit("execution_failed", environment_id=environment, reason=type(exc).__name__)
            finally:
                try:
                    outcome["cleanup"] = self._destroy(record)
                    record["phase"] = "destroyed"
                    record["outcome"] = outcome
                    self._write("journal.json", record)
                except BaseException:
                    outcome["cleanup"] = {"status": "failed", "residue": "unknown"}
                    self._pause("cleanup_failed")
                    # The execution result is kept distinct from the final
                    # policy state; cleanup failure never becomes a success.
                    record["phase"] = "cleanup_failed"
                    record["outcome"] = outcome
                    self._write("journal.json", record)
                    raise Refused("cleanup failed; new execution paused")
            outcome["policy_status"] = ("pass" if outcome["execution"]["status"] == "succeeded"
                                        and outcome["cleanup"]["status"] == "clean" else "deny")
            return outcome


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("action", choices=["pause", "recover", "probe", "resource", "timeout"])
    parser.add_argument("--targets", type=Path)
    parser.add_argument("--descriptor", type=Path, help="explicit submitted admission descriptor")
    args = parser.parse_args()
    controller = Controller(args.config, args.state)
    if args.action == "pause":
        result = controller.pause_for_maintenance()
    elif args.action == "recover":
        result = controller.startup_recover()
    else:
        targets = json.loads(args.targets.read_text()) if args.targets else []
        mode, profile = {"probe": ("probe", "reviewed_probe"),
                         "resource": ("resource", "limit_probe"),
                         "timeout": ("sleep", "timeout_probe")}[args.action]
        result = controller.run_probe("fixed-" + secrets.token_hex(6), "probe-" + secrets.token_hex(6),
                                      targets, mode=mode, profile=profile,
                                      descriptor=json.loads(args.descriptor.read_text()) if args.descriptor else None)
    print(json.dumps(result, sort_keys=True))
    return 0 if args.action in {"pause", "recover"} or result["policy_status"] == "pass" else 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (Refused, OSError, ValueError) as error:
        print(json.dumps({"status": "refused", "reason": str(error)}))
        raise SystemExit(2)
