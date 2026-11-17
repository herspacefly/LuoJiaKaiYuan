"""Trustworthy subprocess doubles; these tests never contact a daemon."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import shutil
import hashlib
import tempfile
import threading
import unittest


SPEC = importlib.util.spec_from_file_location("b04_lifecycle", Path(__file__).resolve().parents[1] / "lifecycle.py")
lifecycle = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(lifecycle)
TARGETS = [
    {"name": "platform_database", "host": "10.0.0.1", "port": 5432},
    {"name": "platform_admin", "host": "10.0.0.1", "port": 3000},
    {"name": "instance_metadata", "host": "100.100.100.200", "port": 80},
    {"name": "non_allowlisted_network", "host": "198.51.100.1", "port": 80},
]
IMAGE = "sha256:" + "a" * 64
CONFIG = {"schema_version": 1, "owner": "luojia-b04-demo",
          "docker_socket": "unix:///run/luojia-b04/docker.sock", "docker_data_root": "/var/lib/luojia-b04",
          "daemon_id": "dedicated-runtime-identity", "image_id": IMAGE,
          "policy_sha256": hashlib.sha256((Path(__file__).resolve().parents[1] / "isolation-policy.json").read_bytes()).hexdigest(),
          "probe_sha256": hashlib.sha256((Path(__file__).resolve().parents[1] / "probe.py").read_bytes()).hexdigest()}


class DockerDouble:
    def __init__(self):
        self.containers = {}
        self.calls = []
        self.fail = set()
        self.running = False
        self.exit_code = 0
        self.image_mutator = lambda value: value
        self.info_mutator = lambda value: value
        self.ready_mutator = lambda value: value
        self.logs = None
        self.serial = 0

    def __call__(self, argv, **kwargs):
        self.calls.append((argv, kwargs))
        assert argv[:3] == ["docker", "--host", CONFIG["docker_socket"]]
        assert kwargs["env"].get("DOCKER_HOST") is None
        assert kwargs["env"].get("GITHUB_TOKEN") is None
        args = argv[3:]
        action = args[0]
        def result(data="", status=0):
            return subprocess.CompletedProcess(argv, status, data if isinstance(data, str) else json.dumps(data), "")
        if action in self.fail:
            return result("", 1)
        if action == "info":
            return result(self.info_mutator({"ID": CONFIG["daemon_id"],
                          "DockerRootDir": CONFIG["docker_data_root"],
                          "Containerd": {"Address": "/run/luojia-b04/containerd.sock",
                                         "Namespaces": {"Containers": "luojia-b04", "Plugins": "luojia-b04-plugins"}},
                          "SecurityOptions": ["name=seccomp,profile=builtin"]}))
        if action == "image":
            return result([self.image_mutator({"Id": IMAGE, "Config": {
                "User": "65532:65532", "Entrypoint": ["python3", "/opt/luojia/probe.py"],
                "Labels": {"org.luojia.policy-sha256": CONFIG["policy_sha256"],
                           "org.luojia.probe-sha256": CONFIG["probe_sha256"]}}})])
        if action == "ps":
            return result("\n".join(key for key, value in self.containers.items()
                if value["Config"]["Labels"].get("org.luojia.owner") == CONFIG["owner"]
                and value["Config"]["Labels"].get("org.luojia.task") == "T-B04"))
        if action == "create":
            self.serial += 1
            name = args[args.index("--name") + 1]
            labels = dict(arg.split("=", 1) for i, arg in enumerate(args) if i and args[i-1] == "--label")
            image_index = args.index(IMAGE)
            data = {"Id": str(self.serial).zfill(64), "Name": "/" + name,
                    "Config": {"Image": IMAGE, "User": "65532:65532", "Labels": labels},
                    "HostConfig": {"ReadonlyRootfs": True, "Privileged": False,
                                   "NetworkMode": "none", "Binds": None, "PidMode": "", "IpcMode": "private",
                                   "Memory": int(args[args.index("--memory")+1]),
                                   "MemorySwap": int(args[args.index("--memory-swap")+1]),
                                   "NanoCpus": int(float(args[args.index("--cpus")+1]) * 1e9),
                                   "PidsLimit": int(args[args.index("--pids-limit")+1]),
                                   "CapDrop": ["ALL"], "SecurityOpt": ["no-new-privileges", "seccomp=builtin"],
                                   "Tmpfs": dict(arg.split(":", 1) for i, arg in enumerate(args) if i and args[i-1] == "--tmpfs")},
                    "State": {"Running": False, "ExitCode": self.exit_code}}
            data["ProbeMode"] = args[image_index + 1:]
            data["ProbeTargets"] = json.loads(next(arg.split("=", 1)[1] for arg in args if arg.startswith("TB04_DENY_TARGETS_JSON=")))
            self.containers[data["Id"]] = self.ready_mutator(data)
            return result(data["Id"])
        if action == "inspect":
            match = [value for key, value in self.containers.items() if key == args[1] or value["Name"] == "/" + args[1]]
            return result(match)
        if action == "start":
            value = next(value for value in self.containers.values() if value["Name"] == "/" + args[1])
            value["State"] = {"Running": self.running, "ExitCode": self.exit_code}
            return result(args[1])
        if action == "stop":
            value = next(value for value in self.containers.values() if value["Name"] == "/" + args[-1])
            value["State"] = {"Running": False, "ExitCode": 143}
            return result(args[-1])
        if action == "logs":
            if self.logs is not None:
                return result(self.logs)
            data = next(value for value in self.containers.values() if value["Name"] == "/" + args[-1])
            profile = (lifecycle.PROFILES["limit_probe"] if data["ProbeMode"] == ["resource"]
                       else lifecycle.PROFILES["reviewed_probe"])
            limits = {"memory_v1": str(profile["memory_bytes"]), "pids_v1": str(profile["pids"]),
                      "cpu_quota_v1": str(int(profile["cpus"] * 100000)), "cpu_period_v1": "100000"}
            if data["ProbeMode"] == ["resource"]:
                return result({"version": "tb04-resource-probe-v1", "ok": True,
                    "identity": {"uid": 65532, "gid": 65532}, "limits_observed": limits,
                    "checks": {"cpu": {"enforced": True, "expected_cpus": profile["cpus"]},
                               "memory": {"enforced": True, "expected_bytes": profile["memory_bytes"]},
                               "disk": {"enforced": True, "expected_bytes": profile["job_tmpfs_bytes"], "file_removed": True},
                               "pids": {"enforced": True, "expected_pids": profile["pids"], "children_reaped": True}}})
            policy = json.loads((Path(__file__).resolve().parents[1] / "isolation-policy.json").read_text())
            return result({"version": "tb04-probe-v1", "ok": True,
                "identity": {"uid": 65532, "gid": 65532}, "non_loopback_route_present": False,
                "forbidden_paths_present": {path: False for path in policy["forbidden_job_paths"]},
                "denial_targets": [{"name": item["name"], "denied": True, "reason": "ENETUNREACH"} for item in data["ProbeTargets"]],
                "marker": {"existed_before": False, "written_and_read_back": True},
                "environment_key_names": ["PATH", "TB04_MARKER", "TB04_DENY_TARGETS_JSON"],
                "job_filesystem_bytes": profile["job_tmpfs_bytes"], "limits_observed": limits})
        if action == "rm":
            del self.containers[args[-1]]
            return result(args[-1])
        raise AssertionError(args)


class Clock:
    def __init__(self):
        self.now = 0
    def __call__(self):
        return self.now
    def sleep(self, seconds):
        self.now += seconds


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.bundle = self.root / "bundle"
        self.bundle.mkdir()
        runner_root = Path(__file__).resolve().parents[1]
        for name in ("probe.py", *lifecycle.admission.CONFIGURATIONS):
            shutil.copyfile(runner_root / name, self.bundle / name)
        policy = lifecycle.admission.seal_policy("1" * 40, self.bundle)
        (self.bundle / "admission-policy.json").write_text(json.dumps(policy))
        self.config = self.root / "controller.json"
        self.config.write_text(json.dumps(CONFIG))
        self.docker = DockerDouble()
        self.clock = Clock()
        self.c = lifecycle.Controller(self.config, self.root / "state", runner=self.docker,
                                      clock=self.clock, sleeper=self.clock.sleep, bundle_root=self.bundle, lock_path=self.root / "runtime.lock")

    def run_probe(self, **kwargs):
        targets = kwargs.pop("targets", [] if kwargs.get("mode") in {"resource", "sleep"} else TARGETS)
        return self.c.run_probe("fixed-test-1", "marker-12345678", targets, **kwargs)

    def record(self, container):
        return self.c._owned(container)

    def orphan(self):
        env = "d" * 32
        record = {"environment_id": env, "job_id": "fixed-test-1", "name": self.c.prefix + env}
        self.docker((["docker", "--host", CONFIG["docker_socket"]] +
                     self.c._create_args(record, "marker-12345678", [], "probe", "reviewed_probe")), env=self.c.env)
        return record

    def test_success_has_new_environment_and_zero_residue(self):
        first, second = self.run_probe(), self.run_probe()
        self.assertEqual(first["execution"]["status"], "succeeded")
        self.assertEqual(first["cleanup"]["status"], "clean")
        self.assertEqual(first["policy_status"], "pass")
        self.assertNotEqual(first["environment_id"], second["environment_id"])
        self.assertFalse(self.docker.containers)
        self.assertIn("destroyed", (self.c.state / "audit.jsonl").read_text())

    def test_create_failure_is_not_pass_and_cleanup_verified(self):
        self.docker.fail.add("create")
        outcome = self.run_probe()
        self.assertEqual(outcome["execution"]["status"], "failed")
        self.assertEqual(outcome["cleanup"]["status"], "clean")
        self.assertEqual(outcome["policy_status"], "deny")

    def test_start_failure_cleans_created_container(self):
        self.docker.fail.add("start")
        outcome = self.run_probe()
        self.assertEqual(outcome["policy_status"], "deny")
        self.assertTrue(outcome["cleanup"]["container_removed"])
        self.assertFalse(self.docker.containers)

    def test_failed_exit_remains_failed_when_cleanup_succeeds(self):
        self.docker.exit_code = 7
        outcome = self.run_probe()
        self.assertEqual(outcome["execution"], {"status": "failed", "exit_code": 7})
        self.assertEqual(outcome["cleanup"]["status"], "clean")
        self.assertEqual(outcome["policy_status"], "deny")

    def test_repeated_destroy_is_idempotent(self):
        record = self.orphan()
        self.assertTrue(self.c.destroy(record)["container_removed"])
        self.assertFalse(self.c.destroy(record)["container_removed"])

    def test_maintenance_pause_reclaims_residue_and_requires_explicit_recovery(self):
        self.orphan()
        result = self.c.pause_for_maintenance()
        self.assertEqual(result, {"status": "paused", "reason": "tb06_consistent_backup",
                                  "containers_recovered": 1, "residue": False})
        self.assertTrue((self.c.state / "paused.json").exists())
        self.assertFalse(self.docker.containers)
        with self.assertRaisesRegex(lifecycle.Refused, "execution paused"):
            self.run_probe()
        self.assertEqual(self.c.startup_recover(), [])
        self.assertFalse((self.c.state / "paused.json").exists())
        self.assertEqual(self.run_probe()["policy_status"], "pass")

    def test_timeout_stops_then_destroys_and_keeps_denied(self):
        self.docker.running = True
        outcome = self.run_probe(mode="sleep", profile="timeout_probe")
        self.assertEqual(outcome["execution"]["status"], "timed_out")
        self.assertEqual(outcome["cleanup"]["status"], "clean")
        actions = [call[0][3] for call in self.docker.calls]
        self.assertLess(actions.index("stop"), actions.index("logs"))
        self.assertEqual(outcome["policy_status"], "deny")
        self.assertFalse(self.docker.containers)

    def test_cancel_stops_then_destroys(self):
        event = threading.Event()
        event.set()
        self.docker.running = True
        outcome = self.run_probe(cancel_event=event)
        self.assertEqual(outcome["execution"]["status"], "cancelled")
        self.assertFalse(self.docker.containers)

    def test_cancel_method_applies_only_to_active_job(self):
        original_runner = self.c.runner
        calls = [0]
        def cancel_first_start(argv, **kwargs):
            result = original_runner(argv, **kwargs)
            if argv[3] == "start":
                calls[0] += 1
                if calls[0] == 1:
                    self.c.cancel()
            return result
        self.c.runner = cancel_first_start
        self.assertEqual(self.run_probe()["execution"]["status"], "cancelled")
        self.assertEqual(self.run_probe()["execution"]["status"], "succeeded")
        self.assertFalse(self.docker.containers)

    def test_cancel_before_new_job_does_not_cancel_future_job(self):
        self.c.cancel()
        self.assertEqual(self.run_probe()["execution"]["status"], "succeeded")

    def test_start_latency_counts_against_wall_deadline(self):
        original_runner = self.c.runner
        self.docker.running = True
        def slow_start(argv, **kwargs):
            result = original_runner(argv, **kwargs)
            if argv[3] == "start":
                self.clock.now += 6
            return result
        self.c.runner = slow_start
        outcome = self.run_probe(mode="sleep", profile="timeout_probe")
        self.assertEqual(outcome["execution"]["status"], "timed_out")
        self.assertEqual(self.clock.now, 6)
        self.assertFalse(self.docker.containers)

    def test_finished_after_start_latency_exceeds_deadline_is_denied(self):
        original_runner = self.c.runner
        def slow_start(argv, **kwargs):
            result = original_runner(argv, **kwargs)
            if argv[3] == "start":
                self.clock.now += 6
            return result
        self.c.runner = slow_start
        outcome = self.run_probe(mode="sleep", profile="timeout_probe")
        self.assertEqual(outcome["execution"]["status"], "timed_out")
        self.assertEqual(outcome["policy_status"], "deny")
        self.assertFalse(self.docker.containers)

    def test_logs_failure_never_passes(self):
        self.docker.fail.add("logs")
        outcome = self.run_probe()
        self.assertEqual(outcome["execution"]["status"], "failed")
        self.assertEqual(outcome["policy_status"], "deny")
        self.assertFalse(self.docker.containers)

    def test_oversized_logs_refused(self):
        self.docker.logs = "x" * (512 * 1024 + 1)
        self.assertEqual(self.run_probe()["policy_status"], "deny")

    def test_cleanup_failure_pauses_and_explicit_recovery_unpauses(self):
        self.docker.fail.add("rm")
        with self.assertRaisesRegex(lifecycle.Refused, "cleanup failed"):
            self.run_probe()
        self.assertTrue((self.c.state / "paused.json").exists())
        journal = json.loads((self.c.state / "journal.json").read_text())
        self.assertEqual(journal["outcome"]["execution"]["status"], "succeeded")
        self.assertEqual(journal["outcome"]["cleanup"]["status"], "failed")
        with self.assertRaisesRegex(lifecycle.Refused, "paused"):
            self.run_probe()
        self.docker.fail.clear()
        recovered = self.c.startup_recover()
        self.assertEqual(len(recovered), 1)
        self.assertFalse((self.c.state / "paused.json").exists())
        self.assertFalse(self.docker.containers)
        self.assertEqual(self.run_probe()["policy_status"], "pass")

    def test_restart_reclaims_owned_orphan_and_journal(self):
        self.orphan()
        restarted = lifecycle.Controller(self.config, self.c.state, runner=self.docker, bundle_root=self.bundle, lock_path=self.root / "runtime.lock")
        recovered = restarted.startup_recover()
        self.assertEqual(len(recovered), 1)
        self.assertFalse(self.docker.containers)
        self.assertEqual(json.loads((self.c.state / "journal.json").read_text())["phase"], "idle")

    def test_orphan_blocks_without_implicit_cleanup(self):
        self.orphan()
        with self.assertRaisesRegex(lifecycle.Refused, "startup_recover"):
            self.run_probe()
        self.assertTrue(self.docker.containers)
        self.assertTrue((self.c.state / "paused.json").exists())

    def test_wrong_owner_never_destroyed(self):
        self.orphan()
        unknown = copy.deepcopy(next(iter(self.docker.containers.values())))
        unknown["Id"] = "e" * 64
        unknown["Config"]["Labels"]["org.luojia.owner"] = "different-owner"
        self.docker.containers[unknown["Id"]] = unknown
        self.c.startup_recover()
        self.assertEqual(set(self.docker.containers), {unknown["Id"]})

    def test_wrong_name_but_owner_label_pauses_without_removal(self):
        self.orphan()
        next(iter(self.docker.containers.values()))["Name"] = "/do-not-delete"
        with self.assertRaisesRegex(lifecycle.Refused, "ownership"):
            self.c.startup_recover()
        self.assertTrue(self.docker.containers)
        self.assertTrue((self.c.state / "paused.json").exists())

    def test_image_hash_or_label_drift_refused_before_create(self):
        self.docker.image_mutator = lambda image: {**image, "Id": "sha256:" + "d" * 64}
        with self.assertRaisesRegex(lifecycle.Refused, "drift"):
            self.run_probe()
        self.assertNotIn("create", [call[0][3] for call in self.docker.calls])

    def test_config_file_drift_refused_before_runtime_call(self):
        self.config.write_text(json.dumps({**CONFIG, "owner": "changed"}))
        with self.assertRaisesRegex(lifecycle.Refused, "configuration drift"):
            self.run_probe()
        self.assertFalse(self.docker.calls)

    def test_platform_daemon_identity_refused(self):
        self.docker.info_mutator = lambda info: {**info, "DockerRootDir": "/var/lib/docker"}
        with self.assertRaisesRegex(lifecycle.Refused, "identity/data-root"):
            self.run_probe()

    def test_shared_containerd_refused_before_create(self):
        self.docker.info_mutator = lambda info: {**info, "Containerd": {
            "Address": "/run/containerd/containerd.sock",
            "Namespaces": {"Containers": "moby", "Plugins": "plugins.moby"}}}
        with self.assertRaisesRegex(lifecycle.Refused, "containerd"):
            self.run_probe()
        self.assertNotIn("create", [call[0][3] for call in self.docker.calls])

    def test_platform_socket_and_tcp_runtime_refused(self):
        for socket in ("unix:///var/run/docker.sock", "unix:///run/docker.sock", "tcp://localhost:2375"):
            self.config.write_text(json.dumps({**CONFIG, "docker_socket": socket}))
            with self.assertRaisesRegex(lifecycle.Refused, "socket"):
                lifecycle.Controller(self.config, self.root / "refused", runner=self.docker, bundle_root=self.bundle, lock_path=self.root / "runtime.lock")

    def test_readiness_drift_cleans_and_denies(self):
        def mutate(data):
            data["HostConfig"]["Privileged"] = True
            return data
        self.docker.ready_mutator = mutate
        outcome = self.run_probe()
        self.assertEqual(outcome["policy_status"], "deny")
        self.assertFalse(self.docker.containers)

    def test_concurrency_limit_is_shared_between_process_lock_users(self):
        with self.c._lock():
            with self.assertRaisesRegex(lifecycle.Refused, "concurrency"):
                self.run_probe()
        self.assertFalse(self.docker.calls)

    def test_environment_does_not_inherit_credentials_or_docker_overrides(self):
        saved = dict(os.environ)
        try:
            os.environ.update({"DOCKER_HOST": "tcp://wrong:2375", "GITHUB_TOKEN": "test-placeholder"})
            c = lifecycle.Controller(self.config, self.c.state, runner=self.docker, bundle_root=self.bundle, lock_path=self.root / "runtime.lock")
            self.assertNotIn("DOCKER_HOST", c.env)
            self.assertNotIn("GITHUB_TOKEN", c.env)
            self.assertEqual(c.run_probe("job-1", "marker-12345678", TARGETS)["policy_status"], "pass")
        finally:
            os.environ.clear()
            os.environ.update(saved)

    def test_fixed_modes_reject_shell_and_profile_weakening(self):
        for kwargs in ({"mode": "sh"}, {"profile": "planned_job"}, {"mode": "sleep"}):
            with self.assertRaises(lifecycle.Refused):
                self.run_probe(**kwargs)
        self.assertFalse(self.docker.calls)

    def test_resource_mode_uses_only_bounded_expectations_environment(self):
        self.run_probe(mode="resource", profile="limit_probe")
        create = next(call[0] for call in self.docker.calls if call[0][3] == "create")
        self.assertEqual(create[-1], "resource")
        self.assertTrue(any(value.startswith("TB04_LIMIT_EXPECTATIONS_JSON=") for value in create))
        for required in ("--read-only", "--network=none", "--cap-drop=ALL", "--pull=never"):
            self.assertIn(required, create)
        for forbidden in ("--volume", "--privileged", "--mount", "--network=host"):
            self.assertNotIn(forbidden, create)

    def test_targets_are_literals_with_bounded_ports(self):
        for target in ({"name": "metadata", "host": "unknown.example", "port": 80},
                       {"name": "metadata", "host": "127.0.0.1", "port": 0},
                       {"name": "metadata", "host": "127.0.0.1", "port": True}):
            with self.assertRaises(lifecycle.Refused):
                self.c.run_probe("job-1", "marker-12345678", [target])

    def test_audit_failure_prevents_start_and_persists_pause(self):
        (self.c.state / "audit.jsonl").symlink_to(self.root / "never-write")
        with self.assertRaisesRegex(lifecycle.Refused, "audit"):
            self.run_probe()
        self.assertFalse(self.docker.containers)
        self.assertTrue((self.c.state / "paused.json").exists())
        self.assertFalse((self.root / "never-write").exists())

    def test_symlink_state_directory_refused(self):
        link = self.root / "symlink-state"
        link.symlink_to(self.c.state, target_is_directory=True)
        with self.assertRaisesRegex(lifecycle.Refused, "private directory"):
            lifecycle.Controller(self.config, link, runner=self.docker, bundle_root=self.bundle, lock_path=self.root / "runtime.lock")

    def test_keyboard_interrupt_finally_cleans(self):
        original = self.c._inspect
        calls = [0]
        def interrupted(identifier):
            calls[0] += 1
            if calls[0] == 2:
                raise KeyboardInterrupt()
            return original(identifier)
        self.c._inspect = interrupted
        with self.assertRaises(KeyboardInterrupt):
            self.run_probe()
        self.assertFalse(self.docker.containers)


    def test_real_admission_refusal_contacts_no_runtime(self):
        (self.bundle / "probe.py").write_text("changed fixed workflow")
        with self.assertRaisesRegex(lifecycle.Refused, "admission refused"):
            self.run_probe()
        self.assertFalse(self.docker.calls)

    def test_explicit_unknown_descriptor_contacts_no_runtime(self):
        descriptor = lifecycle.admission.reviewed_descriptor(lifecycle.admission.load_policy(root=self.bundle))
        descriptor["source_commit"] = "2" * 40
        with self.assertRaisesRegex(lifecycle.Refused, "admission refused"):
            self.run_probe(descriptor=descriptor)
        self.assertFalse(self.docker.calls)

    def test_hashes_in_controller_must_match_admitted_bytes(self):
        self.config.write_text(json.dumps({**CONFIG, "policy_sha256": "b" * 64}))
        c = lifecycle.Controller(self.config, self.c.state, runner=self.docker, bundle_root=self.bundle, lock_path=self.root / "runtime.lock")
        with self.assertRaisesRegex(lifecycle.Refused, "physical artifacts"):
            c.run_probe("job-1", "marker-12345678", TARGETS)
        self.assertFalse(self.docker.calls)


    def test_readiness_rejects_bind_mount_before_start(self):
        def mutate(data):
            data["Mounts"] = [{"Type": "bind", "Source": "/var/lib/gitea", "Destination": "/host", "RW": False}]
            return data
        self.docker.ready_mutator = mutate
        self.assertEqual(self.run_probe()["policy_status"], "deny")
        self.assertNotIn("start", [call[0][3] for call in self.docker.calls])
        self.assertFalse(self.docker.containers)

    def test_readiness_requires_bounded_private_tmpfs_before_start(self):
        def mutate(data):
            data["HostConfig"]["Tmpfs"] = {}
            return data
        self.docker.ready_mutator = mutate
        self.assertEqual(self.run_probe()["policy_status"], "deny")
        self.assertNotIn("start", [call[0][3] for call in self.docker.calls])
        self.assertFalse(self.docker.containers)

    def test_readiness_rejects_unconfined_seccomp_before_start(self):
        def mutate(data):
            data["HostConfig"]["SecurityOpt"] = ["no-new-privileges", "seccomp=unconfined"]
            return data
        self.docker.ready_mutator = mutate
        self.assertEqual(self.run_probe()["policy_status"], "deny")
        self.assertNotIn("start", [call[0][3] for call in self.docker.calls])
        self.assertFalse(self.docker.containers)

    def test_image_volume_declaration_rejected_before_create(self):
        def mutate(image):
            image["Config"]["Volumes"] = {"/repository": {}}
            return image
        self.docker.image_mutator = mutate
        with self.assertRaisesRegex(lifecycle.Refused, "drift"):
            self.run_probe()
        self.assertNotIn("create", [call[0][3] for call in self.docker.calls])

    def test_tmpfs_size_ownership_execution_flag_drift_before_start(self):
        for original, changed in (("size=134217728", "size=999999999"),
                                  ("uid=65532", "uid=0"), ("noexec", "exec")):
            with self.subTest(change=changed):
                def mutate(data):
                    data["HostConfig"]["Tmpfs"]["/job"] = data["HostConfig"]["Tmpfs"]["/job"].replace(original, changed)
                    return data
                self.docker.ready_mutator = mutate
                self.docker.calls.clear()
                self.assertEqual(self.run_probe()["policy_status"], "deny")
                self.assertNotIn("start", [call[0][3] for call in self.docker.calls])
                self.assertFalse(self.docker.containers)


    def test_two_state_directories_share_single_runtime_lock(self):
        other = lifecycle.Controller(self.config, self.root / "other-state", runner=self.docker,
                                     bundle_root=self.bundle, lock_path=self.root / "runtime.lock")
        with self.c._lock():
            with self.assertRaisesRegex(lifecycle.Refused, "concurrency"):
                other.run_probe("other-job", "marker-12345678", TARGETS)
        self.assertFalse(self.docker.calls)

    def test_recovery_cleans_orphan_on_image_drift_but_keeps_pause(self):
        self.orphan()
        self.docker.image_mutator = lambda image: {**image, "Id": "sha256:" + "f" * 64}
        with self.assertRaisesRegex(lifecycle.Refused, "drift"):
            self.c.startup_recover()
        self.assertFalse(self.docker.containers)
        self.assertTrue((self.c.state / "paused.json").exists())


    def test_probe_requires_all_four_unique_denial_classes_before_docker(self):
        for targets in ([], TARGETS[:3], TARGETS + [TARGETS[0]], [TARGETS[0]] * 4):
            with self.subTest(targets=targets):
                with self.assertRaisesRegex(lifecycle.Refused, "coverage"):
                    self.run_probe(targets=targets)
                self.assertFalse(self.docker.calls)

    def test_non_network_modes_require_empty_targets_before_docker(self):
        for mode, profile in (("resource", "limit_probe"), ("sleep", "timeout_probe")):
            with self.assertRaisesRegex(lifecycle.Refused, "targets"):
                self.run_probe(mode=mode, profile=profile, targets=TARGETS)
        self.assertFalse(self.docker.calls)

    def test_exit_zero_with_missing_invalid_or_incomplete_logs_is_denied(self):
        for logs in ("", "not-json", "null", "[]", "{}", '{"ok":true}', '{"ok":true,"ok":false}'):
            with self.subTest(logs=logs):
                self.docker.logs = logs
                outcome = self.run_probe()
                self.assertEqual(outcome["execution"]["status"], "failed")
                self.assertEqual(outcome["policy_status"], "deny")
                self.assertFalse(self.docker.containers)

    def test_resource_exit_zero_without_complete_report_is_denied(self):
        self.docker.logs = '{"version":"tb04-resource-probe-v1","ok":true}'
        outcome = self.run_probe(mode="resource", profile="limit_probe")
        self.assertEqual(outcome["execution"]["status"], "failed")
        self.assertEqual(outcome["policy_status"], "deny")
        self.assertFalse(self.docker.containers)

    def test_sleep_exit_zero_without_timeout_is_denied(self):
        self.assertEqual(self.run_probe(mode="sleep", profile="timeout_probe")["policy_status"], "deny")

    def test_runtime_outage_during_cleanup_does_not_mean_absent(self):
        record = self.orphan()
        self.docker.fail.add("ps")
        with self.assertRaises(lifecycle.Refused):
            self.c.destroy(record)
        self.assertTrue(self.docker.containers)
        self.assertTrue((self.c.state / "paused.json").exists())


if __name__ == "__main__":
    unittest.main()
