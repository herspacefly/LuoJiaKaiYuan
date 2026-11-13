import argparse
from contextlib import redirect_stdout
import copy
import importlib.util
import io
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest import mock
import subprocess


RUNNER = Path(__file__).resolve().parents[1]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


manage = load_module("tb04_manage", RUNNER / "manage.py")
probe = load_module("tb04_probe", RUNNER / "probe.py")
preflight = load_module("tb04_node_preflight", RUNNER / "node_preflight.py")


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.policy = manage.load_json(RUNNER / "isolation-policy.json")

    def test_reviewed_policy_passes(self):
        self.assertEqual(manage.validate_policy(self.policy)["version"], "tb04-shared-demo-v2")

    def test_probe_image_grants_only_read_execute_to_runtime_user(self):
        dockerfile = (RUNNER / "Dockerfile.probe").read_text()
        self.assertIn(
            "COPY --chown=65532:65532 probe.py /opt/luojia/probe.py",
            dockerfile,
        )

        self.assertIn("RUN chmod 0555 /opt/luojia/probe.py", dockerfile)

    def test_network_weakening_is_refused(self):
        changed = copy.deepcopy(self.policy)
        changed["runtime"]["network"] = "bridge"
        with self.assertRaisesRegex(manage.Refused, "weakened"):
            manage.validate_policy(changed)

    def test_privileged_runtime_is_refused(self):
        changed = copy.deepcopy(self.policy)
        changed["runtime"]["privileged"] = True
        with self.assertRaisesRegex(manage.Refused, "weakened"):
            manage.validate_policy(changed)

    def test_host_mount_is_refused(self):
        changed = copy.deepcopy(self.policy)
        changed["runtime"]["host_mounts"] = ["/var/run/docker.sock"]
        with self.assertRaisesRegex(manage.Refused, "weakened"):
            manage.validate_policy(changed)

    def test_credential_environment_weakening_is_refused(self):
        changed = copy.deepcopy(self.policy)
        changed["forbidden_environment_keys"] = []
        with self.assertRaisesRegex(manage.Refused, "credential"):
            manage.validate_policy(changed)

    def test_missing_limit_profile_is_refused(self):
        changed = copy.deepcopy(self.policy)
        del changed["profiles"]["limit_probe"]
        with self.assertRaisesRegex(manage.Refused, "profiles"):
            manage.validate_policy(changed)

    def test_official_digest_is_required_for_runtime(self):
        lock = {
            "image": {
                "repository": "docker.io/library/python",
                "platform": "linux/amd64",
                "platform_digest": None,
            }
        }
        with self.assertRaisesRegex(manage.Refused, "unresolved"):
            manage.base_image_ref(lock)

    def test_wrong_registry_is_refused(self):
        lock = {
            "image": {
                "repository": "example.invalid/python",
                "platform": "linux/amd64",
                "platform_digest": "sha256:" + "a" * 64,
            }
        }
        with self.assertRaisesRegex(manage.Refused, "official"):
            manage.base_image_ref(lock)


