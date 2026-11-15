"""Authenticated-task gate and bridge protocol tests with synthetic inputs only."""
import copy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
SPEC = importlib.util.spec_from_file_location("tb05_demo_under_test", ROOT / "actions_demo.py")
demo = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(demo)


SECRET_SENTINEL = "synthetic-task-secret-never-export"
REPOSITORY = {
    "instance_url": "https://localhost:8443", "id": 73,
    "owner": "b05-reviewed", "name": "fixed-samples", "full_name": "b05-reviewed/fixed-samples",
}
LOCK = {"runner": "fixed-v6.0.0", "digest": "a" * 64}


def normalized_payload(mode="success", *, top_level=True):
    value = json.loads(demo.workflow(mode))
    value["jobs"]["sample"]["if"] = "always()"
    if not top_level:
        value = {"jobs": value["jobs"]}
    return json.dumps(value, indent=2).encode()


def fixture(event="push", mode="success", task_id=101):
    head = "1" * 40
    workflow_commit = "2" * 40
    candidate = {
        "head_sha": head, "event": event, "fixture_mode": mode,
        "workflow_sha256": demo.sha(demo.workflow(mode)),
        "runs_on": [demo.LABEL], "command": demo.bridge_command(mode),
    }
    policy = {
        "version": demo.policy_module.VERSION, "repository": copy.deepcopy(REPOSITORY),
        "lock_sha256": demo.policy_module.lock_sha256(LOCK), "candidates": [candidate],
    }
    originals = {(head, event): demo.workflow(mode)}
    workflow_commits = {(head, event): workflow_commit}
    repository_event = {"id": REPOSITORY["id"], "full_name": REPOSITORY["full_name"], "fork": False}
    event_payload = {"repository": repository_event}
    if event == "push":
        event_payload["after"] = head
    else:
        event_payload["pull_request"] = {
            "head": {"sha": head, "repo": copy.deepcopy(repository_event)},
            "base": {"sha": "3" * 40, "repo": copy.deepcopy(repository_event)},
        }
    task = {
        "id": task_id, "workflow_payload": normalized_payload(mode),
        "context": {
            "server_url": REPOSITORY["instance_url"] + "/", "repository_id": str(REPOSITORY["id"]),
            "repository": REPOSITORY["full_name"], "actor_id": "51", "run_attempt": "1",
            "job": "sample", "workflow": "reviewed.yaml", "event_name": event,
            "event": event_payload, "sha": head, "workflow_sha": workflow_commit,
            "run_id": "801", "token": SECRET_SENTINEL,
            "secret_source": {"other": SECRET_SENTINEL},
        },
    }
    return policy, originals, workflow_commits, task


def gate_for(event="push", mode="success", task_id=101):
    policy, originals, workflow_commits, task = fixture(event, mode, task_id)
    return demo.TaskGate(policy, originals, workflow_commits, LOCK, actor_id=51), task


