"""Wire and HTTP tests use trusted synthetic tasks and a local fake upstream."""

import http.server
import importlib.util
from pathlib import Path
import struct
import threading
import unittest
import urllib.error
import urllib.request

SPEC = importlib.util.spec_from_file_location(
    "b05_actions_rpc_tests", Path(__file__).resolve().parents[1] / "actions_rpc.py")
rpc = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rpc)


def varint(value):
    result = bytearray()
    while value > 127:
        result.append((value & 127) | 128)
        value >>= 7
    result.append(value)
    return bytes(result)


def integer(number, value):
    return varint(number << 3) + varint(value)


def blob(number, value):
    if isinstance(value, str):
        value = value.encode()
    return varint((number << 3) | 2) + varint(len(value)) + value


def value(item):
    if item is None:
        return integer(1, 0)
    if isinstance(item, bool):
        return integer(4, int(item))
    if isinstance(item, str):
        return blob(3, item)
    if isinstance(item, (int, float)):
        return varint(17) + struct.pack("<d", item)
    if isinstance(item, dict):
        return blob(5, context(item))
    if isinstance(item, list):
        return blob(6, b"".join(blob(1, value(v)) for v in item))
    raise TypeError(item)


def context(values):
    return b"".join(blob(1, blob(1, key) + blob(2, value(item)))
                    for key, item in values.items())


def task(task_id=7, ctx=None, workflow=b"jobs: fixed-trusted-bridge", extra=b""):
    ctx = {"repository": "reviewed/fixed", "sha": "a" * 40,
           "token": "synthetic-do-not-print", "event": {"repository": {"fork": False}}} if ctx is None else ctx
    return (integer(1, task_id) + blob(2, workflow) + blob(3, context(ctx)) + extra)


def fetch(encoded=None):
    return blob(1, task() if encoded is None else encoded) + integer(2, 12)


