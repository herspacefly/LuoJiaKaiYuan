#!/usr/bin/env python3
"""Controller-side allowlist for the reviewed, fixed T-B04 probe bundle.

This module never checks out a repository or executes a submitted workflow.
Only the controller reads the policy; neither it nor the source bundle is
mounted into a job.  Sealing records an operator's explicit reviewed input,
and does not confer an independent review or general repository permission.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile


REPOSITORY_URL = "https://github.com/herspacefly/LuoJiaKaiYuan"
VERSION = "tb04-fixed-probe-admission-v1"
WORKFLOW = "probe.py"
CONFIGURATIONS = (
    "isolation-policy.json", "Dockerfile.probe", "base-image.lock.json",
)
DESCRIPTOR_FIELDS = {
    "repository_url", "source_commit", "workflow_sha256", "config_sha256", "fork",
}
POLICY_FIELDS = {
    "version", "repository_url", "source_commit", "workflow", "configuration",
    "review",
}
REVIEW = {
    "authorization": "Current user's explicit T-B04 single-server fixed harmless probe authorization",
    "scope": "Only bundled probe.py; no arbitrary repository code or workflows",
    "independent_review": "Separate non-author AI technical review required; no human D signature asserted",
}
MAX_FILE_BYTES = 1024 * 1024


class AdmissionError(ValueError):
    """Missing, unknown or changed admission material; fail closed."""


def _exact_object(value, fields, what):
    if type(value) is not dict or set(value) != set(fields):
        raise AdmissionError(f"{what}: missing or additional fields")


def _digest(value, what, length=64):
    if type(value) is not str or re.fullmatch(r"[0-9a-f]{%d}" % length, value) is None:
        raise AdmissionError(f"{what}: invalid lowercase digest")


def _root(root):
    candidate = Path(root) if root is not None else Path(__file__).absolute().parent
    candidate = candidate.absolute()
    if candidate.resolve(strict=True) != candidate:
        raise AdmissionError("bundle root must not traverse symbolic links")
    if (candidate / "infra" / "runner").is_dir():
        candidate = candidate / "infra" / "runner"
        if candidate.resolve(strict=True) != candidate:
            raise AdmissionError("runner directory must not traverse symbolic links")
    if not candidate.is_dir():
        raise AdmissionError("bundle root is not a directory")
    return candidate


def _read_file(root, name, *, policy=False):
    if type(name) is not str or Path(name).name != name or name in {"", ".", ".."}:
        raise AdmissionError("only fixed files in the bundle directory may be read")
    directory_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    file_fd = None
    try:
        file_fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory_fd)
        metadata = os.fstat(file_fd)
        if not stat.S_ISREG(metadata.st_mode):
            raise AdmissionError(f"{name}: not a regular file")
        if metadata.st_mode & 0o022:
            raise AdmissionError(f"{name}: group/world writable material")
        if policy and metadata.st_nlink != 1:
            raise AdmissionError("admission policy must not have additional hard links")
        if metadata.st_size > MAX_FILE_BYTES:
            raise AdmissionError(f"{name}: material exceeds size bound")
        with os.fdopen(file_fd, "rb") as stream:
            file_fd = None
            data = stream.read(MAX_FILE_BYTES + 1)
        if len(data) > MAX_FILE_BYTES:
            raise AdmissionError(f"{name}: material exceeds size bound")
        return data
    except OSError as exc:
        raise AdmissionError(f"{name}: material unavailable ({exc.__class__.__name__})") from None
    finally:
        if file_fd is not None:
            os.close(file_fd)
        os.close(directory_fd)


def _unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise AdmissionError("duplicate JSON key")
        result[key] = value
    return result


def _parse_json(raw):
    try:
        return json.loads(raw, object_pairs_hook=_unique_json_object)
    except (ValueError, UnicodeError) as exc:
        raise AdmissionError(f"invalid admission JSON ({exc.__class__.__name__})") from None


def _validate_policy(policy):
    _exact_object(policy, POLICY_FIELDS, "policy")
    if type(policy["version"]) is not str or policy["version"] != VERSION:
        raise AdmissionError("unknown admission policy version")
    if type(policy["repository_url"]) is not str or policy["repository_url"] != REPOSITORY_URL:
        raise AdmissionError("unapproved policy repository")
    _digest(policy["source_commit"], "policy source_commit", 40)
    _exact_object(policy["workflow"], {"path", "sha256"}, "policy workflow")
    if type(policy["workflow"]["path"]) is not str or policy["workflow"]["path"] != WORKFLOW:
        raise AdmissionError("only the fixed probe workflow is approved")
    _digest(policy["workflow"]["sha256"], "workflow SHA256")
    _exact_object(policy["configuration"], CONFIGURATIONS, "configuration")
    for name, digest in policy["configuration"].items():
        _digest(digest, name)
    _exact_object(policy["review"], REVIEW, "review provenance")
    if policy["review"] != REVIEW:
        raise AdmissionError("review provenance does not match the bounded authorization")
    return policy


def reviewed_descriptor(policy):
    """Return the one accepted descriptor without granting new permission."""
    _validate_policy(policy)
    return {
        "repository_url": policy["repository_url"],
        "source_commit": policy["source_commit"],
        "workflow_sha256": policy["workflow"]["sha256"],
        "config_sha256": dict(policy["configuration"]),
        "fork": False,
    }


def load_policy(policy_path=None, root=None):
    bundle = _root(root)
    path = Path(policy_path) if policy_path is not None else bundle / "admission-policy.json"
    if not path.is_absolute():
        path = bundle / path
    if path.parent != bundle:
        raise AdmissionError("admission policy must be in the trusted bundle directory")
    raw = _read_file(bundle, path.name, policy=True)
    return _validate_policy(_parse_json(raw))


def admit(descriptor, policy_path=None, root=None):
    """Validate exact descriptor and real bundle bytes before creating a job.

    ``root`` may be the runner bundle directory or the repository root.  It is
    a trusted controller setting, never a submitted descriptor field.
    """
    bundle = _root(root)
    policy = load_policy(policy_path, bundle)
    _exact_object(descriptor, DESCRIPTOR_FIELDS, "descriptor")
    if type(descriptor["fork"]) is not bool or descriptor["fork"] is not False:
        raise AdmissionError("fork jobs are forbidden")
    if type(descriptor["repository_url"]) is not str or descriptor["repository_url"] != REPOSITORY_URL:
        raise AdmissionError("unapproved repository URL")
    _digest(descriptor["source_commit"], "descriptor source_commit", 40)
    _digest(descriptor["workflow_sha256"], "descriptor workflow SHA256")
    _exact_object(descriptor["config_sha256"], CONFIGURATIONS, "descriptor configuration")
    for name, digest in descriptor["config_sha256"].items():
        _digest(digest, f"descriptor {name}")
    if descriptor != reviewed_descriptor(policy):
        raise AdmissionError("descriptor differs from the reviewed fixed input")
    artifacts = {WORKFLOW: policy["workflow"]["sha256"], **policy["configuration"]}
    for name, expected in artifacts.items():
        actual = hashlib.sha256(_read_file(bundle, name)).hexdigest()
        if actual != expected:
            raise AdmissionError(f"{name}: source/configuration drift")
    serialized = json.dumps(policy, sort_keys=True, separators=(",", ":")).encode()
    return {
        "admitted": True,
        "scope": "T-B04 fixed harmless probe only",
        "repository_url": REPOSITORY_URL,
        "source_commit": policy["source_commit"],
        "workflow_sha256": policy["workflow"]["sha256"],
        "config_sha256": dict(policy["configuration"]),
        "admission_policy_sha256": hashlib.sha256(serialized).hexdigest(),
        "human_D_approval": False,
    }


def seal_policy(source_commit, root=None):
    """Build a reproducible policy from explicit reviewed bytes, without writing."""
    _digest(source_commit, "source_commit", 40)
    bundle = _root(root)
    policy = {
        "version": VERSION,
        "repository_url": REPOSITORY_URL,
        "source_commit": source_commit,
        "workflow": {
            "path": WORKFLOW,
            "sha256": hashlib.sha256(_read_file(bundle, WORKFLOW)).hexdigest(),
        },
        "configuration": {
            name: hashlib.sha256(_read_file(bundle, name)).hexdigest()
            for name in CONFIGURATIONS
        },
        "review": dict(REVIEW),
    }
    return _validate_policy(policy)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).absolute().parent)
    parser.add_argument("--seal", action="store_true", help="seal reviewed fixed bundle; never run in a job")
    parser.add_argument("--source-commit", help="explicit reviewed code SHA; --seal defaults to current git HEAD")
    parser.add_argument("--descriptor", type=Path, help="validate an explicit submitted JSON descriptor")
    args = parser.parse_args(argv)
    try:
        if args.seal:
            if args.descriptor is not None:
                raise AdmissionError("--seal and --descriptor are mutually exclusive")
            bundle = _root(args.root)
            source = args.source_commit
            if source is None:
                source = subprocess.check_output(
                    ["git", "-C", str(bundle), "rev-parse", "HEAD"], text=True,
                ).strip()
            policy = seal_policy(source, bundle)
            path = bundle / "admission-policy.json"
            if path.exists() or path.is_symlink():
                metadata = path.lstat()
                if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
                    raise AdmissionError("refusing to replace a linked or nonregular policy")
            temporary = None
            try:
                fd, temporary = tempfile.mkstemp(prefix=".admission-seal-", dir=bundle)
                with os.fdopen(fd, "w") as stream:
                    stream.write(json.dumps(policy, indent=2, ensure_ascii=False) + "\n")
                    stream.flush()
                    os.fsync(stream.fileno())
                os.chmod(temporary, 0o644)
                os.replace(temporary, path)
                temporary = None
            finally:
                if temporary is not None:
                    Path(temporary).unlink(missing_ok=True)
            result = {"sealed": True, "source_commit": source, "policy_path": str(path)}
        else:
            if args.source_commit is not None:
                raise AdmissionError("--source-commit is only valid with --seal")
            descriptor = (_parse_json(args.descriptor.read_bytes()) if args.descriptor
                          else reviewed_descriptor(load_policy(root=args.root)))
            result = admit(descriptor, root=args.root)
        print(json.dumps(result, sort_keys=True))
        return 0
    except (AdmissionError, OSError, subprocess.SubprocessError) as exc:
        print(json.dumps({"admitted": False, "error": str(exc)}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