class WorkflowPayloadTests(unittest.TestCase):
    def test_server_normalized_fixed_payloads_are_accepted(self):
        for mode in ("success", "failure", "sleep"):
            for top_level in (True, False):
                with self.subTest(mode=mode, top_level=top_level):
                    demo.validate_payload(normalized_payload(mode, top_level=top_level), mode)

    def test_raw_workflow_without_server_normalization_is_refused(self):
        with self.assertRaises(demo.Refused):
            demo.validate_payload(demo.workflow("success"), "success")

    def test_extra_executable_fields_are_refused(self):
        changes = {
            "second_run": lambda value: value["jobs"]["sample"]["steps"].append({"run": "id"}),
            "environment": lambda value: value["jobs"]["sample"].update({"env": {"PRIVILEGED": "1"}}),
            "container": lambda value: value["jobs"]["sample"].update({"container": "alpine"}),
            "uses": lambda value: value["jobs"]["sample"]["steps"][0].update({"uses": "example/action@main"}),
            "matrix": lambda value: value["jobs"]["sample"].update({"strategy": {"matrix": {"value": [1, 2]}}}),
            "expression": lambda value: value["jobs"]["sample"]["steps"][0].update({"run": "${{ github.event.command }}"}),
            "host_label": lambda value: value["jobs"]["sample"].update({"runs-on": "unreviewed:host"}),
            "extra_job": lambda value: value["jobs"].update({"other": copy.deepcopy(value["jobs"]["sample"])}),
            "top_env": lambda value: value.update({"env": {"UNSAFE": "1"}}),
            "shell": lambda value: value["jobs"]["sample"]["steps"][0].update({"shell": "bash"}),
            "condition": lambda value: value["jobs"]["sample"].update({"if": "success()"}),
            "trigger": lambda value: value.update({"on": ["pull_request_target"]}),
        }
        for name, mutate in changes.items():
            with self.subTest(change=name):
                value = json.loads(normalized_payload())
                mutate(value)
                with self.assertRaises(demo.Refused):
                    demo.validate_payload(json.dumps(value).encode(), "success")

    def test_duplicate_keys_anchors_and_aliases_are_refused(self):
        valid = normalized_payload()
        payloads = [
            valid.replace(b'"jobs": {', b'"jobs": {}, "jobs": {', 1),
            valid.replace(b'"run": ', b'"run": "id", "run": ', 1),
            b'name: &shared value\non: *shared\njobs: {}\n',
            b'jobs: &shared {}\n',
            b'jobs: *unknown\n',
        ]
        for payload in payloads:
            with self.subTest(payload=payload[:80]), self.assertRaises(demo.Refused):
                demo.validate_payload(payload, "success")

    def test_wrong_types_size_and_complexity_are_refused(self):
        for payload in (None, "text", b"x" * 16385, b"\n" * 128, b"[]", b"null", b"\xff"):
            with self.subTest(payload_type=type(payload).__name__), self.assertRaises(demo.Refused):
                demo.validate_payload(payload, "success")


