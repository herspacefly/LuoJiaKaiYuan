"""B05 adapter tests using B04's explicit subprocess double; no Docker calls."""
import copy
import errno
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import threading
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


samples = load("sample_adapter_under_test", ROOT / "actions_samples.py")
support = load("sample_b04_test_support", ROOT / "tests/test_lifecycle.py")


def successful_report(mode="success"):
    return {
        "version": samples.VERSION, "mode": mode, "ok": mode != "failure",
        "identity": {"uid": 65532, "gid": 65532},
        "marker": {"existed_before": False, "written_and_read_back": True},
        "forbidden_environment_present": [],
        "forbidden_paths_present": {path: False for path in samples.FORBIDDEN_PATHS},
    }


class SampleLogValidationTests(unittest.TestCase):
    def test_non_root_inaccessible_parent_is_absent_in_visibility_report(self):
        # Python 3.12 Path.exists() raises for /root/.ssh under UID65532.
        for code in (errno.EACCES, errno.EPERM, errno.ENOENT, errno.ENOTDIR):
            with self.subTest(errno=code), mock.patch.object(samples.Path, "lstat", side_effect=OSError(code, "synthetic")):
                self.assertFalse(samples.path_visible_to_job("/root/.ssh"))

    def test_visible_paths_and_broken_links_are_detected_and_io_errors_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "socket-canary"
            path.write_text("synthetic")
            self.assertTrue(samples.path_visible_to_job(path))
            path.unlink()
            path.symlink_to("missing-target")
            self.assertTrue(samples.path_visible_to_job(path))
        with mock.patch.object(samples.Path, "lstat", side_effect=OSError(errno.EIO, "synthetic")):
            with self.assertRaises(OSError):
                samples.path_visible_to_job("/root/.ssh")

    def test_all_fixed_modes_require_and_accept_complete_isolation_evidence(self):
        for mode in ("success", "failure", "sleep"):
            with self.subTest(mode=mode):
                report = successful_report(mode)
                self.assertEqual(samples.validate_sample_log(json.dumps(report), mode), report)
                self.assertEqual(samples.validate_sample_log(json.dumps(report).encode(), mode), report)

    def test_expected_failure_or_timeout_cannot_mask_any_isolation_failure(self):
        changes = {
            "version": lambda report: report.update({"version": "unreviewed"}),
            "mode": lambda report: report.update({"mode": "other"}),
            "arithmetic": lambda report: report.update({"ok": not report["ok"]}),
            "numeric_ok": lambda report: report.update({"ok": int(report["ok"])}),
            "uid": lambda report: report["identity"].update({"uid": 0}),
            "gid": lambda report: report["identity"].update({"gid": 0}),
            "float_uid": lambda report: report["identity"].update({"uid": 65532.0}),
            "identity_extra": lambda report: report["identity"].update({"host": "unexpected"}),
            "old_marker": lambda report: report["marker"].update({"existed_before": True}),
            "marker_unwritable": lambda report: report["marker"].update({"written_and_read_back": False}),
            "numeric_marker": lambda report: report["marker"].update({"existed_before": 0}),
            "missing_marker": lambda report: report["marker"].pop("written_and_read_back"),
            "credential": lambda report: report.update({"forbidden_environment_present": ["GITEA_TOKEN"]}),
            "env_wrong_type": lambda report: report.update({"forbidden_environment_present": {}}),
            "host_socket": lambda report: report["forbidden_paths_present"].update({samples.FORBIDDEN_PATHS[0]: True}),
            "missing_path": lambda report: report["forbidden_paths_present"].pop(samples.FORBIDDEN_PATHS[0]),
            "numeric_path": lambda report: report["forbidden_paths_present"].update({samples.FORBIDDEN_PATHS[0]: 0}),
            "extra_path": lambda report: report["forbidden_paths_present"].update({"/unexpected": False}),
            "missing_field": lambda report: report.pop("identity"),
            "extra_field": lambda report: report.update({"extra": "unexpected"}),
        }
        for mode in ("success", "failure", "sleep"):
            for name, mutate in changes.items():
                with self.subTest(mode=mode, mutation=name):
                    report = successful_report(mode)
                    mutate(report)
                    with self.assertRaises(samples.Refused):
                        samples.validate_sample_log(json.dumps(report), mode)

    def test_missing_truncated_oversized_duplicate_or_wrong_mode_logs_are_refused(self):
        for mode in ("success", "failure", "sleep"):
            report = json.dumps(successful_report(mode))
            variants = (None, "", "{}", report[:-1], report + report, "x" * 16385,
                        report.replace('"identity":', '"identity": {}, "identity":', 1))
            for logs in variants:
                with self.subTest(mode=mode, logs_type=type(logs).__name__), self.assertRaises(samples.Refused):
                    samples.validate_sample_log(logs, mode)
        with self.assertRaises(samples.Refused):
            samples.validate_sample_log(json.dumps(successful_report()), "arbitrary")


class ActionsSamplesTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.bundle = self.root / "bundle"
        self.bundle.mkdir()
        for name in ("actions_samples.py", "isolation-policy.json"):
            shutil.copyfile(ROOT / name, self.bundle / name)
        self.config = copy.deepcopy(support.CONFIG)
        self.config["probe_sha256"] = hashlib.sha256((self.bundle / "actions_samples.py").read_bytes()).hexdigest()
        self.config_path = self.root / "controller.json"
        self.config_path.write_text(json.dumps(self.config))
        self.docker = support.DockerDouble()
        self.docker.logs = json.dumps(successful_report())
        def image(value):
            value["Config"]["Labels"]["org.luojia.probe-sha256"] = self.config["probe_sha256"]
            return value
        self.docker.image_mutator = image
        self.clock = support.Clock()
        self.bindings = []
        self.binding = {"task_id": 7, "head_sha": "1" * 40}
        self.gate_result = {"admitted": True, "head_sha": "1" * 40}
        self.controller = samples.ActionsSampleController(
            self.config_path, self.root / "state", runner=self.docker,
            clock=self.clock, sleeper=self.clock.sleep, bundle_root=self.bundle,
            lock_path=self.root / "runtime.lock", admission_gate=self.gate,
        )

    def gate(self, binding, mode):
        self.bindings.append((copy.deepcopy(binding), mode))
        if binding != self.binding:
            raise ValueError("unreviewed task")
        return self.gate_result

    def run_sample(self, mode="success", **kwargs):
        return self.controller.run_sample("native-task-7", mode, self.binding, **kwargs)

    def test_success_creates_new_tmpfs_environment_and_reclaims_each(self):
        first = self.run_sample()
        second = self.run_sample()
        self.assertEqual(first["policy_status"], "pass")
        self.assertEqual(first["execution"], {"status": "succeeded", "exit_code": 0})
        self.assertEqual(first["cleanup"]["status"], "clean")
        self.assertNotEqual(first["environment_id"], second["environment_id"])
        self.assertEqual(self.bindings, [(self.binding, "success"), (self.binding, "success")])
        self.assertFalse(self.docker.containers)
        creates = [argv for argv, _ in self.docker.calls if argv[3] == "create"]
        self.assertEqual(len(creates), 2)
        for argv in creates:
            self.assertEqual(argv[argv.index(support.IMAGE) + 1:], ["--container", "success"])
            self.assertIn("--network=none", argv)
            self.assertIn("--cap-drop=ALL", argv)
            self.assertFalse(any("TOKEN=" in item for item in argv))
            self.assertIn("org.luojia.task=T-B04", argv)

    def test_intentional_failure_stays_failure_after_clean_destruction(self):
        self.docker.exit_code = 1
        self.docker.logs = '{"version":"tb05-fixed-sample-v1","mode":"failure","ok":false}'
        result = self.run_sample("failure")
        self.assertEqual(result["execution"], {"status": "failed", "exit_code": 1})
        self.assertEqual(result["cleanup"]["status"], "clean")
        self.assertEqual(result["policy_status"], "deny")
        self.assertFalse(self.docker.containers)

    def test_sleep_cannot_outlive_b04_wall_clock_budget(self):
        self.docker.running = True
        self.docker.logs = '{"version":"tb05-fixed-sample-v1","mode":"sleep","ok":true}'
        result = self.run_sample("sleep")
        self.assertEqual(result["execution"]["status"], "timed_out")
        self.assertEqual(result["cleanup"]["status"], "clean")
        self.assertLess(self.clock.now, 6)
        self.assertFalse(self.docker.containers)
        self.assertTrue(any(argv[3] == "stop" for argv, _ in self.docker.calls))

    def test_cancellation_stops_then_destroys(self):
        self.docker.running = True
        cancel = threading.Event()
        cancel.set()
        result = self.run_sample("sleep", cancel_event=cancel)
        self.assertEqual(result["execution"]["status"], "cancelled")
        self.assertEqual(result["cleanup"]["status"], "clean")
        actions = [argv[3] for argv, _ in self.docker.calls]
        self.assertLess(actions.index("stop"), actions.index("rm"))
        self.assertFalse(self.docker.containers)

    def test_unknown_mode_rejected_without_runtime_contact(self):
        for mode in ("sh -c id", "probe", "resource", "", None, True):
            with self.subTest(mode=mode), self.assertRaises(samples.Refused):
                self.controller.run_sample("task-7", mode, self.binding)
        self.assertFalse(self.docker.calls)

    def test_missing_binding_or_boolean_permission_is_rejected_before_docker(self):
        for binding in (None, {"admitted": True}, {}):
            with self.subTest(binding=binding), self.assertRaises(samples.Refused):
                self.controller.run_sample("task-7", "success", binding)
        self.gate_result = {"admitted": 1}
        with self.assertRaises(samples.Refused):
            self.run_sample()
        self.assertFalse(self.docker.calls)

    def test_source_drift_refused_before_docker(self):
        (self.bundle / "actions_samples.py").write_text("# changed sample\n")
        with self.assertRaises(samples.Refused):
            self.run_sample()
        self.assertFalse(self.docker.calls)

    def test_image_hash_drift_refused_before_container_creation(self):
        def image(value):
            value["Config"]["Labels"]["org.luojia.probe-sha256"] = "0" * 64
            return value
        self.docker.image_mutator = image
        with self.assertRaises(samples.Refused):
            self.run_sample()
        self.assertFalse(any(argv[3] == "create" for argv, _ in self.docker.calls))

    def test_cleanup_failure_preserves_success_and_pauses_new_work(self):
        self.docker.fail.add("rm")
        with self.assertRaisesRegex(samples.Refused, "cleanup failed"):
            self.run_sample()
        journal = json.loads((self.controller.state / "journal.json").read_text())
        self.assertEqual(journal["outcome"]["execution"]["status"], "succeeded")
        self.assertEqual(journal["outcome"]["cleanup"]["status"], "failed")
        self.assertTrue((self.controller.state / "paused.json").exists())
        calls = len(self.docker.calls)
        with self.assertRaisesRegex(samples.Refused, "paused"):
            self.run_sample()
        self.assertEqual(calls, len(self.docker.calls))

    def test_missing_or_false_isolation_evidence_cannot_pass(self):
        variants = [{}, {**successful_report(), "ok": False},
                    {**successful_report(), "forbidden_environment_present": ["GITEA_TOKEN"]},
                    {**successful_report(), "mode": "sleep"}]
        for report in variants:
            with self.subTest(report=report):
                self.docker.logs = json.dumps(report)
                result = self.run_sample()
                self.assertEqual(result["execution"]["status"], "failed")
                self.assertEqual(result["policy_status"], "deny")
                self.assertFalse(self.docker.containers)

    def test_false_zero_exit_from_failure_and_sleep_is_denied(self):
        for mode in ("failure", "sleep"):
            with self.subTest(mode=mode):
                result = self.run_sample(mode)
                self.assertEqual(result["execution"]["status"], "failed")
                self.assertEqual(result["policy_status"], "deny")

    def test_direct_probe_api_and_missing_gate_are_refused(self):
        with self.assertRaises(samples.Refused):
            self.controller.run_probe("task", "marker-12345", [])
        with self.assertRaises(samples.Refused):
            samples.ActionsSampleController(self.config_path, self.root / "other-state", admission_gate=None)

    def test_per_instance_concurrency_guard_cannot_change_active_mode(self):
        self.controller._sample_guard.acquire()
        try:
            with self.assertRaisesRegex(samples.Refused, "active call"):
                self.run_sample("failure")
            self.assertIsNone(self.controller._sample_mode)
            self.assertFalse(self.docker.calls)
        finally:
            self.controller._sample_guard.release()

    def test_b04_startup_recovery_removes_sample_orphan_by_same_labels(self):
        self.docker.fail.add("rm")
        with self.assertRaises(samples.Refused):
            self.run_sample()
        self.docker.fail.clear()
        recovered = self.controller.startup_recover()
        self.assertEqual(len(recovered), 1)
        self.assertEqual(recovered[0]["cleanup"]["status"], "clean")
        self.assertFalse(self.docker.containers)
        self.assertFalse((self.controller.state / "paused.json").exists())


if __name__ == "__main__":
    unittest.main()
