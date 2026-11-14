"""T-B05 controller-side gate for a fixed, reviewed Actions demonstration.

The RPC adapter must construct ``context`` from the authenticated FetchTask
response, independently of workflow-controlled environment variables. This
module cannot establish that provenance itself; it never reads job environment
variables and does not execute YAML or shell commands.

Exact policy shape (all fields required, no additional fields)::

    {"version": "tb05-fixed-actions-v1",
     "repository": {"instance_url": "https://localhost:8443", "id": 1,
                    "owner": "b05", "name": "fixture", "full_name": "b05/fixture"},
     "lock_sha256": "<64 lowercase hex characters>",
     "candidates": [{"head_sha": "<40 lowercase hex characters>",
                     "event": "push", "fixture_mode": "success",
                     "workflow_sha256": "<64 lowercase hex characters>",
                     "runs_on": ["luojia-b05-reviewed"],
                     "command": "<exact reviewed fixture command>"}]}

Exact context fields are ``instance_url, repository_id, owner, name, full_name,
head_sha, event, fork, fixture_mode, runs_on, command``. ``fork`` must be the
boolean False. Events are push/pull_request; fixture modes success/failure/sleep.
Workflow payload is a separate bytes value and compared without normalization.
The trusted controller must also compare the actual tool/config lock hash with
``policy['lock_sha256']`` before invoking the runner; ``admit`` binds that hash
but cannot inspect a lock that was not supplied to it.

``admit_task`` accepts only {"context": context, "workflow_payload": bytes}:
it is an adapter convenience, never a parser for arbitrary server RPC payloads.
``reduce_report`` retains allowlisted summaries only; it never copies tokens,
raw RPC contexts, exception text, or user logs into a report.
"""

import hashlib
import json
import os
from pathlib import Path
import re
import stat
from urllib.parse import urlsplit


VERSION = "tb05-fixed-actions-v1"
REPORT_VERSION = "tb05-actions-report-v1"
MAX_FILE_BYTES = 1024 * 1024
MAX_WORKFLOW_BYTES = 128 * 1024
MAX_CANDIDATES = 64
POLICY_FIELDS = {"version", "repository", "candidates", "lock_sha256"}
REPOSITORY_FIELDS = {"instance_url", "id", "owner", "name", "full_name"}
CANDIDATE_FIELDS = {"head_sha", "event", "fixture_mode", "workflow_sha256", "runs_on", "command"}
CONTEXT_FIELDS = {"instance_url", "repository_id", "owner", "name", "full_name",
                  "head_sha", "event", "fork", "fixture_mode", "runs_on", "command"}
BINDING_FIELDS = {"version", "repository", "head_sha", "event", "fork", "fixture_mode",
                  "workflow_sha256", "runs_on", "command", "lock_sha256", "policy_sha256"}
_DIGEST = re.compile(r"[0-9a-f]{64}")
_COMMIT = re.compile(r"[0-9a-f]{40}")
_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}")
_LABEL = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.:-]{0,127}")


class AdmissionError(ValueError):
    """Unreviewed or malformed material; errors never interpolate its values."""


def _object(value, fields, label):
    if type(value) is not dict or set(value) != fields:
        raise AdmissionError(label + ": missing, additional or invalid fields")


def _hex(value, expression, label):
    if type(value) is not str or expression.fullmatch(value) is None:
        raise AdmissionError(label + ": invalid digest")


def _canonical(value):
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=True, allow_nan=False).encode("ascii")
    except (ValueError, TypeError, OverflowError):
        raise AdmissionError("invalid canonical JSON material") from None


def hash_bytes(payload):
    if type(payload) is not bytes:
        raise AdmissionError("hash input must be bytes")
    return hashlib.sha256(payload).hexdigest()


def lock_sha256(lock):
    """Hash a trusted JSON lock object deterministically, without reading env."""
    if type(lock) is not dict or not lock:
        raise AdmissionError("lock must be a nonempty JSON object")
    data = _canonical(lock)
    if len(data) > MAX_FILE_BYTES:
        raise AdmissionError("lock exceeds size bound")
    return hash_bytes(data)


