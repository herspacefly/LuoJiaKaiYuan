#!/usr/bin/env python3
"""Fail-closed, loopback-only filter for the locked official Runner RPC.

Only the trusted Runner process uses this proxy. Job containers never receive its
address, runner registration, runtime socket or credentials. This module neither
executes workflow content nor writes a trusted commit status. A rejected task has
already been assigned upstream: the owner must cancel it and revoke its runner.
The rejection callback arranges that operation; polling stays paused meanwhile.
"""

import http.server
import hmac
import json
import math
import ssl
import struct
import threading
import urllib.error
import urllib.parse
import urllib.request

MAX_BYTES = 1024 * 1024
MAX_FIELDS = 20000
MAX_DEPTH = 32
PREFIX = "/api/actions/"
METHODS = {
    "ping.v1.PingService/Ping": "Ping",
    **{"runner.v1.RunnerService/" + name: name for name in
       ("Register", "Declare", "FetchTask", "UpdateTask", "UpdateLog")},
}
FORWARDED_HEADERS = ("Content-Type", "Connect-Protocol-Version", "X-Runner-UUID", "X-Runner-Token")


class RPCRefused(ValueError):
    """Public reasons contain identifiers only, never task material or tokens."""


class _Budget:
    def __init__(self):
        self.remaining = MAX_FIELDS


def _varint(data, offset):
    value = 0
    for index in range(10):
        if offset >= len(data):
            raise RPCRefused("truncated_varint")
        byte = data[offset]
        offset += 1
        if index == 9 and byte > 1:
            raise RPCRefused("oversized_varint")
        value |= (byte & 127) << (7 * index)
        if byte < 128:
            if index and byte == 0:
                raise RPCRefused("noncanonical_varint")
            return value, offset
    raise RPCRefused("oversized_varint")


def _fields(data, budget=None):
    if not isinstance(data, bytes) or len(data) > MAX_BYTES:
        raise RPCRefused("message_size_or_type")
    budget = budget or _Budget()
    result = []
    offset = 0
    while offset < len(data):
        budget.remaining -= 1
        if budget.remaining < 0:
            raise RPCRefused("field_budget")
        key, offset = _varint(data, offset)
        number, wire = key >> 3, key & 7
        if number == 0 or number > 536870911:
            raise RPCRefused("invalid_field_number")
        if wire == 0:
            value, offset = _varint(data, offset)
        elif wire in (1, 5):
            size = 8 if wire == 1 else 4
            if offset + size > len(data):
                raise RPCRefused("truncated_fixed_field")
            value = data[offset:offset + size]
            offset += size
        elif wire == 2:
            size, offset = _varint(data, offset)
            if size > MAX_BYTES or offset + size > len(data):
                raise RPCRefused("truncated_length_field")
            value = data[offset:offset + size]
            offset += size
        else:
            raise RPCRefused("unsupported_wire_type")
        result.append((number, wire, value))
    return result


def _message(data, schema, budget=None):
    result = {}
    for number, wire, value in _fields(data, budget):
        if number not in schema or schema[number] != wire or number in result:
            raise RPCRefused("unknown_duplicate_or_wrong_field")
        result[number] = value
    return result


def _text(value):
    try:
        return value.decode("utf-8", errors="strict")
    except UnicodeError:
        raise RPCRefused("invalid_utf8") from None


def _map(data, decode, budget, depth):
    result = {}
    for number, wire, entry in _fields(data, budget):
        if number != 1 or wire != 2:
            raise RPCRefused("invalid_map_field")
        fields = _message(entry, {1: 2, 2: 2}, budget)
        if set(fields) != {1, 2}:
            raise RPCRefused("incomplete_map_entry")
        key = _text(fields[1])
        if not key or key in result:
            raise RPCRefused("duplicate_or_empty_map_key")
        result[key] = decode(fields[2], budget, depth + 1)
    return result


def _struct(data, budget, depth=0):
    if depth > MAX_DEPTH:
        raise RPCRefused("context_depth")
    return _map(data, _value, budget, depth)


