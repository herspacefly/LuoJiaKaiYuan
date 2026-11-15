"""Install and verify the platform-owned T-B08 receive hooks.

Run only while every write entry is closed. The command touches two names under
``hooks/pre-receive.d`` and never rewrites Gitea's generated delegate or native
hook. A new repository is not eligible for first write until ``verify`` passes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile


HOOK_NAME = "50-luojia-b08-receive"
SENTINEL_NAME = "00-luojia-b08-sentinel"
PLACEHOLDER = "__B08_HOOK_SHA256__"
GIT_CONFIG = {
    "receive.fsckObjects": "true",
    "receive.maxInputSize": "536870912",
    "transfer.fsckObjects": "true",
}


class Refused(Exception):
    pass


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def render(hook_source: Path, sentinel_source: Path) -> tuple[bytes, bytes]:
    hook = hook_source.read_bytes()
    sentinel = sentinel_source.read_text()
    if not hook.startswith(b"#!/bin/sh\n") or sentinel.count(PLACEHOLDER) != 1:
        raise Refused("SOURCE_FORMAT")
    rendered = sentinel.replace(PLACEHOLDER, sha(hook)).encode()
    return hook, rendered


def repositories(root: Path) -> list[Path]:
    root = root.resolve(strict=True)
    result = []
    for owner in sorted(root.iterdir()):
        if owner.is_symlink() or not owner.is_dir():
            continue
        for repo in sorted(owner.iterdir()):
            if repo.name.endswith(".git") and repo.is_dir() and not repo.is_symlink():
                result.append(repo)
    return result


def _atomic(path: Path, raw: bytes):
    path.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".b08-", dir=path.parent)
    try:
        os.fchmod(fd, 0o555)
        with os.fdopen(fd, "wb", closefd=True) as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except BaseException:
        try:
            os.close(fd)
        except OSError:
            pass
        Path(temporary).unlink(missing_ok=True)
        raise


def _git_config(repo: Path, key: str, value: str | None = None) -> str:
    args = ["git", "--git-dir=" + str(repo), "config"]
    if value is None:
        args.extend(["--get", key])
    else:
        args.extend([key, value])
    result = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            timeout=10, check=False, env={"PATH": "/usr/bin:/bin", "HOME": "/tmp",
                            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"})
    if result.returncode != 0:
        raise Refused("GIT_CONFIG_FAILED:" + key)
    return result.stdout.decode().strip()


def sync_repo(repo: Path, hook: bytes, sentinel: bytes):
    delegate = repo / "hooks/pre-receive"
    directory = repo / "hooks/pre-receive.d"
    if (repo.is_symlink() or not repo.is_dir() or not delegate.is_file()
            or delegate.is_symlink() or not stat.S_IMODE(delegate.stat().st_mode) & 0o111):
        raise Refused("GITEA_DELEGATE_MISSING:" + str(repo))
    _atomic(directory / HOOK_NAME, hook)
    _atomic(directory / SENTINEL_NAME, sentinel)
    for key, value in GIT_CONFIG.items():
        _git_config(repo, key, value)


def verify_repo(repo: Path, hook: bytes, sentinel: bytes) -> dict:
    values = {}
    for name, expected in ((HOOK_NAME, hook), (SENTINEL_NAME, sentinel)):
        path = repo / "hooks/pre-receive.d" / name
        if path.is_symlink() or not path.is_file() or stat.S_IMODE(path.stat().st_mode) != 0o555:
            raise Refused("HOOK_MISSING_OR_MODE:" + str(repo / name))
        raw = path.read_bytes()
        if raw != expected:
            raise Refused("HOOK_DRIFT:" + str(repo / name))
        values[name] = sha(raw)
    config = {key: _git_config(repo, key) for key in GIT_CONFIG}
    if config != GIT_CONFIG:
        raise Refused("GIT_CONFIG_DRIFT:" + str(repo))
    values["git_config"] = config
    return values


def run(action: str, root: Path, hook_source: Path, sentinel_source: Path) -> dict:
    hook, sentinel = render(hook_source, sentinel_source)
    repos = repositories(root)
    if not repos:
        raise Refused("NO_REPOSITORIES")
    if action == "sync":
        for repo in repos:
            sync_repo(repo, hook, sentinel)
    details = {str(repo): verify_repo(repo, hook, sentinel) for repo in repos}
    return {
        "version": "tb08-hook-inventory-v1",
        "action": action,
        "result": "PASS",
        "repository_count": len(repos),
        "hook_sha256": sha(hook),
        "sentinel_sha256": sha(sentinel),
        "repositories": details,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("sync", "verify"))
    parser.add_argument("--repository-root", required=True, type=Path)
    parser.add_argument("--hook", type=Path, default=Path(__file__).with_name("b08_hook.sh"))
    parser.add_argument("--sentinel", type=Path, default=Path(__file__).with_name("b08_sentinel.sh"))
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    try:
        result = run(args.action, args.repository_root, args.hook, args.sentinel)
    except (Refused, OSError) as error:
        raise SystemExit("B08_HOOKS_REFUSED:" + str(error)) from None
    raw = json.dumps(result, sort_keys=True, indent=2) + "\n"
    if args.report:
        if args.report.exists() or args.report.is_symlink():
            raise SystemExit("B08_REPORT_EXISTS")
        args.report.write_text(raw)
    print(raw, end="")


if __name__ == "__main__":
    main()
