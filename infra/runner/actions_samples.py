#!/usr/bin/env python3
"""Three reviewed B05 samples, executed through the existing B04 lifecycle.

There is no checkout, submitted command, secret injection or network access.
The Actions bridge supplies an independently verified task binding.  Container
creation, isolation checks, timeout/cancellation, journaling and destruction all
remain implemented by lifecycle.Controller.
"""
import argparse
import errno
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import sys
import threading
import time


VERSION = "tb05-fixed-sample-v1"
SAMPLE_MODES = frozenset({"success", "failure", "sleep"})
FORBIDDEN_PATHS = (
    "/var/run/docker.sock", "/run/docker.sock", "/run/luojia-b04/docker.sock",
    "/var/lib/gitea", "/var/lib/postgresql", "/etc/gitea", "/root/.ssh",
    "/opt/luojia/b04-platform/.local", "/var/lib/luojia-b04-controller",
)


def path_visible_to_job(path):
    """Match B04's visibility check, including inaccessible parent directories."""
    try:
        Path(path).lstat()
    except OSError as exc:
        if exc.errno in {errno.ENOENT, errno.ENOTDIR, errno.EACCES, errno.EPERM}:
            return False
        raise
    return True


def container_main(mode):
    """Run the fixed arithmetic example only in its isolated sample image."""
    if mode not in SAMPLE_MODES:
        raise ValueError("unknown fixed sample")
    if os.getuid() != 65532 or os.getgid() != 65532 or not Path("/job").is_dir():
        raise ValueError("fixed sample requires its non-root container workspace")
    marker = Path("/job/tb05-marker")
    existed = marker.exists()
    value = os.environ.get("TB04_MARKER", "")
    if not re.fullmatch(r"[A-Za-z0-9-]{8,128}", value):
        raise ValueError("sample marker missing")
    marker.write_text(value)
    written = marker.read_text() == value
    sensitive = sorted(key for key in os.environ if any(
        part in key.upper() for part in ("TOKEN", "SECRET", "PASSWORD", "ACCESS_KEY", "DOCKER_HOST")))
    forbidden = {path: path_visible_to_job(path) for path in FORBIDDEN_PATHS}
    isolated = not existed and written and not sensitive and not any(forbidden.values())
    arithmetic = sum((2, 3)) == (6 if mode == "failure" else 5)
    result = {
        "version": VERSION, "mode": mode, "ok": isolated and arithmetic,
        "identity": {"uid": os.getuid(), "gid": os.getgid()},
        "marker": {"existed_before": existed, "written_and_read_back": written},
        "forbidden_environment_present": sensitive,
        "forbidden_paths_present": forbidden,
    }
    print(json.dumps(result, sort_keys=True), flush=True)
    if mode == "sleep":
        # The inherited controller imposes a five second wall-clock deadline.
        time.sleep(60)
        return 3
    return 0 if result["ok"] else 1


# The isolated image contains this one file, not the trusted controller modules.
# It always enters through this explicit flag before loading control-plane code.
if __name__ == "__main__" and len(sys.argv) == 3 and sys.argv[1] == "--container":
    try:
        raise SystemExit(container_main(sys.argv[2]))
    except (ValueError, OSError):
        print(json.dumps({"version": VERSION, "ok": False, "error": "sample_refused"}))
        raise SystemExit(2)


import importlib.util  # noqa: E402; deliberately absent from the container path

_SPEC = importlib.util.spec_from_file_location(
    "tb05_b04_lifecycle", Path(__file__).resolve().parent / "lifecycle.py")
lifecycle = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(lifecycle)
Refused = lifecycle.Refused