def _value(data, budget, depth):
    if depth > MAX_DEPTH:
        raise RPCRefused("context_depth")
    fields = _message(data, {1: 0, 2: 1, 3: 2, 4: 0, 5: 2, 6: 2}, budget)
    if len(fields) != 1:
        raise RPCRefused("invalid_struct_value")
    number, value = next(iter(fields.items()))
    if number == 1:
        if value != 0:
            raise RPCRefused("invalid_null")
        return None
    if number == 2:
        decoded = struct.unpack("<d", value)[0]
        if not math.isfinite(decoded):
            raise RPCRefused("nonfinite_number")
        return decoded
    if number == 3:
        return _text(value)
    if number == 4:
        if value not in (0, 1):
            raise RPCRefused("invalid_bool")
        return bool(value)
    if number == 5:
        return _struct(value, budget, depth + 1)
    result = []
    for field, wire, encoded in _fields(value, budget):
        if field != 1 or wire != 2:
            raise RPCRefused("invalid_list_field")
        result.append(_value(encoded, budget, depth + 1))
    return result


def _string_map(entries, budget):
    result = {}
    for entry in entries:
        fields = _message(entry, {1: 2, 2: 2}, budget)
        if 1 not in fields:
            raise RPCRefused("missing_map_key")
        key = _text(fields[1])
        if not key or key in result:
            raise RPCRefused("duplicate_or_empty_map_key")
        result[key] = _text(fields.get(2, b""))
    return result


def decode_task(data, budget=None):
    """Decode only the locked actionslib v1.5.2 Task wire schema."""
    budget = budget or _Budget()
    single = {}
    maps = {4: [], 6: [], 7: []}
    for number, wire, value in _fields(data, budget):
        if number in maps:
            if wire != 2:
                raise RPCRefused("wrong_task_map_wire")
            maps[number].append(value)
        else:
            expected = {1: 0, 2: 2, 3: 2, 5: 2}
            if number not in expected or wire != expected[number] or number in single:
                raise RPCRefused("unknown_duplicate_or_wrong_task_field")
            single[number] = value
    if not {1, 2, 3}.issubset(single) or not 0 < single[1] < 2**63:
        raise RPCRefused("missing_or_invalid_task_identity")
    secrets = _string_map(maps[4], budget)
    variables = _string_map(maps[7], budget)
    machine = _text(single.get(5, b""))
    if variables or maps[6] or machine:
        raise RPCRefused("task_extra_material_forbidden")
    decoded_context = _struct(single[3], budget)
    # Locked Gitea injects both aliases even when no repository secrets exist.
    # They are task-scoped credentials for the trusted Runner, never its long
    # lived registration token. Reject overrides and every additional secret.
    if secrets:
        token = decoded_context.get("token")
        if (set(secrets) != {"GITHUB_TOKEN", "GITEA_TOKEN"}
                or type(token) is not str or len(token) != 40
                or any(char not in "0123456789abcdef" for char in token)
                or not all(hmac.compare_digest(secret.encode("utf-8"), token.encode("ascii"))
                           for secret in secrets.values())):
            raise RPCRefused("unapproved_task_secrets")
    if not single[2]:
        raise RPCRefused("empty_workflow_payload")
    return {"id": single[1], "workflow_payload": single[2],
            "context": decoded_context, "secrets": secrets,
            "machine": machine, "needs": {}, "vars": variables}


def filter_fetch_response(body, gate):
    """Check the complete task before any byte reaches the official Runner.

    ``gate(task)`` must verify the authenticated repository, candidate, trigger,
    identity and entire expanded workflow. It returns a redacted binding dict.
    ``None`` means use only the verified task ID. Raising any exception refuses.
    An empty upstream queue returns ``(body, None)`` without invoking the gate.
    """
    budget = _Budget()
    fields = _message(body, {1: 2, 2: 0}, budget)
    if 1 not in fields:
        return body, None
    task = decode_task(fields[1], budget)
    try:
        binding = gate(task)
    except Exception:
        raise RPCRefused("task_admission_failed") from None
    if binding is None:
        binding = {}
    if type(binding) is not dict:
        raise RPCRefused("invalid_gate_binding")
    binding = dict(binding)
    if "task_id" in binding and binding["task_id"] != task["id"]:
        raise RPCRefused("mismatched_gate_binding")
    binding["task_id"] = task["id"]
    return body, binding


