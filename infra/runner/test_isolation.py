"""Trusted unit/protocol doubles only: no VM, guest load or network attempts."""
import copy
import errno
import hashlib
import json
from pathlib import Path
import socket
import tempfile
import subprocess
import unittest
from unittest.mock import patch

import guest_probe
import isolation as iso
import launch
import manage
import verify

HERE = Path(__file__).resolve().parent


def approved_node():
    node = json.loads((HERE / "node.example.json").read_text())
    node.update(node_machine_id_sha256="1" * 64, platform_machine_id_sha256="2" * 64,
                ownership_record="synthetic-owner-record", b02_source_commit="a" * 40,
                host_packages_sha256="4" * 64,
                image_signature_record="synthetic-signature-record", host_security_review_record="synthetic-host-review")
    node["review"] = {"status": "approved", "reviewer": "synthetic-independent-reviewer",
                      "record": "synthetic-review-record", "bundle_sha256": "3" * 64}
    node["packages"] = {package: "1.2.3-1ubuntu1" for package in iso.PACKAGES}
    node["denied_targets"][0]["address"] = "10.42.0.1"
    node["denied_targets"][1]["address"] = "10.43.0.1"
    node["denied_targets"][2]["address"] = "1.1.1.1"
    node["denied_targets"][4]["address"] = "2606:4700:4700::1111"
    return node


class InventoryTests(unittest.TestCase):
    def test_example_only_plan_not_execute(self):
        node = json.loads((HERE / "node.example.json").read_text())
        iso.validate(node)
        with self.assertRaises(iso.Refused):
            iso.validate(node, executable=True)

    def test_complete_synthetic_inventory(self):
        iso.validate(approved_node(), executable=True)

    def test_same_host_refused(self):
        node = approved_node()
        node["platform_machine_id_sha256"] = node["node_machine_id_sha256"]
        with self.assertRaisesRegex(iso.Refused, "platform node"):
            iso.validate(node, executable=True)

    def test_missing_review_signature_lock_or_ownership_refused(self):
        for field in ("ownership_record", "image_signature_record", "host_security_review_record", "b02_source_commit"):
            with self.subTest(field=field):
                node = approved_node()
                node[field] = None
                with self.assertRaises(iso.Refused):
                    iso.validate(node, executable=True)
        node = approved_node()
        node["review"]["status"] = "pending"
        with self.assertRaises(iso.Refused):
            iso.validate(node, executable=True)

    def test_malformed_unknown_and_documentation_targets_refused(self):
        for address in ("localhost", "127.0.0.1", "::", "192.0.2.10", "10.0.0.1;touch /tmp/x", "x\nY"):
            node = approved_node()
            node["denied_targets"][0]["address"] = address
            with self.subTest(address=address), self.assertRaises(iso.Refused):
                iso.validate(node, executable=True)
        node = approved_node()
        node["mounts"] = ["/var/run/docker.sock"]
        with self.assertRaises(iso.Refused):
            iso.validate(node)

    def test_coverage_and_port_bool_refused(self):
        for mutation in (lambda n: n["denied_targets"].pop(),
                         lambda n: n["denied_targets"][0].update(port=True),
                         lambda n: n["denied_targets"][1].update(name="database")):
            node = approved_node()
            mutation(node)
            with self.assertRaises(iso.Refused):
                iso.validate(node)

    def test_hash_changes_for_policy_and_source_and_not_own_review_hash(self):
        node = approved_node()
        original = iso.bundle_hash(HERE, node)
        node["review"]["bundle_sha256"] = "f" * 64
        self.assertEqual(original, iso.bundle_hash(HERE, node))
        node["denied_targets"][0]["port"] = 5433
        self.assertNotEqual(original, iso.bundle_hash(HERE, node))
        with tempfile.TemporaryDirectory() as tmp:
            for name in iso.BUNDLE:
                (Path(tmp) / name).write_bytes((HERE / name).read_bytes())
            first = iso.bundle_hash(Path(tmp), node)
            (Path(tmp) / "guest_probe.py").write_text("# changed probe\n")
            self.assertNotEqual(first, iso.bundle_hash(Path(tmp), node))

    def test_wrong_architecture_refused_before_any_command(self):
        node = approved_node()
        with patch.object(manage, "ROOT", HERE), patch.object(manage.platform, "machine", return_value="aarch64"), \
                patch.object(manage, "command") as command:
            node["review"]["bundle_sha256"] = iso.bundle_hash(HERE, node)
            with self.assertRaises(iso.Refused):
                manage.runtime_gate(node, root=HERE)
            command.assert_not_called()

    def test_missing_full_host_lock_refused(self):
        node = approved_node()
        node["host_packages_sha256"] = None
        with self.assertRaisesRegex(iso.Refused, "full host package lock"):
            iso.validate(node, executable=True)

    def test_installed_package_drift_refused(self):
        node = approved_node()
        node["node_machine_id_sha256"] = hashlib.sha256(b"synthetic-machine").hexdigest()
        node["review"]["bundle_sha256"] = iso.bundle_hash(HERE, node)
        original_read = Path.read_text

        def read(path, *args, **kwargs):
            if str(path) == "/etc/machine-id":
                return "synthetic-machine\n"
            if str(path) == "/proc/1/comm":
                return "systemd\n"
            return original_read(path, *args, **kwargs)

        with patch.object(manage, "ROOT", HERE), patch.object(manage.platform, "machine", return_value="x86_64"), \
                patch.object(Path, "read_text", read), patch.object(Path, "is_char_device", return_value=True), \
                patch.object(Path, "is_file", return_value=True), patch.object(manage, "command", return_value="wrong-version"):
            with self.assertRaisesRegex(iso.Refused, "package drift"):
                manage.runtime_gate(node, root=HERE)