def validate_sample_log(logs, mode):
    """Validate isolation evidence for every outcome, including expected failure.

    A failure fixture intentionally emits ``ok=false``.  Its exit code therefore
    cannot establish isolation: each identity, workspace and credential invariant
    is checked independently.  A cancelled/timed-out sleep sample must retain the
    complete report printed before sleeping; missing/truncated logs fail closed.
    """
    if type(mode) is not str or mode not in SAMPLE_MODES:
        raise Refused("unknown sample log mode")
    if not isinstance(logs, (str, bytes)):
        raise Refused("sample log must be bounded JSON")
    if len(logs if isinstance(logs, bytes) else logs.encode("utf-8")) > 16384:
        raise Refused("sample log exceeds size bound")
    try:
        report = lifecycle.admission._parse_json(logs)
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise Refused("sample result is not complete JSON") from exc
    fields = {"version", "mode", "ok", "identity", "marker",
              "forbidden_environment_present", "forbidden_paths_present"}
    if type(report) is not dict or set(report) != fields:
        raise Refused("sample isolation evidence fields missing or unexpected")
    if (report["version"] != VERSION or report["mode"] != mode
            or report["ok"] is not (mode != "failure")):
        raise Refused("sample result does not match the reviewed mode")
    identity = report["identity"]
    if (type(identity) is not dict or set(identity) != {"uid", "gid"}
            or any(type(identity[key]) is not int or identity[key] != 65532 for key in ("uid", "gid"))):
        raise Refused("sample ran with unexpected identity")
    marker = report["marker"]
    if (type(marker) is not dict or set(marker) != {"existed_before", "written_and_read_back"}
            or marker["existed_before"] is not False or marker["written_and_read_back"] is not True):
        raise Refused("sample workspace was not fresh and writable")
    paths = report["forbidden_paths_present"]
    if (type(report["forbidden_environment_present"]) is not list
            or report["forbidden_environment_present"] != []
            or type(paths) is not dict or set(paths) != set(FORBIDDEN_PATHS)
            or any(value is not False for value in paths.values())):
        raise Refused("sample exposed a forbidden credential or path")
    return report


class ActionsSampleController(lifecycle.Controller):
    """B04 lifecycle adapter for exactly the three reviewed sample modes.

    admission_gate is a trusted callable (binding, mode) -> admission dict.  It
    must revalidate the task against the controller's pinned admission material;
    a submitted ``admitted`` flag is never itself a permission.  The controller
    additionally verifies the actual sample/configuration bytes against its
    immutable image configuration before contacting Docker.
    """

    def __init__(self, *args, admission_gate, **kwargs):
        if not callable(admission_gate):
            raise Refused("trusted sample admission gate required")
        self.admission_gate = admission_gate
        self._sample_guard = threading.Lock()
        self._sample_mode = None
        super().__init__(*args, **kwargs)

    def run_probe(self, *args, **kwargs):
        raise Refused("B05 adapter accepts run_sample only")

    def _admit(self, descriptor=None):
        if self._sample_mode not in SAMPLE_MODES or type(descriptor) is not dict:
            raise Refused("explicit reviewed task binding required")
        try:
            admitted = self.admission_gate(descriptor, self._sample_mode)
        except (ValueError, OSError) as exc:
            raise Refused("sample task admission refused") from exc
        if type(admitted) is not dict or admitted.get("admitted") is not True:
            raise Refused("sample task admission refused")
        for name, key in (("actions_samples.py", "probe_sha256"),
                          ("isolation-policy.json", "policy_sha256")):
            raw = lifecycle.admission._read_file(self.bundle_root, name)
            if hashlib.sha256(raw).hexdigest() != self.config[key]:
                raise Refused("sample source/configuration drift")
        return admitted

    def _create_args(self, record, marker, targets, mode, profile):
        args = super()._create_args(record, marker, targets, mode, profile)
        position = args.index(self.config["image_id"])
        # No user-controlled executable argv is accepted; override image CMD.
        return args[:position + 1] + ["--container", self._sample_mode]

    def _verify_success_report(self, logs, targets, mode, profile):
        if self._sample_mode != "success":
            raise Refused("fixed negative sample unexpectedly exited successfully")
        return validate_sample_log(logs, "success")

    def run_sample(self, job_id, mode, binding, cancel_event=None):
        if type(mode) is not str or mode not in SAMPLE_MODES:
            raise Refused("unknown fixed sample mode")
        if type(binding) is not dict:
            raise Refused("explicit reviewed task binding required")
        if not self._sample_guard.acquire(blocking=False):
            raise Refused("sample controller already has an active call")
        try:
            self._sample_mode = mode
            return super().run_probe(
                job_id, "sample-" + secrets.token_hex(16), [],
                mode="sleep", profile="timeout_probe", cancel_event=cancel_event,
                descriptor=binding,
            )
        finally:
            self._sample_mode = None
            self._sample_guard.release()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", choices=sorted(SAMPLE_MODES), required=True)
    args = parser.parse_args(argv)
    return container_main(args.container)


if __name__ == "__main__":
    raise SystemExit(main())
