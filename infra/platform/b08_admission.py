"""Trusted T-B08 receive admission service for the fixed single-server demo.

The repository hook sends only Git identities, the complete update batch and
bounded object metadata over a dedicated Unix socket. This controller never
accepts repository paths, commands, images, rules or raw object bytes.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import re
import socket
import socketserver
import stat
import subprocess
from typing import Callable


ZERO = "0" * 40
HEX40 = re.compile(r"[0-9a-f]{40}")
HEX64 = re.compile(r"[0-9a-f]{64}")
SAFE_NAME = re.compile(r"[A-Za-z0-9_.-]+")
REF = re.compile(r"refs/(heads|tags)/[^\x00-\x20~^:?*\\[]+")
MAX_RESPONSE = 1024 * 1024


class Refused(Exception):
    """Expected failure-closed decision without sensitive detail."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def digest(value: object) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def load_json_strict(raw: bytes) -> object:
    def pairs(values):
        result = {}
        for key, value in values:
            if key in result:
                raise Refused("DUPLICATE_JSON_KEY")
            result[key] = value
        return result

    try:
        return json.loads(raw, object_pairs_hook=pairs)
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise Refused("INVALID_JSON") from None


def secure_bytes(path: Path, *, root_only: bool = True) -> bytes:
    try:
        info = path.lstat()
    except OSError:
        raise Refused("TRUSTED_FILE_MISSING") from None
    if not stat.S_ISREG(info.st_mode) or path.is_symlink():
        raise Refused("TRUSTED_FILE_TYPE")
    # Real service runs as root, so this is root-only there. Local protocol
    # tests retain the same non-group/world-writable invariant for their owner.
    trusted_uid = 0 if os.geteuid() == 0 else os.geteuid()
    if root_only and info.st_uid != trusted_uid:
        raise Refused("TRUSTED_FILE_OWNER")
    if stat.S_IMODE(info.st_mode) & 0o022:
        raise Refused("TRUSTED_FILE_MODE")
    try:
        return path.read_bytes()
    except OSError:
        raise Refused("TRUSTED_FILE_READ") from None


@dataclass(frozen=True)
class Request:
    repository_id: int
    repository_owner: str
    repository_name: str
    pusher_id: int
    pusher_name: str
    updates: tuple[tuple[str, str, str], ...]
    reachable: tuple[tuple[str, str, int], ...]


def parse_request(raw: bytes, limit: int) -> Request:
    if not raw or len(raw) > limit or b"\r" in raw or b"\x00" in raw:
        raise Refused("REQUEST_SIZE_OR_ENCODING")
    try:
        lines = raw.decode("ascii").splitlines()
    except UnicodeDecodeError:
        raise Refused("REQUEST_ENCODING") from None
    if len(lines) < 9:
        raise Refused("REQUEST_TRUNCATED")
    expected = (
        ("version", "tb08-hook-request-v1"),
        ("repo_id", None),
        ("repo_owner", None),
        ("repo_name", None),
        ("pusher_id", None),
        ("pusher_name", None),
        ("object_format", "sha1"),
        ("updates", None),
    )
    headers: dict[str, str] = {}
    cursor = 0
    for key, fixed in expected:
        parts = lines[cursor].split(" ", 1)
        if len(parts) != 2 or parts[0] != key or (fixed is not None and parts[1] != fixed):
            raise Refused("REQUEST_HEADER")
        headers[key] = parts[1]
        cursor += 1
    for key in ("repo_id", "pusher_id", "updates"):
        if not headers[key].isdigit():
            raise Refused("REQUEST_NUMBER")
    update_count = int(headers["updates"])
    if update_count < 1 or update_count > 128 or cursor + update_count >= len(lines):
        raise Refused("UPDATE_COUNT")
    updates = []
    seen_refs = set()
    for line in lines[cursor:cursor + update_count]:
        parts = line.split(" ")
        if len(parts) != 3 or not HEX40.fullmatch(parts[0]) or not HEX40.fullmatch(parts[1]) or not REF.fullmatch(parts[2]):
            raise Refused("UPDATE_FORMAT")
        if parts[2] in seen_refs:
            raise Refused("DUPLICATE_REF")
        seen_refs.add(parts[2])
        updates.append(tuple(parts))
    cursor += update_count
    parts = lines[cursor].split(" ", 1)
    if len(parts) != 2 or parts[0] != "reachable" or not parts[1].isdigit():
        raise Refused("REACHABLE_HEADER")
    reachable_count = int(parts[1])
    cursor += 1
    if reachable_count > 50000 or cursor + reachable_count != len(lines):
        raise Refused("REACHABLE_COUNT")
    reachable = []
    seen_oids = set()
    for line in lines[cursor:]:
        parts = line.split(" ")
        if (len(parts) != 3 or not HEX40.fullmatch(parts[0]) or parts[1] not in {"blob", "tree", "commit", "tag"}
                or not parts[2].isdigit() or parts[0] in seen_oids):
            raise Refused("REACHABLE_FORMAT")
        seen_oids.add(parts[0])
        reachable.append((parts[0], parts[1], int(parts[2])))
    for key in ("repo_owner", "repo_name", "pusher_name"):
        if not SAFE_NAME.fullmatch(headers[key]):
            raise Refused("IDENTITY_FORMAT")
    return Request(
        repository_id=int(headers["repo_id"]),
        repository_owner=headers["repo_owner"],
        repository_name=headers["repo_name"],
        pusher_id=int(headers["pusher_id"]),
        pusher_name=headers["pusher_name"],
        updates=tuple(updates),
        reachable=tuple(reachable),
    )