def request_task_id(method, body):
    """Read IDs without interpreting logs or outputs."""
    if method == "UpdateLog":
        fields = _fields(body)
        ids = [value for number, wire, value in fields if number == 1 and wire == 0]
        if len(ids) != 1 or any(number == 1 and wire != 0 for number, wire, _ in fields):
            raise RPCRefused("invalid_log_task_identity")
        return ids[0]
    if method == "UpdateTask":
        fields = _fields(body)
        states = [value for number, wire, value in fields if number == 1 and wire == 2]
        if len(states) != 1 or any(number == 1 and wire != 2 for number, wire, _ in fields):
            raise RPCRefused("invalid_state_task_identity")
        state_fields = _fields(states[0])
        ids = [value for number, wire, value in state_fields if number == 1 and wire == 0]
        if len(ids) != 1 or any(number == 1 and wire != 0 for number, wire, _ in state_fields):
            raise RPCRefused("invalid_state_task_identity")
        return ids[0]
    return None


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class RpcProxy(http.server.ThreadingHTTPServer):
    """One Runner session, fixed upstream, bounded messages and sticky refusal.

    ``before_request(method, body)`` may add registration/declaration checks.
    ``on_refused(reason)`` receives a fixed public reason; it must arrange server
    cancellation/revocation outside this HTTP request and must not log secrets.
    The caller runs serve_forever in its own thread and owns shutdown/close.
    """
    daemon_threads = True
    allow_reuse_address = False
    request_queue_size = 16

    def __init__(self, upstream_url, gate, *, ca_file=None, before_request=None,
                 on_refused=None, address=("127.0.0.1", 0), timeout=15):
        parsed = urllib.parse.urlsplit(upstream_url)
        if (parsed.scheme not in {"http", "https"} or not parsed.hostname
                or parsed.username or parsed.password or parsed.query or parsed.fragment
                or parsed.path not in {"", "/"}):
            raise RPCRefused("invalid_fixed_upstream")
        if parsed.scheme == "http" and parsed.hostname not in {"127.0.0.1", "::1", "localhost"}:
            raise RPCRefused("plaintext_nonloopback_upstream")
        if address[0] != "127.0.0.1":
            raise RPCRefused("proxy_must_listen_on_loopback")
        if not 0 < timeout <= 60:
            raise RPCRefused("invalid_upstream_timeout")
        self.upstream = upstream_url.rstrip("/")
        self.gate = gate
        self.before_request = before_request
        self.on_refused = on_refused
        self.timeout = timeout
        self.bindings = {}
        self.paused = False
        self.refusal = None
        self.guard = threading.Lock()
        self.identity = None
        self.slots = threading.BoundedSemaphore(16)
        context = ssl.create_default_context(cafile=ca_file)
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), _NoRedirect(),
            urllib.request.HTTPSHandler(context=context))
        super().__init__(address, _Handler)

    def get_request(self):
        request, address = super().get_request()
        request.settimeout(self.timeout)
        return request, address

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()

    @property
    def url(self):
        return "http://127.0.0.1:" + str(self.server_address[1])

    def refuse(self, reason):
        with self.guard:
            first = not self.paused
            self.paused = True
            if first:
                self.refusal = reason
        if first and self.on_refused is not None:
            try:
                self.on_refused(reason)
            except Exception:
                pass  # Paused remains durable for this proxy's lifetime.