class WireTests(unittest.TestCase):
    def test_allowed_task_unchanged_and_redacted_binding(self):
        original = fetch()
        seen = []
        def gate(candidate):
            seen.append(candidate)
            self.assertEqual(candidate["context"]["sha"], "a" * 40)
            return {"candidate": candidate["context"]["sha"]}
        body, binding = rpc.filter_fetch_response(original, gate)
        self.assertEqual(body, original)
        self.assertEqual(binding, {"task_id": 7, "candidate": "a" * 40})
        self.assertNotIn("token", binding)
        self.assertEqual(seen[0]["workflow_payload"], b"jobs: fixed-trusted-bridge")

    def test_empty_queue_does_not_invoke_gate(self):
        def no_gate(candidate):
            self.fail("empty queue invoked gate")
        for body in (b"", integer(2, 12)):
            self.assertEqual(rpc.filter_fetch_response(body, no_gate), (body, None))

    def test_gate_failure_never_leaks_exception_details(self):
        def rejected(candidate):
            raise RuntimeError("synthetic-secret-do-not-print")
        with self.assertRaisesRegex(rpc.RPCRefused, "^task_admission_failed$"):
            rpc.filter_fetch_response(fetch(), rejected)

    def test_context_nested_values_decode(self):
        values = {"string": "value", "number": 3.5, "null": None,
                  "boolean": False, "list": ["x", True, None, {"nested": "ok"}]}
        decoded = rpc.decode_task(task(ctx=values))
        self.assertEqual(decoded["context"], values)

    def test_unknown_duplicate_or_wrong_wire_fields_rejected(self):
        cases = [fetch() + integer(3, 1), fetch() + blob(1, task()),
                 fetch(task(extra=integer(1, 8))), fetch(task(extra=integer(8, 0))),
                 fetch(task(extra=integer(3, 0))), blob(1, integer(1, 1))]
        for body in cases:
            with self.subTest(body_length=len(body)), self.assertRaises(rpc.RPCRefused):
                rpc.filter_fetch_response(body, lambda candidate: None)

    def test_forbidden_secrets_vars_needs_machine_rejected_before_gate(self):
        def no_gate(candidate):
            self.fail("forbidden task reached gate")
        for field in (4, 7):
            encoded = blob(field, blob(1, "SECRET") + blob(2, "synthetic-secret"))
            with self.subTest(field=field), self.assertRaises(rpc.RPCRefused):
                rpc.filter_fetch_response(fetch(task(extra=encoded)), no_gate)
        for encoded in (blob(6, b""), blob(5, "unreviewed-machine")):
            with self.assertRaises(rpc.RPCRefused):
                rpc.filter_fetch_response(fetch(task(extra=encoded)), no_gate)

    def test_only_matching_native_task_token_aliases_are_allowed(self):
        token = "a" * 40
        ctx = {"token": token, "repository": "reviewed/fixed"}
        def secret(key, content):
            return blob(4, blob(1, key) + blob(2, content))
        aliases = secret("GITHUB_TOKEN", token) + secret("GITEA_TOKEN", token)
        seen = []
        original = fetch(task(ctx=ctx, extra=aliases))
        body, binding = rpc.filter_fetch_response(original, lambda candidate: seen.append(candidate))
        self.assertEqual(body, original)
        self.assertEqual(binding, {"task_id": 7})
        self.assertEqual(set(seen[0]["secrets"]), {"GITHUB_TOKEN", "GITEA_TOKEN"})
        for extra in (secret("GITHUB_TOKEN", token),
                      aliases + secret("ADMIN_TOKEN", "synthetic-secret"),
                      secret("GITHUB_TOKEN", "b" * 40) + secret("GITEA_TOKEN", token),
                      secret("GITHUB_TOKEN", "密钥") + secret("GITEA_TOKEN", token)):
            with self.assertRaises(rpc.RPCRefused):
                rpc.filter_fetch_response(fetch(task(ctx=ctx, extra=extra)), lambda candidate: None)
        for changed_context in ({}, {"token": "not-a-native-token"}, {"token": False}):
            with self.assertRaises(rpc.RPCRefused):
                rpc.filter_fetch_response(fetch(task(ctx=changed_context, extra=aliases)), lambda candidate: None)

    def test_truncated_overflow_noncanonical_and_unsupported_wire_rejected(self):
        for body in (b"\x80", b"\x80" * 10 + b"\x00", b"\x10\x80\x00", b"\x00",
                     b"\x0b", b"\x0a\x20a", b"\x09xx", b"\x15x", b"\x10" + b"\xff" * 10,
                     b"x" * (rpc.MAX_BYTES + 1)):
            with self.subTest(body_length=len(body)), self.assertRaises(rpc.RPCRefused):
                rpc.filter_fetch_response(body, lambda candidate: None)

    def test_invalid_utf8_nonfinite_bool_and_multiple_values_rejected(self):
        for encoded_value in (blob(3, b"\xff"), varint(17) + struct.pack("<d", float("nan")),
                              integer(4, 2), integer(1, 1), blob(3, "x") + integer(4, 1), b""):
            encoded_context = blob(1, blob(1, "key") + blob(2, encoded_value))
            encoded_task = integer(1, 7) + blob(2, b"fixed") + blob(3, encoded_context)
            with self.assertRaises(rpc.RPCRefused):
                rpc.filter_fetch_response(fetch(encoded_task), lambda candidate: None)

    def test_duplicate_map_keys_and_depth_bound_rejected(self):
        encoded_context = context({"key": "first"}) + context({"key": "second"})
        encoded_task = integer(1, 7) + blob(2, b"fixed") + blob(3, encoded_context)
        with self.assertRaises(rpc.RPCRefused):
            rpc.filter_fetch_response(fetch(encoded_task), lambda candidate: None)
        nested = "leaf"
        for _ in range(rpc.MAX_DEPTH + 2):
            nested = {"child": nested}
        with self.assertRaises(rpc.RPCRefused):
            rpc.filter_fetch_response(fetch(task(ctx={"root": nested})), lambda candidate: None)

    def test_invalid_task_identity_and_gate_binding_rejected(self):
        for task_id in (0, 2**63):
            with self.assertRaises(rpc.RPCRefused):
                rpc.filter_fetch_response(fetch(task(task_id)), lambda candidate: None)
        for result in (False, [], "allowed", {"task_id": 8}):
            with self.assertRaises(rpc.RPCRefused):
                rpc.filter_fetch_response(fetch(), lambda candidate: result)

    def test_report_identity_cannot_be_duplicated_or_hidden(self):
        self.assertEqual(rpc.request_task_id("UpdateLog", integer(1, 7)), 7)
        self.assertEqual(rpc.request_task_id("UpdateTask", blob(1, integer(1, 7))), 7)
        for method, body in (("UpdateLog", integer(1, 7) * 2),
                             ("UpdateLog", blob(1, b"x")),
                             ("UpdateTask", blob(1, integer(1, 7) * 2)),
                             ("UpdateTask", blob(1, integer(1, 7)) * 2),
                             ("UpdateTask", blob(1, b""))):
            with self.subTest(method=method), self.assertRaises(rpc.RPCRefused):
                rpc.request_task_id(method, body)