def _read_owned(path, max_bytes=MAX_FILE_BYTES):
    """Open every path component with NOFOLLOW; refuse writable/hardlinked data."""
    path = Path(path).absolute()
    if ".." in path.parts:
        raise AdmissionError("parent traversal refused")
    directory_fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
    file_fd = None
    try:
        for component in path.parts[1:-1]:
            next_fd = os.open(component, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                              dir_fd=directory_fd)
            os.close(directory_fd)
            directory_fd = next_fd
        file_fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                          dir_fd=directory_fd)
        metadata = os.fstat(file_fd)
        if (not stat.S_ISREG(metadata.st_mode) or metadata.st_uid not in {0, os.getuid()}
                or metadata.st_mode & 0o022 or metadata.st_nlink != 1):
            raise AdmissionError("material must be owned, regular and not writable by others")
        if metadata.st_size > max_bytes:
            raise AdmissionError("material exceeds size bound")
        with os.fdopen(file_fd, "rb") as handle:
            file_fd = None
            data = handle.read(max_bytes + 1)
        if len(data) > max_bytes:
            raise AdmissionError("material exceeds size bound")
        return data
    except OSError:
        raise AdmissionError("trusted material unavailable or symlinked") from None
    finally:
        if file_fd is not None:
            os.close(file_fd)
        os.close(directory_fd)


def sha256_file(path):
    """Hash exact bytes of a bounded, owned lock/config file without symlinks."""
    return hash_bytes(_read_owned(path))


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise AdmissionError("duplicate JSON key")
        result[key] = value
    return result


def _reject_constant(_value):
    raise AdmissionError("nonfinite JSON number refused")


def load_policy(path):
    try:
        value = json.loads(_read_owned(path), object_pairs_hook=_pairs,
                           parse_constant=_reject_constant)
    except (ValueError, UnicodeError, RecursionError):
        raise AdmissionError("invalid trusted policy JSON") from None
    return validate_policy(value)


def _repository(repository):
    _object(repository, REPOSITORY_FIELDS, "repository")
    if type(repository["id"]) is not int or not 0 < repository["id"] < 2**63:
        raise AdmissionError("repository id must be a positive integer")
    for key in ("owner", "name"):
        if type(repository[key]) is not str or _NAME.fullmatch(repository[key]) is None:
            raise AdmissionError("invalid repository name")
    if (type(repository["full_name"]) is not str
            or repository["full_name"] != repository["owner"] + "/" + repository["name"]):
        raise AdmissionError("repository full_name mismatch")
    url = repository["instance_url"]
    if (type(url) is not str or not 1 <= len(url) <= 2048
            or any(c.isspace() or ord(c) < 32 for c in url) or "\\" in url):
        raise AdmissionError("invalid instance URL")
    try:
        parsed = urlsplit(url)
        port = parsed.port
        if (parsed.scheme not in {"http", "https"} or not parsed.hostname
                or parsed.username is not None or parsed.password is not None
                or parsed.path or parsed.query or parsed.fragment or parsed.netloc.endswith(":")
                or (port is not None and not 0 < port <= 65535)
                or url != parsed.geturl()):
            raise AdmissionError("invalid canonical instance origin")
    except ValueError:
        raise AdmissionError("invalid canonical instance origin") from None


def _candidate(candidate):
    _object(candidate, CANDIDATE_FIELDS, "candidate")
    _hex(candidate["head_sha"], _COMMIT, "head_sha")
    _hex(candidate["workflow_sha256"], _DIGEST, "workflow_sha256")
    if type(candidate["event"]) is not str or candidate["event"] not in {"push", "pull_request"}:
        raise AdmissionError("only reviewed push/pull_request events are allowed")
    if (type(candidate["fixture_mode"]) is not str
            or candidate["fixture_mode"] not in {"success", "failure", "sleep"}):
        raise AdmissionError("unknown fixed fixture mode")
    labels = candidate["runs_on"]
    if (type(labels) is not list or not 1 <= len(labels) <= 8
            or any(type(label) is not str or _LABEL.fullmatch(label) is None for label in labels)
            or len(set(labels)) != len(labels)):
        raise AdmissionError("invalid exact runs_on labels")
    command = candidate["command"]
    try:
        command_size = len(command.encode("utf-8")) if type(command) is str else 0
    except UnicodeError:
        raise AdmissionError("invalid fixed fixture command encoding") from None
    if not 1 <= command_size <= 4096 or "\x00" in command:
        raise AdmissionError("invalid fixed fixture command")


def validate_policy(policy):
    _object(policy, POLICY_FIELDS, "policy")
    if type(policy["version"]) is not str or policy["version"] != VERSION:
        raise AdmissionError("unknown policy version")
    _repository(policy["repository"])
    _hex(policy["lock_sha256"], _DIGEST, "lock_sha256")
    if type(policy["candidates"]) is not list or not 1 <= len(policy["candidates"]) <= MAX_CANDIDATES:
        raise AdmissionError("bounded nonempty candidate list required")
    seen = set()
    for candidate in policy["candidates"]:
        _candidate(candidate)
        # Same event/SHA/workflow must not select different fixture behavior.
        identity = (candidate["event"], candidate["head_sha"], candidate["workflow_sha256"])
        if identity in seen:
            raise AdmissionError("ambiguous or duplicate candidate")
        seen.add(identity)
    if len(_canonical(policy)) > MAX_FILE_BYTES:
        raise AdmissionError("policy exceeds size bound")
    return policy