class TaskGateTests(unittest.TestCase):
    def test_push_and_same_repository_pr_bind_exact_commits_without_tokens(self):
        for event in ("push", "pull_request"):
            for mode in ("success", "failure", "sleep"):
                with self.subTest(event=event, mode=mode):
                    gate, task = gate_for(event, mode)
                    binding = gate(task)
                    self.assertEqual(binding["head_sha"], task["context"]["sha"])
                    self.assertEqual(binding["workflow_commit"], task["context"]["workflow_sha"])
                    self.assertEqual(binding["payload_sha256"], demo.sha(task["workflow_payload"]))
                    self.assertEqual(binding["workflow_sha256"], demo.sha(demo.workflow(mode)))
                    self.assertEqual(binding["repository"], REPOSITORY)
                    self.assertEqual(binding["task_id"], task["id"])
                    self.assertFalse(gate.cancel_events[task["id"]].is_set())
                    text = json.dumps(binding)
                    self.assertNotIn(SECRET_SENTINEL, text)
                    self.assertNotIn('"token"', text)
                    self.assertNotIn("secret_source", text)
                    core = {key: binding[key] for key in demo.policy_module.BINDING_FIELDS}
                    report = demo.policy_module.reduce_report(
                        core, {"status": "succeeded", "exit_code": 0}, {"status": "clean", "residue": False})
                    self.assertEqual(report["policy_status"], "pass")
                    self.assertNotIn(SECRET_SENTINEL, json.dumps(report))

    def test_identity_candidate_and_workflow_mutations_are_rejected_without_binding(self):
        mutations = {
            "instance": lambda task: task["context"].update({"server_url": "https://other.invalid"}),
            "repository_id": lambda task: task["context"].update({"repository_id": "74"}),
            "repository_name": lambda task: task["context"].update({"repository": "other/fixture"}),
            "actor": lambda task: task["context"].update({"actor_id": "52"}),
            "attempt": lambda task: task["context"].update({"run_attempt": "2"}),
            "job": lambda task: task["context"].update({"job": "other"}),
            "workflow_path": lambda task: task["context"].update({"workflow": "other.yaml"}),
            "head_sha": lambda task: task["context"].update({"sha": "4" * 40}),
            "workflow_commit": lambda task: task["context"].update({"workflow_sha": "5" * 40}),
            "payload": lambda task: task.update({"workflow_payload": normalized_payload("failure")}),
            "push_sha": lambda task: task["context"]["event"].update({"after": "6" * 40}),
            "event_repo": lambda task: task["context"]["event"]["repository"].update({"id": 74}),
            "event_full_name": lambda task: task["context"]["event"]["repository"].update({"full_name": "other/fixture"}),
            "fork": lambda task: task["context"]["event"]["repository"].update({"fork": True}),
            "missing_fork_provenance": lambda task: task["context"]["event"]["repository"].pop("fork"),
            "run_id": lambda task: task["context"].update({"run_id": "0"}),
        }
        for name, mutate in mutations.items():
            with self.subTest(change=name):
                gate, task = gate_for()
                mutate(task)
                with self.assertRaises(demo.Refused):
                    gate(task)
                self.assertEqual(gate.bindings, {})
                self.assertEqual(gate.cancel_events, {})

    def test_high_privilege_triggers_are_rejected_before_candidate_lookup(self):
        for event in ("pull_request_target", "workflow_run", "workflow_dispatch", "release", ""):
            with self.subTest(event=event):
                gate, task = gate_for()
                task["context"]["event_name"] = event
                with self.assertRaisesRegex(demo.Refused, "trigger"):
                    gate(task)
                self.assertFalse(gate.bindings)

    def test_external_pr_fork_and_pr_head_drift_are_rejected(self):
        mutations = {
            "head_fork": lambda pr: pr["head"]["repo"].update({"fork": True}),
            "base_fork": lambda pr: pr["base"]["repo"].update({"fork": True}),
            "external_head": lambda pr: pr["head"]["repo"].update({"id": 99}),
            "external_base": lambda pr: pr["base"]["repo"].update({"id": 99}),
            "head_drift": lambda pr: pr["head"].update({"sha": "8" * 40}),
        }
        for name, mutate in mutations.items():
            with self.subTest(change=name):
                gate, task = gate_for("pull_request")
                mutate(task["context"]["event"]["pull_request"])
                with self.assertRaises(demo.Refused):
                    gate(task)
                self.assertFalse(gate.bindings)

    def test_task_replay_is_rejected_and_original_binding_preserved(self):
        gate, task = gate_for()
        binding = copy.deepcopy(gate(task))
        with self.assertRaisesRegex(demo.Refused, "duplicate task"):
            gate(task)
        self.assertEqual(gate.bindings, {task["id"]: binding})
        self.assertEqual(len(gate.cancel_events), 1)

    def test_changed_tool_lock_and_original_workflow_are_rejected(self):
        policy, originals, workflow_commits, task = fixture()
        with self.assertRaisesRegex(demo.Refused, "tool lock drift"):
            demo.TaskGate(policy, originals, workflow_commits, {"runner": "changed"}, actor_id=51)
        originals[(task["context"]["sha"], "push")] += b"\n# drift\n"
        gate = demo.TaskGate(policy, originals, workflow_commits, LOCK, actor_id=51)
        with self.assertRaises(demo.policy_module.AdmissionError):
            gate(task)
        self.assertFalse(gate.bindings)

    def test_pull_only_workflow_accepts_only_reviewed_head_or_base_workflow_commits(self):
        for selection in ("head", "base", "unlisted"):
            with self.subTest(workflow_source=selection):
                policy, originals, workflow_commits, task = fixture("pull_request")
                key = (task["context"]["sha"], "pull_request")
                original = demo.workflow("success", pull_only=True)
                originals[key] = original
                policy["candidates"][0]["workflow_sha256"] = demo.sha(original)
                parsed = json.loads(original)
                parsed["jobs"]["sample"]["if"] = "always()"
                task["workflow_payload"] = json.dumps(parsed).encode()
                pr = task["context"]["event"]["pull_request"]
                allowed = [pr["head"]["sha"], pr["base"]["sha"]]
                workflow_commits[key] = allowed
                task["context"]["workflow_sha"] = (
                    pr[selection]["sha"] if selection != "unlisted" else "9" * 40)
                gate = demo.TaskGate(policy, originals, workflow_commits, LOCK, actor_id=51)
                if selection == "unlisted":
                    with self.assertRaisesRegex(demo.Refused, "workflow source commit drift"):
                        gate(task)
                    self.assertFalse(gate.bindings)
                else:
                    binding = gate(task)
                    self.assertEqual(binding["workflow_commit"], pr[selection]["sha"])
                    self.assertEqual(binding["workflow_sha256"], demo.sha(original))