class FakeUpstream(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def do_POST(self):
        self.server.calls.append((self.path, self.rfile.read(int(self.headers["Content-Length"])),
                                  dict(self.headers)))
        status, body, extra = self.server.responses.pop(0)
        self.send_response(status)
        self.send_header("Content-Type", "application/proto")
        for name, content in extra.items():
            self.send_header(name, content)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class HttpTests(unittest.TestCase):
    def setUp(self):
        self.upstream = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeUpstream)
        self.upstream.calls = []
        self.upstream.responses = []
        self.thread = threading.Thread(target=self.upstream.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.finish, self.upstream, self.thread)
        self.refusals = []
        self.proxy = rpc.RpcProxy("http://127.0.0.1:" + str(self.upstream.server_port),
                                  lambda candidate: {"candidate": candidate["context"]["sha"]},
                                  on_refused=self.refusals.append)
        self.proxy_thread = threading.Thread(target=self.proxy.serve_forever, daemon=True)
        self.proxy_thread.start()
        self.addCleanup(self.finish, self.proxy, self.proxy_thread)

    @staticmethod
    def finish(server, thread):
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)

    def call(self, method, body=b"", *, path=None, headers=None):
        path = path or rpc.PREFIX + ("ping.v1.PingService/" if method == "Ping" else
                                   "runner.v1.RunnerService/") + method
        req_headers = {"Content-Type": "application/proto", "X-Runner-UUID": "synthetic-uuid",
                       "X-Runner-Token": "synthetic-runner-token"}
        req_headers.update(headers or {})
        request = urllib.request.Request(self.proxy.url + path, data=body,
                                         method="POST", headers=req_headers)
        try:
            response = urllib.request.urlopen(request, timeout=3)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            return response.status, response.read()

    def test_approved_fetch_and_bound_report_passthrough(self):
        self.upstream.responses = [(200, fetch(), {}), (200, b"", {})]
        self.assertEqual(self.call("FetchTask", integer(1, 0)), (200, fetch()))
        self.assertEqual(self.call("UpdateLog", integer(1, 7)), (200, b""))
        self.assertEqual(self.proxy.bindings[7]["candidate"], "a" * 40)
        self.assertEqual(self.upstream.calls[0][2]["X-Runner-Token"], "synthetic-runner-token")
        self.assertEqual(self.upstream.calls[0][2]["Accept-Encoding"], "identity")

    def test_rejected_task_is_not_delivered_and_polling_stays_paused(self):
        self.upstream.responses = [(200, fetch(), {})]
        self.proxy.gate = lambda candidate: (_ for _ in ()).throw(ValueError("synthetic-secret"))
        status, body = self.call("FetchTask")
        self.assertEqual(status, 403)
        self.assertNotIn(b"synthetic-secret", body)
        self.assertEqual(self.call("FetchTask")[0], 403)
        self.assertEqual(len(self.upstream.calls), 1)
        self.assertEqual(self.refusals, ["task_admission_failed"])
        self.assertEqual(self.proxy.refusal, "task_admission_failed")

    def test_unadmitted_report_rejected_before_upstream(self):
        self.assertEqual(self.call("UpdateTask", blob(1, integer(1, 99)))[0], 403)
        self.assertEqual(self.upstream.calls, [])

    def test_changed_runner_identity_cannot_report_same_task(self):
        self.upstream.responses = [(200, fetch(), {})]
        self.assertEqual(self.call("FetchTask")[0], 200)
        status, body = self.call("UpdateLog", integer(1, 7),
                                 headers={"X-Runner-Token": "other-synthetic-token"})
        self.assertEqual(status, 403)
        self.assertEqual(len(self.upstream.calls), 1)
        self.assertNotIn(b"other-synthetic-token", body)

    def test_declare_capabilities_are_preserved(self):
        self.upstream.responses = [(200, b"", {"X-Gitea-Actions-Capabilities": "cancelling"})]
        request = urllib.request.Request(
            self.proxy.url + rpc.PREFIX + "runner.v1.RunnerService/Declare", data=b"",
            headers={"Content-Type": "application/proto", "X-Runner-UUID": "synthetic",
                     "X-Runner-Token": "synthetic"}, method="POST")
        with urllib.request.urlopen(request, timeout=3) as response:
            self.assertEqual(response.headers["X-Gitea-Actions-Capabilities"], "cancelling")

    def test_second_task_fetch_cannot_execute_another_job(self):
        self.upstream.responses = [(200, fetch(), {})]
        self.assertEqual(self.call("FetchTask")[0], 200)
        self.assertEqual(self.call("FetchTask")[0], 403)
        self.assertEqual(len(self.upstream.calls), 1)

    def test_unknown_path_and_invalid_content_type_fail_closed(self):
        self.assertEqual(self.call("FetchTask", path="/api/v1/user")[0], 403)
        self.assertEqual(self.upstream.calls, [])
        self.assertTrue(self.proxy.paused)

    def test_request_policy_failure_is_sanitized(self):
        self.proxy.before_request = lambda method, body: (_ for _ in ()).throw(ValueError("secret"))
        status, body = self.call("Declare")
        self.assertEqual(status, 403)
        self.assertNotIn(b"secret", body)
        self.assertEqual(self.upstream.calls, [])

    def test_redirect_is_not_followed(self):
        self.upstream.responses = [(302, b"", {"Location": "http://127.0.0.1:1/credential-theft"})]
        self.assertEqual(self.call("Ping")[0], 403)
        self.assertEqual(len(self.upstream.calls), 1)

    def test_oversized_upstream_is_never_delivered(self):
        self.upstream.responses = [(200, b"x" * (rpc.MAX_BYTES + 1), {})]
        status, body = self.call("FetchTask")
        self.assertEqual(status, 403)
        self.assertLess(len(body), 200)
        self.assertTrue(self.proxy.paused)

    def test_non_proto_request_refused_without_forwarding(self):
        self.assertEqual(self.call("FetchTask", headers={"Content-Type": "application/json"})[0], 403)
        self.assertEqual(self.upstream.calls, [])

    def test_invalid_upstreams_and_bind_addresses_refused(self):
        for endpoint in ("http://example.com", "https://user:pass@example.com", "https://example.com/path",
                         "https://example.com/?query=1", "file:///tmp/rpc", "https://example.com/#x"):
            with self.subTest(endpoint=endpoint), self.assertRaises(rpc.RPCRefused):
                rpc.RpcProxy(endpoint, lambda candidate: None)
        with self.assertRaises(rpc.RPCRefused):
            rpc.RpcProxy("http://127.0.0.1", lambda candidate: None, address=("0.0.0.0", 0))


if __name__ == "__main__":
    unittest.main()