class CommandTests(unittest.TestCase):
    def test_safe_command_has_mandatory_isolation(self):
        image_id = "sha256:" + "a" * 64
        name, command, timeout = manage.safe_run_command(
            image_id,
            "first-12345678",
            [{"name": "platform_database", "host": "10.0.0.1", "port": 5432}],
            name="luojia-tb04-123456789abc",
        )
        self.assertEqual(name, "luojia-tb04-123456789abc")
        self.assertEqual(timeout, 30)
        for required in (
            "--rm", "--read-only", "--network=none", "--cap-drop=ALL",
            "--security-opt=no-new-privileges:true", "--security-opt=seccomp=builtin",
            "--pull=never",
        ):
            self.assertIn(required, command)
        joined = " ".join(command)
        self.assertNotIn("--privileged", joined)
        self.assertNotIn("/var/run/docker.sock", joined)
        self.assertIn(
            "/job:rw,noexec,nosuid,nodev,uid=65532,gid=65532,mode=0700,size=134217728",
            command,
        )
        self.assertIn(
            "/tmp:rw,noexec,nosuid,nodev,uid=65532,gid=65532,mode=0700,size=33554432",
            command,
        )

    def test_resource_command_uses_reviewed_profile_and_mode(self):
        image_id = "sha256:" + "a" * 64
        expected = '{"cpus":0.5,"job_tmpfs_bytes":8388608,"memory_bytes":134217728,"pids":32}'
        _, command, timeout = manage.safe_run_command(
            image_id,
            "limits-12345678",
            [],
            profile_name="limit_probe",
            name="luojia-tb04-123456789abc",
            probe_args=["resource"],
            extra_environment={"TB04_LIMIT_EXPECTATIONS_JSON": expected},
        )
        self.assertEqual(timeout, 15)
        self.assertEqual(command[-1], "resource")
        self.assertIn("TB04_LIMIT_EXPECTATIONS_JSON=" + expected, command)
        self.assertIn("134217728", command)

    def test_unreviewed_probe_environment_is_refused(self):
        with self.assertRaisesRegex(manage.Refused, "unexpected probe environment"):
            manage.safe_run_command(
                "sha256:" + "a" * 64,
                "first-12345678",
                [],
                extra_environment={"GITEA_TOKEN": "not-a-real-token"},
            )

    def test_mutable_image_reference_is_refused(self):
        with self.assertRaisesRegex(manage.Refused, "immutable"):
            manage.safe_run_command("python:3.12-alpine", "first-12345678", [])

    def test_target_parser_accepts_reviewed_shape(self):
        self.assertEqual(
            manage.parse_target("platform_database,10.0.0.3,5432"),
            {"name": "platform_database", "host": "10.0.0.3", "port": 5432},
        )

    def test_target_parser_rejects_invalid_port(self):
        with self.assertRaises(argparse.ArgumentTypeError):
            manage.parse_target("platform_database,10.0.0.3,70000")

    def test_target_parser_rejects_dns_name(self):
        with self.assertRaises(argparse.ArgumentTypeError):
            manage.parse_target("platform_database,database.internal,5432")

    def test_timeout_path_still_removes_unique_container(self):
        cleanup = subprocess.CompletedProcess(["docker", "rm"], 0, "", "")
        with (
            mock.patch.object(manage, "read_image_id", return_value="sha256:" + "a" * 64),
            mock.patch.object(
                manage,
                "safe_run_command",
                return_value=("luojia-tb04-123456789abc", ["docker", "run"], 1),
            ),
            mock.patch.object(manage, "run", side_effect=[manage.Refused("timed out"), cleanup]) as runner,
        ):
            with self.assertRaisesRegex(manage.Refused, "timed out"):
                manage.run_probe([])
        self.assertEqual(runner.call_args_list[-1].args[0], ["docker", "rm", "-f", "luojia-tb04-123456789abc"])

    def test_control_plane_canary_must_be_reachable(self):
        target = [{"name": "platform_database", "host": "10.0.0.1", "port": 5432}]
        with mock.patch.object(manage.socket, "create_connection", side_effect=OSError(111, "refused")):
            with self.assertRaisesRegex(manage.Refused, "not reachable"):
                manage.control_plane_reachability(target)

    def test_local_canary_host_requires_private_non_loopback_ipv4(self):
        self.assertEqual(manage.validate_local_canary_host("10.0.0.8"), "10.0.0.8")
        for value in ("127.0.0.1", "1.1.1.1", "example.invalid", "::1"):
            with self.subTest(value=value):
                with self.assertRaises(argparse.ArgumentTypeError):
                    manage.validate_local_canary_host(value)

    def test_ephemeral_platform_canaries_are_closed(self):
        servers = []

        class FakeServer:
            def __init__(self, address, handler):
                self.address = address
                self.shutdown_called = False
                self.close_called = False
                servers.append(self)

            def serve_forever(self, poll_interval):
                return None

            def shutdown(self):
                self.shutdown_called = True

            def server_close(self):
                self.close_called = True

        targets = [
            {"name": "platform_database", "host": "10.0.0.8", "port": 15432},
            {"name": "platform_admin", "host": "10.0.0.8", "port": 13000},
        ]
        with mock.patch.object(manage, "_CanaryServer", FakeServer):
            with manage.ephemeral_platform_canaries("10.0.0.8", targets) as records:
                self.assertEqual(len(records), 2)
        self.assertEqual(len(servers), 2)
        self.assertTrue(all(server.shutdown_called and server.close_called for server in servers))

    def test_expected_wall_timeout_is_success_and_cleans_up(self):
        timeout = manage.CommandTimedOut("command timed out: docker")
        removed = subprocess.CompletedProcess(["docker", "rm"], 0, "", "")
        empty = subprocess.CompletedProcess(["docker", "ps"], 0, "", "")
        with (
            mock.patch.object(manage, "read_image_id", return_value="sha256:" + "a" * 64),
            mock.patch.object(
                manage,
                "safe_run_command",
                return_value=("luojia-tb04-123456789abc", ["docker", "run"], 5),
            ),
            mock.patch.object(manage, "run", side_effect=[timeout, removed, empty]),
        ):
            report = manage.run_timeout_probe()
        self.assertTrue(report["timed_out"])
        self.assertTrue(report["container_removed"])

    def test_complete_resource_report_passes(self):
        profile = manage.load_json(RUNNER / "isolation-policy.json")["profiles"]["limit_probe"]
        report = {
            "version": "tb04-resource-probe-v1",
            "ok": True,
            "identity": {"uid": 65532, "gid": 65532},
            "checks": {
                "cpu": {"enforced": True, "expected_cpus": profile["cpus"]},
                "disk": {
                    "enforced": True,
                    "expected_bytes": profile["job_tmpfs_bytes"],
                    "file_removed": True,
                },
                "pids": {
                    "enforced": True,
                    "expected_pids": profile["pids"],
                    "children_reaped": True,
                },
                "memory": {"enforced": True, "expected_bytes": profile["memory_bytes"]},
            },
            "limits_observed": {
                "memory_v1": str(profile["memory_bytes"]),
                "pids_v1": str(profile["pids"]),
                "cpu_quota_v1": "50000",
                "cpu_period_v1": "100000",
            },
        }
        manage.verify_resource_report(report, profile)

    def test_resource_report_without_actual_refusal_is_rejected(self):
        profile = manage.load_json(RUNNER / "isolation-policy.json")["profiles"]["limit_probe"]
        report = {
            "version": "tb04-resource-probe-v1",
            "ok": True,
            "identity": {"uid": 65532, "gid": 65532},
            "checks": {
                "cpu": {"enforced": False},
                "disk": {"enforced": True},
                "pids": {"enforced": True},
                "memory": {"enforced": True},
            },
        }
        with self.assertRaisesRegex(manage.Refused, "not enforced"):
            manage.verify_resource_report(report, profile)