class FakeController:
    def __init__(self, root, execution=None, cleanup=None, raise_after_journal=False):
        self.state = Path(root)
        self.calls = []
        self.execution = execution or {"status": "succeeded", "exit_code": 0}
        self.cleanup = cleanup or {"status": "clean", "residue": False}
        self.raise_after_journal = raise_after_journal

    def run_sample(self, job_id, mode, binding, cancel_event):
        self.calls.append((job_id, mode, binding, cancel_event))
        outcome = {"execution": self.execution, "cleanup": self.cleanup,
                   "environment_id": "c" * 32, "logs": "fixed harmless sample"}
        if self.raise_after_journal:
            (self.state / "journal.json").write_text(json.dumps({"job_id": job_id, "outcome": outcome}))
            raise RuntimeError("synthetic cleanup failure")
        return outcome


class BridgeProtocolTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.gate, self.task = gate_for()
        self.binding = self.gate(self.task)
        self.controller = FakeController(self.root)
        self.server = demo.BridgeServer(("127.0.0.1", 0), self.gate, self.controller, self.root)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        def stop():
            self.server.shutdown()
            self.server.server_close()
            self.thread.join(timeout=2)
        self.addCleanup(stop)

    def post(self, payload=None, *, path="/fixed", nonce=True):
        if payload is None:
            payload = {"sha": self.binding["head_sha"], "run_id": self.binding["run_id"], "mode": "success"}
        headers = {"Content-Type": "application/json"}
        if nonce is True:
            headers["X-Luojia-Bridge"] = self.server.nonce
        elif nonce is not None:
            headers["X-Luojia-Bridge"] = nonce
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.server.server_port}{path}", data=json.dumps(payload).encode(),
            headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=3) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            return error.code, json.load(error)

    def test_success_report_is_persisted_without_raw_context_and_replay_is_refused(self):
        status, report = self.post()
        self.assertEqual(status, 200)
        self.assertEqual(report["policy_status"], "pass")
        self.assertEqual(report["task_id"], self.task["id"])
        self.assertEqual(report["payload_sha256"], self.binding["payload_sha256"])
        self.assertEqual(len(self.controller.calls), 1)
        self.assertIs(self.controller.calls[0][3], self.gate.cancel_events[self.task["id"]])
        stored = self.root / f'task-{self.task["id"]}.json'
        self.assertEqual(json.loads(stored.read_text()), report)
        self.assertEqual(stored.stat().st_mode & 0o777, 0o600)
        self.assertNotIn(SECRET_SENTINEL, stored.read_text())
        self.assertNotIn('"token"', stored.read_text())
        self.assertNotIn(self.server.nonce, stored.read_text())
        status, report = self.post()
        self.assertEqual(status, 403)
        self.assertEqual(report, {"error": "bridge refused"})
        self.assertEqual(len(self.controller.calls), 1)

    def test_execution_failure_is_reported_with_clean_cleanup_and_policy_denial(self):
        self.controller.execution = {"status": "failed", "exit_code": 1}
        status, report = self.post()
        self.assertEqual(status, 200)
        self.assertEqual(report["execution"], {"status": "failed", "exit_code": 1})
        self.assertEqual(report["cleanup"]["status"], "clean")
        self.assertEqual(report["policy_status"], "deny")

    def test_cleanup_exception_preserves_execution_success_but_denies_policy(self):
        self.controller.cleanup = {"status": "failed", "residue": True}
        self.controller.raise_after_journal = True
        status, report = self.post()
        self.assertEqual(status, 200)
        self.assertEqual(report["execution"]["status"], "succeeded")
        self.assertEqual(report["cleanup"]["status"], "failed")
        self.assertEqual(report["policy_status"], "deny")

    def test_b04_unknown_residue_cleanup_fault_is_normalized_and_still_denied(self):
        self.controller.cleanup = {"status": "failed", "residue": "unknown"}
        self.controller.raise_after_journal = True
        status, report = self.post()
        self.assertEqual(status, 200)
        self.assertEqual(report["execution"], {"status": "succeeded", "exit_code": 0})
        self.assertEqual(report["cleanup"], {"status": "failed", "residue": None})
        self.assertEqual(report["policy_status"], "deny")

    def test_unadmitted_claims_and_extra_command_are_refused_without_calling_controller(self):
        payloads = [
            {"sha": "9" * 40, "run_id": "801", "mode": "success"},
            {"sha": self.binding["head_sha"], "run_id": "999", "mode": "success"},
            {"sha": self.binding["head_sha"], "run_id": "801", "mode": "failure"},
            {"sha": self.binding["head_sha"], "run_id": "801", "mode": "success", "run": "id"},
        ]
        for payload in payloads:
            with self.subTest(payload=payload):
                status, report = self.post(payload)
                self.assertEqual(status, 403)
                self.assertEqual(report, {"error": "bridge refused"})
        self.assertEqual(self.controller.calls, [])
        self.assertEqual(self.server.used, set())

    def test_unknown_endpoint_is_refused(self):
        status, report = self.post(path="/arbitrary")
        self.assertEqual(status, 403)
        self.assertEqual(report, {"error": "bridge refused"})
        self.assertFalse(self.controller.calls)

    def test_missing_or_wrong_bridge_nonce_cannot_consume_an_admitted_task(self):
        for nonce in (None, "", "wrong-synthetic-bridge-secret"):
            with self.subTest(nonce=nonce):
                status, report = self.post(nonce=nonce)
                self.assertEqual(status, 403)
                self.assertEqual(report, {"error": "bridge refused"})
                self.assertFalse(self.controller.calls)
                self.assertEqual(self.server.used, set())
        status, report = self.post()
        self.assertEqual(status, 200)
        self.assertEqual(report["policy_status"], "pass")

    def test_active_lifecycle_blocks_drain_until_evidence_is_persisted(self):
        started, release, drained = threading.Event(), threading.Event(), threading.Event()
        original = self.controller.run_sample
        responses, errors = [], []

        def delayed(*args, **kwargs):
            started.set()
            if not release.wait(2):
                raise RuntimeError("synthetic test controller was not released")
            return original(*args, **kwargs)

        def request():
            try:
                responses.append(self.post())
            except Exception as error:
                errors.append(error)

        def drain():
            try:
                self.server.wait_drained(timeout=2)
                drained.set()
            except Exception as error:
                errors.append(error)

        self.controller.run_sample = delayed
        client = threading.Thread(target=request)
        waiter = threading.Thread(target=drain)
        client.start()
        try:
            self.assertTrue(started.wait(1), "synthetic controller did not begin")
            with self.server.guard:
                self.assertEqual(self.server.active_calls, 1)
            with self.assertRaisesRegex(demo.Refused, "did not drain"):
                self.server.wait_drained(timeout=.03)
            waiter.start()
            self.assertFalse(drained.wait(.03), "drain returned while lifecycle was still active")
        finally:
            release.set()
            client.join(timeout=2)
            if waiter.ident is not None:
                waiter.join(timeout=2)
        self.assertFalse(errors)
        self.assertTrue(drained.is_set())
        self.assertEqual(responses[0][0], 200)
        self.assertEqual(responses[0][1]["policy_status"], "pass")
        stored = self.root / f'task-{self.task["id"]}.json'
        self.assertEqual(json.loads(stored.read_text()), responses[0][1])
        with self.server.guard:
            self.assertEqual(self.server.active_calls, 0)

    def test_closed_admission_rejects_authenticated_task_without_consuming_it(self):
        self.server.close_admission()
        self.server.wait_drained(timeout=.1)
        status, report = self.post()
        self.assertEqual(status, 403)
        self.assertEqual(report, {"error": "bridge refused"})
        self.assertFalse(self.controller.calls)
        self.assertEqual(self.server.used, set())
        self.assertEqual(self.server.reports, {})
        self.assertFalse((self.root / f'task-{self.task["id"]}.json').exists())
        with self.server.guard:
            self.assertEqual(self.server.active_calls, 0)


if __name__ == "__main__":
    unittest.main()
