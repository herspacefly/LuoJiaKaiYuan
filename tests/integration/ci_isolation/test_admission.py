"""D04 composition checks using trusted protobuf/HTTP/controller doubles.

The actual RPC decoder, task gate and bridge are joined here.  No Gitea,
Runner, Docker, repository checkout or uploaded code is executed.  Fixtures
and wire encoders come from B05's reviewed tests; they are data builders only.
"""

import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import threading
import unittest
import urllib.error
import urllib.request


ROOT = Path(__file__).resolve().parents[3]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


builders = load("d04_b05_gate_builders", ROOT / "infra/runner/tests/test_actions_demo.py")
wire = load("d04_b05_wire_builders", ROOT / "infra/runner/tests/test_actions_rpc.py")
demo = builders.demo
rpc = wire.rpc


def encode(task, extra=b""):
    encoded = (wire.integer(1, task["id"])
               + wire.blob(2, task["workflow_payload"])
               + wire.blob(3, wire.context(task["context"])) + extra)
    return wire.fetch(encoded)


def string_map(field, name, content):
    return wire.blob(field, wire.blob(1, name) + wire.blob(2, content))


class AdmissionCompositionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.servers = []
        self.addCleanup(self.close_servers)

    def close_servers(self):
        for server, thread in self.servers:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)
            self.assertFalse(thread.is_alive())

    def bridge(self, gate):
        controller = builders.FakeController(self.directory)
        server = demo.BridgeServer(("127.0.0.1", 0), gate, controller, self.directory)
        thread = threading.Thread(target=server.serve_forever,
                                  kwargs={"poll_interval": .01}, daemon=True)
        thread.start()
        self.servers.append((server, thread))
        return server, controller

    def post(self, server, task):
        request = urllib.request.Request(
            f"http://127.0.0.1:{server.server_port}/fixed",
            data=json.dumps({"sha": task["context"]["sha"],
                             "run_id": task["context"]["run_id"],
                             "mode": "success"}).encode(),
            headers={"Content-Type": "application/json", "X-Luojia-Bridge": server.nonce})
        try:
            response = urllib.request.urlopen(request, timeout=3)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            return response.status, json.load(response)

    def assert_refused_before_execution(self, gate, task, extra=b""):
        # A fixed bridge nonce alone cannot replace an admitted server binding.
        delivered = []
        with self.assertRaises(rpc.RPCRefused):
            delivered.append(rpc.filter_fetch_response(encode(task, extra), gate))
        self.assertEqual(delivered, [])
        self.assertEqual(gate.bindings, {})
        self.assertEqual(gate.cancel_events, {})
        server, controller = self.bridge(gate)
        self.assertEqual(self.post(server, task), (403, {"error": "bridge refused"}))
        self.assertEqual(controller.calls, [])
        self.assertEqual(server.used, set())
        self.assertEqual(server.reports, {})

    def test_native_token_aliases_stop_at_control_plane_binding(self):
        for event in ("push", "pull_request"):
            with self.subTest(event=event):
                gate, task = builders.gate_for(event)
                token = "a" * 40  # synthetic, never an external credential
                task["context"]["token"] = token
                aliases = (string_map(4, "GITHUB_TOKEN", token)
                           + string_map(4, "GITEA_TOKEN", token))
                raw = encode(task, aliases)
                forwarded, binding = rpc.filter_fetch_response(raw, gate)
                self.assertEqual(forwarded, raw)
                self.assertEqual(binding["head_sha"], task["context"]["sha"])
                self.assertEqual(binding["task_id"], task["id"])
                server, controller = self.bridge(gate)
                status, report = self.post(server, task)
                self.assertEqual(status, 200)
                self.assertEqual(report["policy_status"], "pass")
                self.assertEqual(report["trusted_luojia_ci"], "NOT_ISSUED")
                self.assertEqual(len(controller.calls), 1)
                controller_binding = controller.calls[0][2]
                self.assertEqual(controller_binding, binding)
                for exported in (binding, report, controller_binding):
                    text = json.dumps(exported)
                    self.assertNotIn(token, text)
                    self.assertNotIn(builders.SECRET_SENTINEL, text)
                    self.assertNotIn('"token"', text)
                    self.assertNotIn('"secrets"', text)
                    self.assertNotIn('"secret_source"', text)
                # This proves redacted control-plane input; FakeController is
                # explicitly not evidence of an actual credential-free job.

    def test_unknown_repository_actor_sha_and_workflow_identity_never_reach_bridge(self):
        mutations = {
            "instance": {"server_url": "https://other.invalid"},
            "repository_id": {"repository_id": "174"},
            "repository_name": {"repository": "other/fixed-samples"},
            "actor": {"actor_id": "152"},
            "head": {"sha": "4" * 40},
            "workflow_source": {"workflow_sha": "5" * 40},
            "workflow_path": {"workflow": "unreviewed.yaml"},
            "attempt": {"run_attempt": "2"},
        }
        for name, change in mutations.items():
            with self.subTest(change=name):
                gate, task = builders.gate_for()
                task["context"].update(change)
                self.assert_refused_before_execution(gate, task)

    def test_fork_and_manual_approval_do_not_grant_an_execution_binding(self):
        for side in ("head", "base"):
            for approved in (False, True):
                with self.subTest(side=side, manually_approved=approved):
                    gate, task = builders.gate_for("pull_request")
                    pull_request = task["context"]["event"]["pull_request"]
                    pull_request[side]["repo"].update({"id": 199, "fork": True})
                    # Even an untrusted approval assertion cannot change the
                    # fixed no-fork execution policy. No actual human approval
                    # or external platform mutation is represented by this data.
                    pull_request["approved"] = approved
                    task["context"]["event"]["approved"] = approved
                    self.assert_refused_before_execution(gate, task)

    def test_high_privilege_trigger_and_unreviewed_cache_artifact_action_image_are_refused(self):
        payload_changes = {
            "cache_restore": lambda p: p["jobs"]["sample"]["steps"].append(
                {"uses": "actions/cache@main", "with": {"path": "/job", "key": "shared"}}),
            "artifact_download": lambda p: p["jobs"]["sample"]["steps"].append(
                {"uses": "actions/download-artifact@main", "with": {"name": "untrusted"}}),
            "floating_action": lambda p: p["jobs"]["sample"]["steps"][0].update(
                {"uses": "owner/action@main"}),
            "floating_image": lambda p: p["jobs"]["sample"].update(
                {"container": {"image": "example.invalid/unreviewed:latest"}}),
            "arbitrary_url": lambda p: p["jobs"]["sample"]["steps"][0].update(
                {"uses": "https://example.invalid/action@main"}),
            "secret_expression": lambda p: p["jobs"]["sample"].update(
                {"env": {"PUBLISH_TOKEN": "${{ secrets.PUBLISH_TOKEN }}"}}),
            "permissions": lambda p: p.update({"permissions": {"contents": "write"}}),
            "high_privilege_trigger": lambda p: p.update({"on": ["pull_request_target"]}),
        }
        for name, mutate in payload_changes.items():
            with self.subTest(change=name):
                gate, task = builders.gate_for()
                payload = json.loads(task["workflow_payload"])
                mutate(payload)
                task["workflow_payload"] = json.dumps(payload).encode()
                self.assert_refused_before_execution(gate, task)
        for event in ("pull_request_target", "workflow_run", "workflow_dispatch", "release"):
            with self.subTest(event=event):
                gate, task = builders.gate_for()
                task["context"]["event_name"] = event
                self.assert_refused_before_execution(gate, task)

    def test_extra_secret_variable_and_upstream_artifact_material_are_rejected_by_wire_gate(self):
        cases = {
            "registration_secret": string_map(4, "RUNNER_REGISTRATION_TOKEN", "synthetic-secret"),
            "model_secret": string_map(4, "MODEL_API_KEY", "synthetic-secret"),
            "unreviewed_variable": string_map(7, "BUILD_COMMAND", "unreviewed-text"),
            "upstream_needs": string_map(6, "untrusted-job", "artifact-text"),
            "machine": wire.blob(5, "unreviewed-machine"),
        }
        for name, extra in cases.items():
            with self.subTest(material=name):
                gate, task = builders.gate_for()
                self.assert_refused_before_execution(gate, task, extra)
                self.assertIsNone(gate.last_rejection)  # decoder refused first

    def test_replay_cannot_create_a_second_bridge_execution(self):
        gate, task = builders.gate_for()
        raw = encode(task)
        _, first = rpc.filter_fetch_response(raw, gate)
        original_binding = copy.deepcopy(first)
        with self.assertRaises(rpc.RPCRefused):
            rpc.filter_fetch_response(raw, gate)
        self.assertEqual(gate.bindings, {task["id"]: original_binding})
        server, controller = self.bridge(gate)
        self.assertEqual(self.post(server, task)[0], 200)
        self.assertEqual(self.post(server, task)[0], 403)
        self.assertEqual(len(controller.calls), 1)


if __name__ == "__main__":
    unittest.main()