class ImageGateDoubleTests(unittest.TestCase):
    def test_bad_signature_propagates_before_image_parser(self):
        with patch.object(manage, "trusted_file"), patch.object(manage, "command",
                side_effect=subprocess.CalledProcessError(1, "synthetic-gpgv")) as command:
            with self.assertRaises(subprocess.CalledProcessError):
                manage.verify_image_signature(root=HERE)
            self.assertEqual(command.call_count, 1)
            self.assertEqual(command.call_args.args[0][0], "gpgv")

    def test_signed_checksum_mismatch_refuses_before_qemu_parser(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "SHA256SUMS").write_text("f" * 64 + " *ubuntu-24.04-server-cloudimg-amd64.img\n")
            with patch.object(manage, "IMAGE", Path(tmp) / "base.img"), \
                    patch.object(manage, "trusted_file"), patch.object(manage, "command", return_value="") as command:
                with self.assertRaisesRegex(iso.Refused, "signed checksum"):
                    manage.verify_image_signature(root=HERE)
                self.assertEqual(command.call_count, 1)


class RenderingTests(unittest.TestCase):
    def test_no_arbitrary_mode_or_qemu_arguments(self):
        for mode in ("../baseline-a", "baseline-a;id", "repo-script", ""):
            with self.assertRaises(iso.Refused):
                iso.qemu_command(mode)
        for mode in iso.MODES:
            argv = iso.qemu_command(mode)
            self.assertEqual(argv[argv.index("-nic") + 1], "none")
            self.assertIn("q35,accel=kvm,usb=off,vmport=off,dump-guest-core=off,mem-merge=off", argv)
            self.assertFalse(any("virtfs" in item or "9p" in item or "socket" in item for item in argv))
            self.assertEqual(sum(item == "-drive" for item in argv), 3)
            self.assertIn("snapshot=on", " ".join(argv))

    def test_seed_has_only_trusted_probe_no_credentials_or_shell_interpolation(self):
        config = iso.cloud_config(approved_node(), "baseline-a", "# trusted synthetic probe", "a" * 32)
        doc = json.loads(config.split("\n", 1)[1])
        self.assertEqual(doc["runcmd"], [["/usr/bin/python3", "/root/b04-probe.py", "/root/b04.json"], ["/sbin/poweroff"]])
        self.assertFalse(doc["ssh_pwauth"])
        self.assertEqual(doc["users"], [])
        self.assertNotIn("repository", config)

    def test_unit_has_cleanup_resource_and_network_controls(self):
        unit = (HERE / "luojia-b04-probe@.service").read_text()
        for setting in ("DynamicUser=yes", "RemainAfterExit=yes", "CPUQuota=200%", "MemoryMax=4G", "MemorySwapMax=0",
                        "KillMode=control-group", "SendSIGKILL=yes", "RuntimeMaxSec=180",
                        "Restart=no", "PrivateNetwork=yes", "IPAddressDeny=any", "PrivateTmp=no",
                        "TemporaryFileSystem=/scratch:rw,nosuid,nodev,noexec,size=4G,mode=1777"):
            self.assertIn(setting, unit)
        self.assertNotIn("ExecStartPre=+", unit)
        self.assertNotIn("BindPaths=", unit)

    def test_standalone_launch_refuses_before_tools(self):
        with patch.dict("os.environ", {}, clear=True), patch.object(launch, "runtime_gate") as gate:
            with self.assertRaises(iso.Refused):
                launch.main("baseline-a")
            gate.assert_not_called()


class ProbeDoubleTests(unittest.TestCase):
    def test_connect_fail_closed_and_success_is_failure(self):
        target = {"name": "database", "address": "10.0.0.1", "port": 5432}
        for code in (errno.ENETUNREACH, errno.EHOSTUNREACH, errno.EACCES, errno.EPERM,
                     errno.ECONNREFUSED, errno.ETIMEDOUT, errno.EAFNOSUPPORT, None):
            with self.subTest(code=code):
                client = unittest.mock.MagicMock()
                client.__enter__.return_value.connect.side_effect = OSError(code, "synthetic refusal")
                result = guest_probe.connect_denied(target, lambda *args: client)
                self.assertEqual(result["passed"], code in (errno.ENETUNREACH, errno.EHOSTUNREACH,
                                                           errno.EACCES, errno.EPERM))
        client = unittest.mock.MagicMock()
        self.assertFalse(guest_probe.connect_denied(target, lambda *args: client)["passed"])

    def test_ipv6_family_is_used(self):
        factory = unittest.mock.MagicMock()
        guest_probe.connect_denied({"name": "ipv6", "address": "::1", "port": 443}, factory)
        factory.assert_called_once_with(socket.AF_INET6, socket.SOCK_STREAM)