class D08Runner:
    def __init__(self, python: Path, controller: Path, expected_sha256: str, timeout: int = 25,
                 expected_activation: dict | None = None):
        self.python = python
        self.controller = controller
        self.expected_sha256 = expected_sha256
        self.timeout = timeout
        self.expected_activation = expected_activation

    def __call__(self, case: str) -> dict:
        if hashlib.sha256(secure_bytes(self.controller)).hexdigest() != self.expected_sha256:
            raise Refused("D08_CONTROLLER_DRIFT")
        if self.expected_activation is not None:
            activation = load_json_strict(secure_bytes(self.controller.parent / ".local/activation.json"))
            if not isinstance(activation, dict) or any(
                    activation.get(key) != self.expected_activation[key]
                    for key in ("source_commit", "image_id", "manifest_sha256")):
                raise Refused("D08_ACTIVATION_DRIFT")
        if not self.python.is_file() or self.python.is_symlink():
            raise Refused("D08_PYTHON_MISSING")
        env = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8"}
        try:
            process = subprocess.Popen(
                [str(self.python), str(self.controller), "run", "--case", case],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=env,
            )
        except OSError:
            raise Refused("D08_UNAVAILABLE_OR_TIMEOUT") from None
        try:
            stdout, stderr = process.communicate(timeout=self.timeout)
        except subprocess.TimeoutExpired:
            # D08 handles SIGTERM and destroys its owned container in finally.
            # subprocess.run(timeout=...) used SIGKILL and skipped that cleanup.
            process.terminate()
            try:
                process.communicate(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.communicate()
            raise Refused("D08_UNAVAILABLE_OR_TIMEOUT") from None
        if process.returncode != 0 or stderr or not stdout or len(stdout) > MAX_RESPONSE:
            raise Refused("D08_EXECUTION_FAILED")
        value = load_json_strict(stdout)
        if not isinstance(value, dict):
            raise Refused("D08_RESPONSE_TYPE")
        return value


class Admission:
    def __init__(self, policy_path: Path, registry_path: Path, d08_context: Path,
                 scanner: Callable[[str], dict]):
        self.policy_path = policy_path
        self.registry_path = registry_path
        self.d08_context = d08_context
        self.scanner = scanner
        self.policy = self._load_policy()

    def _load_policy(self) -> dict:
        policy = load_json_strict(secure_bytes(self.policy_path))
        if not isinstance(policy, dict) or policy.get("version") != "tb08-receive-policy-v1":
            raise Refused("POLICY_VERSION")
        limits = policy.get("limits", {})
        if limits != {
            "max_blob_bytes": 104857600,
            "max_object_bytes": 536870912,
            "max_objects": 50000,
            "max_updates": 128,
            "max_request_bytes": 1048576,
            "admission_timeout_seconds": 20,
        }:
            raise Refused("POLICY_LIMIT_DRIFT")
        if policy.get("object_format") != "sha1" or not isinstance(policy.get("allowed_cases"), list):
            raise Refused("POLICY_FORMAT")
        return policy

    def _load_registry(self) -> dict:
        registry = load_json_strict(secure_bytes(self.registry_path))
        if not isinstance(registry, dict) or registry.get("version") != "tb08-registry-v1":
            raise Refused("REGISTRY_VERSION")
        if registry.get("policy_sha256") != hashlib.sha256(secure_bytes(self.policy_path)).hexdigest():
            raise Refused("REGISTRY_POLICY_DRIFT")
        repositories = registry.get("repositories")
        if not isinstance(repositories, list) or len(repositories) > 64:
            raise Refused("REGISTRY_FORMAT")
        return registry

    def _repo(self, request: Request) -> dict:
        matches = [row for row in self._load_registry()["repositories"] if row.get("repository_id") == request.repository_id]
        if len(matches) != 1:
            raise Refused("REPOSITORY_NOT_APPROVED")
        row = matches[0]
        required = {"repository_id", "owner", "name", "pusher_id", "pusher_name", "scanner_case", "starting_refs"}
        if set(row) != required:
            raise Refused("REGISTRY_ROW_FORMAT")
        if (row["owner"], row["name"], row["pusher_id"], row["pusher_name"]) != (
                request.repository_owner, request.repository_name, request.pusher_id, request.pusher_name):
            raise Refused("IDENTITY_BINDING")
        if row["scanner_case"] not in self.policy["allowed_cases"]:
            raise Refused("CASE_NOT_APPROVED")
        if (not isinstance(row["starting_refs"], dict)
                or any(not REF.fullmatch(k) or not HEX40.fullmatch(v) for k, v in row["starting_refs"].items())):
            raise Refused("STARTING_REFS_FORMAT")
        return row

    def _fixed_case(self, name: str) -> tuple[dict, dict]:
        manifest_raw = secure_bytes(self.d08_context / "manifest.json")
        if hashlib.sha256(manifest_raw).hexdigest() != self.policy["d08"]["manifest_sha256"]:
            raise Refused("D08_MANIFEST_DRIFT")
        manifest = load_json_strict(manifest_raw)
        try:
            expected = manifest["cases"][name]
            packet_hash = manifest["files"][f"packets/{name}.json"]
        except (KeyError, TypeError):
            raise Refused("D08_CASE_MISSING") from None
        packet_raw = secure_bytes(self.d08_context / "packets" / f"{name}.json")
        if hashlib.sha256(packet_raw).hexdigest() != packet_hash:
            raise Refused("D08_PACKET_DRIFT")
        packet = load_json_strict(packet_raw)
        if packet.get("version") != "d08-fixed-packet-v1":
            raise Refused("D08_PACKET_VERSION")
        return packet, expected

    @staticmethod
    def _project(starting: dict, updates: tuple[tuple[str, str, str], ...]) -> dict:
        projected = dict(starting)
        for old, new, ref in updates:
            if projected.get(ref, ZERO) != old:
                raise Refused("OLD_REF_BINDING")
            if new == ZERO:
                projected.pop(ref, None)
            else:
                projected[ref] = new
        return projected

    def _bind_case(self, request: Request, row: dict, packet: dict, expected: dict) -> None:
        packet_updates = tuple((x["old_oid"], x["new_oid"], x["ref"]) for x in packet["updates"])
        if packet_updates:
            if request.updates != packet_updates or row["starting_refs"] != packet["snapshot"]["refs"]:
                raise Refused("UPDATE_CASE_BINDING")
        else:
            if self._project(row["starting_refs"], request.updates) != packet["snapshot"]["refs"]:
                raise Refused("SNAPSHOT_CASE_BINDING")
        actual_oids = sorted(oid for oid, _kind, _size in request.reachable)
        if actual_oids != sorted(expected["covered_objects"]):
            raise Refused("OBJECT_COVERAGE_BINDING")
        if sorted(new for _old, new, _ref in request.updates if new != ZERO) != sorted(expected["roots"]):
            raise Refused("ROOT_BINDING")
        total = sum(size for _oid, _kind, size in request.reachable)
        if len(request.reachable) > self.policy["limits"]["max_objects"] or total > self.policy["limits"]["max_object_bytes"]:
            raise Refused("REACHABILITY_BUDGET")
        if any(kind == "blob" and size > self.policy["limits"]["max_blob_bytes"] for _oid, kind, size in request.reachable):
            raise Refused("BLOB_TOO_LARGE")

    def _validate_pass(self, outcome: dict, case: str, expected: dict) -> str:
        if outcome.get("case_id") != case:
            raise Refused("D08_CASE_RESPONSE")
        cleanup = outcome.get("cleanup", {})
        execution = outcome.get("execution", {})
        if execution.get("status") != "succeeded" or cleanup.get("status") != "clean" or cleanup.get("residue") is not False:
            raise Refused("D08_EXECUTION_OR_CLEANUP")
        envelope = outcome.get("report")
        if not isinstance(envelope, dict) or envelope.get("case_id") != case:
            raise Refused("D08_REPORT_MISSING")
        report = envelope.get("report")
        required = self.policy["required_report"]
        if not isinstance(report, dict):
            raise Refused("D08_REPORT_TYPE")
        if (report.get("status"), report.get("verdict"), outcome.get("policy_status")) != ("succeeded", "pass", "pass"):
            raise Refused("D08_NOT_PASS")
        for key in ("version", "kind", "coverage", "authorization", "cleanup", "tool_version"):
            if report.get(key) != required[key]:
                raise Refused("D08_REPORT_SEMANTICS")
        if report.get("profile_digest") != self.policy["d08"]["profile_digest"]:
            raise Refused("D08_PROFILE_DRIFT")
        if report.get("covered_objects") != expected["covered_objects"] or report.get("roots") != expected["roots"]:
            raise Refused("D08_REPORT_BINDING")
        try:
            created = datetime.fromisoformat(report["created_at"])
            expires = datetime.fromisoformat(report["expires_at"])
        except (KeyError, TypeError, ValueError):
            raise Refused("D08_REPORT_TIME") from None
        now = datetime.now(timezone.utc)
        if (created.utcoffset() is None or expires.utcoffset() is None or not created <= now < expires
                or (expires - created).total_seconds() > required["max_age_seconds"]):
            raise Refused("D08_REPORT_EXPIRED")
        return digest({
            "case": case,
            "environment_id": outcome.get("environment_id"),
            "result_digest": report.get("result_digest"),
            "cleanup": cleanup,
            "policy": hashlib.sha256(secure_bytes(self.policy_path)).hexdigest(),
        })

    def admit(self, raw: bytes) -> str:
        if self.policy != self._load_policy():
            raise Refused("POLICY_RUNTIME_DRIFT")
        request = parse_request(raw, self.policy["limits"]["max_request_bytes"])
        row = self._repo(request)
        packet, expected = self._fixed_case(row["scanner_case"])
        self._bind_case(request, row, packet, expected)
        outcome = self.scanner(row["scanner_case"])
        return self._validate_pass(outcome, row["scanner_case"], expected)


class UnixHTTPServer(HTTPServer):
    address_family = socket.AF_UNIX

    def server_bind(self):
        socketserver.TCPServer.server_bind(self)
        self.server_name = "localhost"
        self.server_port = 0


class Handler(BaseHTTPRequestHandler):
    server_version = "luojia-b08/1"
    sys_version = ""

    def setup(self):
        super().setup()
        # An incomplete HTTP request must not monopolize the serial controller.
        self.connection.settimeout(5)

    def log_message(self, _format, *args):
        return

    def _reply(self, status: int, body: str):
        raw = (body + "\n").encode("ascii")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self):
        if self.path != "/v1/admit" or self.headers.get("Content-Type") != "text/plain":
            self._reply(404, "DENY ENDPOINT")
            return
        try:
            length = int(self.headers.get("Content-Length", "-1"))
        except ValueError:
            length = -1
        limit = self.server.admission.policy["limits"]["max_request_bytes"]
        if length < 1 or length > limit:
            self._reply(413, "DENY REQUEST_SIZE")
            return
        raw = self.rfile.read(length)
        try:
            receipt = self.server.admission.admit(raw)
        except Refused as error:
            self._reply(403, "DENY " + error.code)
            return
        except Exception:
            self._reply(503, "DENY INTERNAL_FAILURE")
            return
        self._reply(200, "ALLOW " + receipt)