class ProbeTests(unittest.TestCase):
    def test_permission_denied_forbidden_path_is_not_visible_to_job(self):
        path = mock.Mock()
        path.lstat.side_effect = PermissionError(13, "permission denied")
        self.assertFalse(probe.path_visible_to_job(path))

    def test_unexpected_forbidden_path_error_is_not_hidden(self):
        path = mock.Mock()
        path.lstat.side_effect = OSError(5, "input/output error")
        with self.assertRaises(OSError):
            probe.path_visible_to_job(path)

    def test_marker_reports_clean_then_residue(self):
        with tempfile.TemporaryDirectory() as directory:
            marker = Path(directory) / "marker"
            first = probe.marker_check("first-1234", marker)
            second = probe.marker_check("second-5678", marker)
        self.assertFalse(first["existed_before"])
        self.assertTrue(first["written_and_read_back"])
        self.assertTrue(second["existed_before"])

    def test_route_probe_detects_non_loopback_route(self):
        with tempfile.TemporaryDirectory() as directory:
            route = Path(directory) / "route"
            route.write_text(
                "Iface Destination Gateway Flags RefCnt Use Metric Mask MTU Window IRTT\n"
                "eth0 00000000 0100000A 0003 0 0 0 00000000 0 0 0\n"
            )
            self.assertTrue(probe.non_loopback_route_present(route))

    def test_denied_connection_is_evidence_not_successful_connect(self):
        with mock.patch.object(probe.socket, "create_connection", side_effect=OSError(101, "down")):
            result = probe.denied_connection({"name": "platform_admin", "host": "10.0.0.2", "port": 3000})
        self.assertTrue(result["denied"])
        self.assertEqual(result["name"], "platform_admin")

    def test_report_without_resource_limits_is_refused(self):
        policy = manage.load_json(RUNNER / "isolation-policy.json")
        report = {
            "version": "tb04-probe-v1",
            "ok": True,
            "identity": {"uid": 65532, "gid": 65532},
            "forbidden_paths_present": {path: False for path in policy["forbidden_job_paths"]},
            "non_loopback_route_present": False,
            "denial_targets": [{"name": "platform_database", "denied": True}],
            "limits_observed": {},
            "job_filesystem_bytes": 1024,
            "marker": {"existed_before": False, "written_and_read_back": True},
            "environment_key_names": ["PATH"],
        }
        with self.assertRaisesRegex(manage.Refused, "memory"):
            manage.verify_probe_report(
                report,
                [{"name": "platform_database", "host": "10.0.0.1", "port": 5432}],
                policy["profiles"]["reviewed_probe"],
            )

    def test_complete_v1_resource_report_passes(self):
        policy = manage.load_json(RUNNER / "isolation-policy.json")
        targets = [{"name": "platform_database", "host": "10.0.0.1", "port": 5432}]
        report = {
            "version": "tb04-probe-v1",
            "ok": True,
            "identity": {"uid": 65532, "gid": 65532},
            "forbidden_paths_present": {path: False for path in policy["forbidden_job_paths"]},
            "non_loopback_route_present": False,
            "denial_targets": [{"name": "platform_database", "denied": True}],
            "limits_observed": {
                "memory_v1": "268435456",
                "pids_v1": "64",
                "cpu_quota_v1": "50000",
                "cpu_period_v1": "100000",
            },
            "job_filesystem_bytes": 134217728,
            "marker": {"existed_before": False, "written_and_read_back": True},
            "environment_key_names": ["PATH", "TB04_MARKER"],
        }
        manage.verify_probe_report(report, targets, policy["profiles"]["reviewed_probe"])

    def test_resource_probe_requires_exact_expectations(self):
        with mock.patch.dict(probe.os.environ, {"TB04_LIMIT_EXPECTATIONS_JSON": '{}'}, clear=True):
            with redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit):
                    probe.load_limit_expectations()

    def test_memory_child_small_allocation_succeeds(self):
        self.assertEqual(probe.memory_child(1024 * 1024), 0)