class _Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def setup(self):
        super().setup()
        self.connection.settimeout(self.server.timeout)

    def log_message(self, fmt, *args):
        pass

    def _reply(self, status, body, content_type, capabilities=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        if capabilities is not None:
            self.send_header("X-Gitea-Actions-Capabilities", capabilities)
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)
        self.close_connection = True

    def _error(self, status, code):
        self._reply(status, json.dumps({"code": code, "message": "runner RPC refused"}).encode(),
                    "application/json")

    def do_POST(self):
        server = self.server
        try:
            if self.path not in {PREFIX + path for path in METHODS}:
                raise RPCRefused("rpc_path_forbidden")
            method = METHODS[self.path[len(PREFIX):]]
            if (self.headers.get_content_type() != "application/proto"
                    or self.headers.get("Transfer-Encoding")
                    or self.headers.get("Content-Encoding")
                    or len(self.headers.get_all("Content-Length", [])) != 1
                    or any(len(self.headers.get_all(name, [])) > 1 for name in FORWARDED_HEADERS)):
                raise RPCRefused("rpc_headers_forbidden")
            raw_length = self.headers["Content-Length"]
            if not raw_length.isdigit() or not 0 <= int(raw_length) <= MAX_BYTES:
                raise RPCRefused("rpc_size_bound")
            self.connection.settimeout(server.timeout)
            body = self.rfile.read(int(raw_length))
            if len(body) != int(raw_length):
                raise RPCRefused("truncated_request")
            if method == "FetchTask":
                _message(body, {1: 0})
            with server.guard:
                if method not in {"Ping", "Register"}:
                    identity = (self.headers.get("X-Runner-UUID", ""),
                                self.headers.get("X-Runner-Token", ""))
                    if not all(identity):
                        raise RPCRefused("runner_identity_required")
                    if server.identity is None:
                        server.identity = identity
                    elif not all(hmac.compare_digest(old.encode("utf-8"), new.encode("utf-8")) for old, new in
                                 zip(server.identity, identity)):
                        raise RPCRefused("runner_identity_changed")
                if server.paused:
                    raise RPCRefused("proxy_paused")
                if method in {"UpdateTask", "UpdateLog"}:
                    if request_task_id(method, body) not in server.bindings:
                        raise RPCRefused("unadmitted_report_task")
                if method == "FetchTask" and server.bindings:
                    raise RPCRefused("second_task_fetch_forbidden")
            if server.before_request is not None:
                try:
                    server.before_request(method, body)
                except Exception:
                    raise RPCRefused("request_policy_failed") from None
            headers = {name: self.headers[name] for name in FORWARDED_HEADERS if name in self.headers}
            headers["Accept-Encoding"] = "identity"
            request = urllib.request.Request(server.upstream + self.path, data=body,
                                             method="POST", headers=headers)
            try:
                upstream = server.opener.open(request, timeout=server.timeout)
            except urllib.error.HTTPError as error:
                upstream = error
            with upstream:
                data = upstream.read(MAX_BYTES + 1)
                if len(data) > MAX_BYTES or upstream.headers.get("Content-Encoding"):
                    raise RPCRefused("upstream_size_or_encoding")
                status = upstream.status
                content_type = upstream.headers.get_content_type()
                capabilities = upstream.headers.get("X-Gitea-Actions-Capabilities")
                if capabilities is not None and (len(capabilities) > 1024 or
                        any(ord(char) < 32 or ord(char) > 126 for char in capabilities)):
                    raise RPCRefused("invalid_capabilities_header")
                if 300 <= status < 400:
                    raise RPCRefused("upstream_redirect_forbidden")
                if status == 200 and content_type != "application/proto":
                    raise RPCRefused("unexpected_upstream_content_type")
                if status == 200 and method == "FetchTask":
                    data, binding = filter_fetch_response(data, server.gate)
                    if binding is not None:
                        with server.guard:
                            if server.paused or server.bindings:
                                raise RPCRefused("concurrent_task_or_pause")
                            server.bindings[binding["task_id"]] = binding
            self._reply(status, data, content_type, capabilities)
        except RPCRefused as error:
            server.refuse(str(error))
            self._error(403, "permission_denied")
        except (OSError, ValueError, urllib.error.URLError):
            server.refuse("upstream_or_transport_failure")
            self._error(503, "unavailable")

    def do_GET(self):
        self._error(405, "unimplemented")
