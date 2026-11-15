"""Trusted synthetic regression tests; no runner, platform or job is invoked."""

import copy
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock


SPEC = importlib.util.spec_from_file_location(
    "tb05_actions_policy_tests", Path(__file__).absolute().parents[1] / "actions_policy.py")
policy_module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(policy_module)


_DEFAULT = object()


class FixtureCase(unittest.TestCase):
    def setUp(self):
        self.payload = b"name: reviewed\non: push\njobs: {}\n"
        self.policy = {
            "version": policy_module.VERSION,
            "repository": {"instance_url": "https://localhost:8443", "id": 4,
                           "owner": "b05", "name": "fixture", "full_name": "b05/fixture"},
            "lock_sha256": "b" * 64,
            "candidates": [{"head_sha": "a" * 40, "event": "push", "fixture_mode": "success",
                            "workflow_sha256": policy_module.hash_bytes(self.payload),
                            "runs_on": ["luojia-b05-reviewed"], "command": "fixed-fixture success"}],
        }
        self.context = {"instance_url": "https://localhost:8443", "repository_id": 4,
                        "owner": "b05", "name": "fixture", "full_name": "b05/fixture",
                        "head_sha": "a" * 40, "event": "push", "fork": False,
                        "fixture_mode": "success", "runs_on": ["luojia-b05-reviewed"],
                        "command": "fixed-fixture success"}
        self.temp = tempfile.TemporaryDirectory(prefix="tb05-policy-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / "policy.json"
        self.path.write_text(json.dumps(self.policy))
        self.path.chmod(0o600)

    def admit(self, context=_DEFAULT, payload=_DEFAULT, policy=_DEFAULT):
        return policy_module.admit(self.context if context is _DEFAULT else context,
                                   self.payload if payload is _DEFAULT else payload,
                                   self.policy if policy is _DEFAULT else policy)

    def reject(self, context=_DEFAULT, payload=_DEFAULT, policy=_DEFAULT):
        with self.assertRaises(policy_module.AdmissionError):
            self.admit(context, payload, policy)


class PolicyTests(FixtureCase):
    def test_exact_candidate_hashes_raw_workflow_and_returns_independent_binding(self):
        bound = self.admit()
        self.assertEqual(bound["repository"], self.policy["repository"])
        self.assertEqual(bound["workflow_sha256"], policy_module.hash_bytes(self.payload))
        self.assertEqual(bound["policy_sha256"], policy_module.policy_sha256(self.policy))
        self.context["runs_on"].append("evil")
        self.policy["repository"]["id"] = 5
        self.assertEqual(bound["repository"]["id"], 4)
        self.assertEqual(bound["runs_on"], ["luojia-b05-reviewed"])

    def test_normalized_task_adapter_does_not_accept_arbitrary_rpc_fields(self):
        self.assertEqual(policy_module.admit_task(
            {"context": self.context, "workflow_payload": self.payload}, self.policy), self.admit())
        for task in ({"context": self.context},
                     {"context": self.context, "workflow_payload": self.payload, "token": "secret"}, []):
            with self.subTest(task=type(task).__name__), self.assertRaises(policy_module.AdmissionError):
                policy_module.admit_task(task, self.policy)

    def test_every_context_identity_component_must_match(self):
        changes = {"instance_url": "http://localhost:8443", "repository_id": 5,
                   "owner": "outsider", "name": "other", "full_name": "other/fixture",
                   "head_sha": "c" * 40, "event": "pull_request", "fixture_mode": "failure",
                   "runs_on": ["ubuntu-latest"], "command": "arbitrary command", "fork": True}
        for key, value in changes.items():
            with self.subTest(key=key):
                self.reject({**self.context, key: value})

    def test_missing_or_extra_context_fields_refuse(self):
        for key in self.context:
            changed = dict(self.context)
            changed.pop(key)
            with self.subTest(key=key):
                self.reject(changed)
        self.reject({**self.context, "job_token": "must-never-be-logged"})
        for value in ([], True, "context", None):
            self.reject(value)

    def test_boolean_integer_and_digest_types_are_strict(self):
        for value in (0, 1, "false", [], None):
            with self.subTest(fork=value):
                self.reject({**self.context, "fork": value})
        for value in (True, False, 0, -1, 4.0, "4", None):
            with self.subTest(repository_id=value):
                self.reject({**self.context, "repository_id": value})
        for value in (True, 4, "A" * 40, "a" * 39, [], None):
            with self.subTest(head_sha=value):
                self.reject({**self.context, "head_sha": value})

    def test_high_privilege_and_unknown_events_refuse_even_if_policy_is_changed(self):
        for event in ("pull_request_target", "workflow_run", "workflow_dispatch", "schedule", True, [], None):
            p = copy.deepcopy(self.policy)
            p["candidates"][0]["event"] = event
            with self.subTest(event=event):
                self.reject({**self.context, "event": event}, policy=p)

    def test_modes_are_fixed_and_reviewed_per_candidate(self):
        for mode in ("success", "failure", "sleep"):
            p = copy.deepcopy(self.policy)
            p["candidates"][0].update(fixture_mode=mode, command="fixed-fixture " + mode)
            with self.subTest(mode=mode):
                bound = self.admit({**self.context, "fixture_mode": mode,
                                    "command": "fixed-fixture " + mode}, policy=p)
                self.assertEqual(bound["fixture_mode"], mode)
        for mode in ("shell", "", True, []):
            p = copy.deepcopy(self.policy)
            p["candidates"][0]["fixture_mode"] = mode
            self.reject({**self.context, "fixture_mode": mode}, policy=p)

    def test_pull_request_must_be_an_explicit_reviewed_candidate(self):
        p = copy.deepcopy(self.policy)
        p["candidates"][0]["event"] = "pull_request"
        self.assertEqual(self.admit({**self.context, "event": "pull_request"}, policy=p)["event"],
                         "pull_request")
        self.reject({**self.context, "event": "pull_request", "fork": True}, policy=p)

    def test_workflow_bytes_are_not_normalized(self):
        for value in (self.payload + b"# changed\n", self.payload.replace(b"\n", b"\r\n"),
                      b"", "workflow", None, bytearray(self.payload), b"a" * (policy_module.MAX_WORKFLOW_BYTES + 1)):
            with self.subTest(kind=type(value).__name__):
                self.reject(payload=value)

    def test_policy_exact_schema_and_candidate_ambiguity_refuse(self):
        for key in self.policy:
            p = copy.deepcopy(self.policy)
            p.pop(key)
            with self.subTest(key=key):
                self.reject(policy=p)
        for target, key in ((self.policy, "token"), (self.policy["repository"], "url"),
                            (self.policy["candidates"][0], "env")):
            target[key] = "unreviewed"
            self.reject()
            target.pop(key)
        duplicate = copy.deepcopy(self.policy["candidates"][0])
        duplicate["fixture_mode"] = "failure"
        self.reject(policy={**self.policy, "candidates": self.policy["candidates"] + [duplicate]})
        self.reject(policy={**self.policy, "candidates": []})

    def test_policy_digest_version_and_label_validation(self):
        for key, value in (("version", "future"), ("lock_sha256", "F" * 64),
                           ("lock_sha256", True)):
            self.reject(policy={**self.policy, key: value})
        for labels in ("luojia", [], ["same", "same"], [True], ["host/unreviewed"], [["nested"]]):
            p = copy.deepcopy(self.policy)
            p["candidates"][0]["runs_on"] = labels
            self.reject(policy=p)

    def test_repository_full_name_and_origin_are_exact(self):
        for url in ("https://localhost:8443/", "https://user:secret@localhost:8443",
                    "https://localhost:8443?token=secret", "https://localhost:8443/#x",
                    "file:///tmp/platform", "https://localhost:999999", "https://local host:8443",
                    "https://localhost:", "https://local\\host:8443"):
            p = copy.deepcopy(self.policy)
            p["repository"]["instance_url"] = url
            with self.subTest(url=url):
                self.reject(policy=p)
        self.reject(policy={**self.policy, "repository": {**self.policy["repository"], "id": True}})

    def test_load_policy_and_lock_functions_are_deterministic(self):
        self.assertEqual(policy_module.load_policy(self.path), self.policy)
        self.assertEqual(policy_module.sha256_file(self.path),
                         policy_module.hash_bytes(self.path.read_bytes()))
        self.assertEqual(policy_module.lock_sha256({"runner": "v1", "image": "sha256:x"}),
                         policy_module.lock_sha256({"image": "sha256:x", "runner": "v1"}))
        self.assertNotEqual(policy_module.lock_sha256({"runner": "v1"}),
                            policy_module.lock_sha256({"runner": "v2"}))
        for value in ({}, [], {"nan": float("nan")}, {"x": object()}):
            with self.assertRaises(policy_module.AdmissionError):
                policy_module.lock_sha256(value)

    def test_policy_load_refuses_duplicate_keys_nonfinite_and_oversize(self):
        for raw in (b'{"version": "first", "version": "second"}', b'{"n": NaN}',
                    b'{"n": Infinity}', b'not json', b'\xff', b'x' * (policy_module.MAX_FILE_BYTES + 1)):
            self.path.write_bytes(raw)
            with self.subTest(prefix=raw[:20]), self.assertRaises(policy_module.AdmissionError):
                policy_module.load_policy(self.path)

    def test_policy_load_refuses_file_and_parent_symlinks_hardlinks_and_modes(self):
        link = self.root / "link.json"
        link.symlink_to(self.path)
        parent_link = self.root / "linked-parent"
        parent_link.symlink_to(self.root, target_is_directory=True)
        for path in (link, parent_link / self.path.name):
            with self.subTest(path=path.name), self.assertRaises(policy_module.AdmissionError):
                policy_module.load_policy(path)
        self.path.chmod(0o620)
        with self.assertRaises(policy_module.AdmissionError):
            policy_module.load_policy(self.path)
        self.path.chmod(0o600)
        os.link(self.path, self.root / "hardlink.json")
        with self.assertRaises(policy_module.AdmissionError):
            policy_module.load_policy(self.path)

    def test_policy_load_refuses_nonregular_file_without_blocking(self):
        fifo = self.root / "fifo"
        os.mkfifo(fifo, 0o600)
        with self.assertRaises(policy_module.AdmissionError):
            policy_module.load_policy(fifo)
        with self.assertRaises(policy_module.AdmissionError):
            policy_module.load_policy(self.root)

    def test_policy_load_refuses_unowned_file(self):
        original_fstat = os.fstat
        def alien_fstat(fd):
            observed = original_fstat(fd)
            values = list(observed)
            values[4] = os.getuid() + 10000
            return os.stat_result(values)
        with mock.patch.object(policy_module.os, "fstat", side_effect=alien_fstat):
            with self.assertRaises(policy_module.AdmissionError):
                policy_module.load_policy(self.path)

    def test_rejection_does_not_echo_credential_like_values(self):
        secret = "sensitive-secret-do-not-print"
        with self.assertRaises(policy_module.AdmissionError) as caught:
            self.admit({**self.context, "command": secret})
        self.assertNotIn(secret, str(caught.exception))


class ReportTests(FixtureCase):
    def setUp(self):
        super().setUp()
        self.binding = self.admit()
        self.execution = {"status": "succeeded", "exit_code": 0}
        self.cleanup = {"status": "clean", "residue": False, "container_removed": True}

    def test_execution_success_and_clean_are_required(self):
        report = policy_module.reduce_report(self.binding, self.execution, self.cleanup)
        self.assertEqual(report["policy_status"], "pass")
        self.assertEqual(report["trusted_luojia_ci"], "NOT_ISSUED")
        self.assertEqual(set(report["scanners"].values()), {"NOT_RUN"})
        self.assertEqual(report["ai"], "NOT_RUN")

    def test_failed_cleanup_preserves_execution_success_but_denies(self):
        report = policy_module.reduce_report(self.binding, self.execution,
                                             {"status": "failed", "residue": True})
        self.assertEqual(report["execution"]["status"], "succeeded")
        self.assertEqual(report["cleanup"]["status"], "failed")
        self.assertEqual(report["policy_status"], "deny")

    def test_queued_offline_cancel_timeout_and_missing_results_deny(self):
        for status in ("failed", "cancelled", "timed_out", "queued", "offline", "unknown"):
            with self.subTest(status=status):
                report = policy_module.reduce_report(self.binding, {"status": status}, self.cleanup)
                self.assertEqual(report["execution"]["status"], status)
                self.assertEqual(report["policy_status"], "deny")
        self.assertEqual(policy_module.reduce_report()["policy_status"], "deny")
        for execution in (None, {}, {"status": "succeeded"}, {"status": "succeeded", "exit_code": False},
                          {"status": "succeeded", "exit_code": 1}, "succeeded"):
            with self.subTest(execution=execution):
                self.assertEqual(policy_module.reduce_report(self.binding, execution, self.cleanup)
                                 ["policy_status"], "deny")
        for cleanup in (None, {}, {"status": "clean"}, {"status": "clean", "residue": 0},
                        {"status": "clean", "residue": True}, {"status": "unknown"}):
            with self.subTest(cleanup=cleanup):
                self.assertEqual(policy_module.reduce_report(self.binding, self.execution, cleanup)
                                 ["policy_status"], "deny")

    def test_invalid_binding_denies_and_raw_context_tokens_never_appear(self):
        secret = "SECRET-raw-RPC-context-token"
        for binding in (None, {}, {**self.binding, "job_token": secret},
                        {**self.binding, "fork": 0}, {**self.binding, "head_sha": "unknown"}):
            report = policy_module.reduce_report(binding, self.execution, self.cleanup)
            self.assertEqual(report["policy_status"], "deny")
            self.assertIsNone(report["binding"])
            self.assertNotIn(secret, json.dumps(report))
        for execution, cleanup in (({**self.execution, "logs": secret}, self.cleanup),
                                   (self.execution, {**self.cleanup, "error": secret})):
            report = policy_module.reduce_report(self.binding, execution, cleanup)
            self.assertEqual(report["policy_status"], "deny")
            self.assertNotIn(secret, json.dumps(report))


if __name__ == "__main__":
    unittest.main()