def policy_sha256(policy):
    return hash_bytes(_canonical(validate_policy(policy)))


def admit(context, workflow_payload, policy):
    """Return a sanitized exact binding or refuse before creating any job."""
    validate_policy(policy)
    _object(context, CONTEXT_FIELDS, "context")
    if type(context["fork"]) is not bool or context["fork"] is not False:
        raise AdmissionError("fork jobs are forbidden")
    repository = {"id": context["repository_id"], **{
        key: context[key] for key in ("instance_url", "owner", "name", "full_name")}}
    _repository(repository)
    if repository != policy["repository"]:
        raise AdmissionError("repository identity differs from reviewed policy")
    if type(workflow_payload) is not bytes or not 1 <= len(workflow_payload) <= MAX_WORKFLOW_BYTES:
        raise AdmissionError("workflow must be nonempty bounded bytes")
    candidate = {key: context[key] for key in CANDIDATE_FIELDS - {"workflow_sha256"}}
    candidate["workflow_sha256"] = hash_bytes(workflow_payload)
    _candidate(candidate)
    if candidate not in policy["candidates"]:
        raise AdmissionError("candidate differs from reviewed fixed input")
    # Canonical JSON roundtrip gives callers an independent copy, never an alias
    # through which mutable policy/context can silently alter a binding.
    return json.loads(_canonical({"version": VERSION, "repository": repository,
        **candidate, "fork": False, "lock_sha256": policy["lock_sha256"],
        "policy_sha256": policy_sha256(policy)}))


def admit_task(task, policy):
    _object(task, {"context", "workflow_payload"}, "normalized task")
    return admit(task["context"], task["workflow_payload"], policy)


def _valid_binding(binding):
    try:
        _object(binding, BINDING_FIELDS, "binding")
        if binding["version"] != VERSION or type(binding["fork"]) is not bool or binding["fork"]:
            return False
        _repository(binding["repository"])
        _candidate({key: binding[key] for key in CANDIDATE_FIELDS})
        _hex(binding["lock_sha256"], _DIGEST, "lock_sha256")
        _hex(binding["policy_sha256"], _DIGEST, "policy_sha256")
        return True
    except (AdmissionError, TypeError, ValueError):
        return False


def reduce_report(binding=None, execution=None, cleanup=None):
    """Fail-closed summary: succeeded+exit(0) and clean+residue(False) only pass.

    Input execution shape: {"status": "succeeded|failed|cancelled|timed_out|
    queued|offline|unknown", "exit_code": int|None}; exit_code may be omitted
    except for succeeded. Cleanup: {"status": "clean|failed|pending|unknown",
    "residue": bool|None}; residue False is required for a clean result.
    Additional input fields are never copied and cause the policy to deny.
    """
    bound = _valid_binding(binding)
    valid_execution = (type(execution) is dict and set(execution) <= {"status", "exit_code"}
                       and "status" in execution and type(execution["status"]) is str
                       and execution["status"] in {"succeeded", "failed", "cancelled", "timed_out",
                                                   "queued", "offline", "unknown"}
                       and (execution.get("exit_code") is None or type(execution["exit_code"]) is int))
    valid_cleanup = (type(cleanup) is dict and set(cleanup) <= {"status", "residue", "container_removed"}
                     and "status" in cleanup and type(cleanup["status"]) is str
                     and cleanup["status"] in {"clean", "failed", "pending", "unknown"}
                     and (cleanup.get("residue") is None or type(cleanup["residue"]) is bool)
                     and ("container_removed" not in cleanup or type(cleanup["container_removed"]) is bool))
    execution_summary = ({"status": execution["status"], "exit_code": execution.get("exit_code")}
                         if valid_execution else {"status": "unknown", "exit_code": None})
    cleanup_summary = ({"status": cleanup["status"], "residue": cleanup.get("residue")}
                       if valid_cleanup else {"status": "unknown", "residue": None})
    passed = (bound and valid_execution and valid_cleanup
              and execution_summary == {"status": "succeeded", "exit_code": 0}
              and cleanup_summary == {"status": "clean", "residue": False})
    return {"version": REPORT_VERSION,
            "binding": json.loads(_canonical(binding)) if bound else None,
            "execution": execution_summary, "cleanup": cleanup_summary,
            "policy_status": "pass" if passed else "deny",
            "scanners": {key: "NOT_RUN" for key in ("secret", "sast", "sca", "malicious_package")},
            "ai": "NOT_RUN", "trusted_luojia_ci": "NOT_ISSUED"}