class EvidenceDoubleTests(unittest.TestCase):
    def setUp(self):
        self.host = [{"mode": "cpu", "run_id": "a" * 32, "scratch_empty_before": True,
                      "scratch_cap_bytes": 4 * 1024**3,
                      "limits": {"cpu.max": "200000 100000", "memory.max": str(4 * 1024**3),
                                 "memory.swap.max": "0", "pids.max": "64"}}]
        self.guest = [{"mode": "cpu", "run_id": "a" * 32, "passed": True,
                       "checks": [{"name": "guest-vcpus", "passed": True, "count": 2},
                                  {"name": "cpu-load-completed", "passed": True}]}]
        self.final = {"MainPID": "0", "ActiveState": "inactive", "Result": "success", "ExecMainStatus": "0"}

    def assess(self, residual=False, stats=None):
        return verify.assess("cpu", self.host, self.guest, self.final, 30, residual,
                             stats if stats is not None else {"nr_throttled": "2"})

    def test_complete_synthetic_evidence_accepted(self):
        self.assertTrue(self.assess())

    def test_missing_failed_duplicate_or_misbound_probe_never_green(self):
        for mutation in (lambda g: g.clear(), lambda g: g.append(copy.deepcopy(g[0])),
                         lambda g: g[0].update(run_id="b" * 32), lambda g: g[0].update(passed=False),
                         lambda g: g[0]["checks"].pop(),
                         lambda g: g[0]["checks"][0].update(passed=False),
                         lambda g: g[0]["checks"][0].update(count=4),
                         lambda g: g[0]["checks"].append(copy.deepcopy(g[0]["checks"][0]))):
            original = copy.deepcopy(self.guest)
            mutation(self.guest)
            with self.assertRaises(iso.Refused):
                self.assess()
            self.guest = original

    def test_remaining_process_or_no_observed_cpu_throttle_fails(self):
        with self.assertRaises(iso.Refused):
            self.assess(residual=True)
        with self.assertRaises(iso.Refused):
            self.assess(stats={})
        self.final["MainPID"] = "123"
        with self.assertRaises(iso.Refused):
            self.assess()

    def test_weakened_effective_limits_refused(self):
        for key, value in (("cpu.max", "max 100000"), ("cpu.max", "300000 100000"),
                           ("memory.max", "max"), ("pids.max", "128"), ("memory.swap.max", "1")):
            original = self.host[0]["limits"][key]
            self.host[0]["limits"][key] = value
            with self.assertRaises((iso.Refused, ValueError)):
                self.assess()
            self.host[0]["limits"][key] = original

    def test_timeout_requires_real_timeout_result_and_duration(self):
        self.host[0]["mode"] = self.guest[0]["mode"] = "timeout"
        self.guest[0]["checks"] = [{"name": "timeout-armed", "passed": True}]
        self.final.update(ActiveState="failed", Result="timeout", ExecMainStatus="15")
        self.assertTrue(verify.assess("timeout", self.host, self.guest, self.final, 180, False, {}))
        for elapsed in (20, 206):
            with self.assertRaises(iso.Refused):
                verify.assess("timeout", self.host, self.guest, self.final, elapsed, False, {})
        self.final["Result"] = "success"
        with self.assertRaises(iso.Refused):
            verify.assess("timeout", self.host, self.guest, self.final, 180, False, {})

    def test_journal_requires_separate_exact_records(self):
        self.assertEqual(verify.records("old LJ_B04_GUEST {}", "LJ_B04_GUEST "), [])
        self.assertEqual(len(verify.records("LJ_B04_GUEST {}\nLJ_B04_GUEST {}", "LJ_B04_GUEST ")), 2)

    def test_running_or_garbage_collected_unit_is_not_success(self):
        for info in ({"ActiveState": "active", "SubState": "running", "Result": "success", "MainPID": "42", "InvocationID": "a"},
                     {"ActiveState": "inactive", "SubState": "dead", "Result": "success", "MainPID": "0", "InvocationID": ""}):
            with self.assertRaises(iso.Refused):
                verify.completion_state(info)
        terminal = {"ActiveState": "active", "SubState": "exited", "Result": "success", "MainPID": "0",
                    "ExecMainStatus": "0", "InvocationID": "new-invocation"}
        observed = verify.completion_state(terminal)
        terminal.update(InvocationID="", Result="unknown")
        self.assertEqual(observed["InvocationID"], "new-invocation")
        self.assertEqual(observed["Result"], "success")


if __name__ == "__main__":
    unittest.main()