class PreflightTests(unittest.TestCase):
    def test_listen_port_parser_handles_ipv4_and_ipv6(self):
        output = "LISTEN 0 128 0.0.0.0:22 0.0.0.0:*\nLISTEN 0 128 [::]:3000 [::]:*\n"
        self.assertEqual(preflight.listen_ports(output), [22, 3000])

    def test_platform_listener_blocks_dedicated_node(self):
        facts = {
            "system": "Linux",
            "effective_uid": 0,
            "cpu_count": 2,
            "memory_bytes": 4 * 1024**3,
            "disk_free_bytes": 20 * 1024**3,
            "docker_server": {"ok": True, "stdout": "{}"},
            "docker_security": {"ok": True, "stdout": '["name=seccomp"]'},
            "docker_containers": {"ok": True, "stdout": ""},
            "listen_ports": [22, 5432],
            "listen_probe_ok": True,
        }
        checks, ready = preflight.evaluate(facts)
        self.assertFalse(checks["no_platform_listener"])
        self.assertFalse(ready)

    def test_failed_listen_probe_blocks_node(self):
        facts = {
            "system": "Linux",
            "effective_uid": 0,
            "cpu_count": 2,
            "memory_bytes": 4 * 1024**3,
            "disk_free_bytes": 20 * 1024**3,
            "docker_server": {"ok": True, "stdout": "{}"},
            "docker_security": {"ok": True, "stdout": '["name=seccomp"]'},
            "docker_containers": {"ok": True, "stdout": ""},
            "listen_ports": [],
            "listen_probe_ok": False,
        }
        checks, ready = preflight.evaluate(facts)
        self.assertFalse(checks["listen_probe_available"])
        self.assertFalse(ready)


class HandoffStructureTests(unittest.TestCase):
    def test_handoff_required_fields_and_enums_match_checked_in_schema(self):
        root = RUNNER.parents[1]
        schema = json.loads((root / "docs/planning/ai-prompts/handoff.schema.json").read_text())
        handoff = json.loads((root / "docs/planning/ai-handoffs/T-B04/handoff.json").read_text())
        self.assertEqual(set(handoff), set(schema["required"]))
        for name in ("artifacts", "dependencies", "checks", "reviews", "blockers", "collaboration"):
            item_schema = schema["properties"][name]["items"]
            for item in handoff[name]:
                self.assertEqual(set(item), set(item_schema["required"]))
                for key, value in item.items():
                    field = item_schema["properties"][key]
                    if "enum" in field:
                        self.assertIn(value, field["enum"])
        for name in ("task_id", "base_commit"):
            pattern = schema["properties"][name]["pattern"]
            self.assertRegex(handoff[name], re.compile(pattern))
        for name in ("stage", "status", "pr_mode"):
            self.assertIn(handoff[name], schema["properties"][name]["enum"])


if __name__ == "__main__":
    unittest.main()