def serve(admission: Admission, socket_path: Path):
    if socket_path.exists() or socket_path.is_symlink():
        raise Refused("SOCKET_PATH_EXISTS")
    socket_path.parent.mkdir(mode=0o710, parents=True, exist_ok=True)
    os.chown(socket_path.parent, 0, 1000)
    os.chmod(socket_path.parent, 0o710)
    server = UnixHTTPServer(str(socket_path), Handler)
    server.admission = admission
    os.chown(socket_path, 0, 1000)
    os.chmod(socket_path, 0o660)
    try:
        server.serve_forever(poll_interval=0.1)
    finally:
        server.server_close()
        socket_path.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("serve", nargs="?")
    parser.add_argument("--policy", required=True, type=Path)
    parser.add_argument("--registry", required=True, type=Path)
    parser.add_argument("--d08-root", required=True, type=Path)
    parser.add_argument("--python", required=True, type=Path)
    parser.add_argument("--socket", required=True, type=Path)
    args = parser.parse_args()
    if os.geteuid() != 0:
        raise SystemExit("B08_CONTROLLER_REQUIRES_ROOT")
    controller = args.d08_root / "infra/scanner/controller.py"
    context = args.d08_root / "infra/scanner/.local/context"
    policy = load_json_strict(secure_bytes(args.policy))
    runner = D08Runner(args.python, controller, policy["d08"]["controller_sha256"], expected_activation=policy["d08"])
    admission = Admission(args.policy, args.registry, context, runner)
    try:
        serve(admission, args.socket)
    except Refused as error:
        raise SystemExit("B08_CONTROLLER_REFUSED:" + error.code) from None


if __name__ == "__main__":
    main()
