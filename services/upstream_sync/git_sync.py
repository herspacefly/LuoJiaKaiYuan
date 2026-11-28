"""Git data operations in a disposable checkout; never touch platform bare paths."""

import os
from pathlib import Path
import re
import shutil
import tempfile
import time
from urllib.parse import urlsplit

from services.repository_import.service import _run, _Failure, _classify, redact


class SyncError(Exception):
    def __init__(self, code, detail=""):
        self.code, self.detail = code, detail
        super().__init__(code)


def branch(value):
    if (
        not isinstance(value, str)
        or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_./-]{0,199}", value)
        or any(x in value for x in ["..", "//", "@{"])
        or value.endswith(("/", ".", ".lock"))
    ):
        raise SyncError("INVALID_BRANCH")
    return value


def upstream_url(value, hosts):
    if not isinstance(value, str) or len(value) > 2048:
        raise SyncError("INVALID_UPSTREAM")
    try:
        p = urlsplit(value)
        if (
            p.scheme != "https"
            or p.hostname not in hosts
            or p.port not in (None, 443)
            or p.username
            or p.password
            or p.query
            or p.fragment
            or not re.fullmatch(r"(?:/[A-Za-z0-9_.-]{1,100}){2,10}", p.path)
            or (
                p.hostname in ("github.com", "codeberg.org")
                and len(p.path.strip("/").split("/")) != 2
            )
            or ".." in p.path
            or any(c.isspace() for c in value)
        ):
            raise ValueError()
    except ValueError:
        raise SyncError("INVALID_UPSTREAM") from None
    return value


def synchronize(
    *,
    origin,
    upstream,
    target_branch,
    upstream_branch,
    login,
    email,
    platform_token,
    upstream_token="",
    upstream_username="x-access-token",
    ca_file=None,
    work_root=None,
    command_timeout=300,
    total_timeout=1800,
    progress=lambda phase: None,
    before_push=lambda: None
):
    """origin/upstream come from authenticated metadata/server registry, never a URL body.

    Identity controls merge authorship, not authorization. Separate HTTPS PATs are
    supplied through ASKPASS process environments; no token enters argv/config.
    """
    stage = "prepare"
    changed = False
    temporary = None
    detail = ""
    code = "OK"
    head = None
    secrets = (
        platform_token,
        upstream_token,
        login + ":" + platform_token,
        upstream_username + ":" + upstream_token,
    )
    deadline = time.monotonic() + total_timeout
    try:
        branch(target_branch)
        if upstream_branch is not None:
            branch(upstream_branch)
        for value in [login, email, upstream_username]:
            if not value or len(value) > 254 or any(ord(c) < 32 for c in value):
                raise SyncError("INVALID_IDENTITY")
        git = shutil.which("git")
        if not git:
            raise SyncError("GIT_NOT_INSTALLED")
        temporary = tempfile.TemporaryDirectory(prefix="sync-", dir=work_root)
        root = Path(temporary.name)
        home = root / "home"
        home.mkdir(mode=0o700)
        checkout = root / "checkout"  # Physical path belongs only to this job.
        env = {
            "PATH": os.defpath,
            "HOME": str(home),
            "LC_ALL": "C",
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_ASKPASS": str(
                Path(__file__).resolve().parents[1] / "repository_import/askpass.py"
            ),
        }
        flags = [
            "-c",
            "credential.helper=",
            "-c",
            "core.hooksPath=/dev/null",
            "-c",
            "protocol.allow=never",
            "-c",
            "protocol.https.allow=always",
            "-c",
            "http.followRedirects=false",
            "-c",
            "http.sslVerify=true",
            "-c",
            "submodule.recurse=false",
            "-c",
            "commit.gpgSign=false",
            "-c",
            "fetch.fsckObjects=true",
            "-c",
            "transfer.fsckObjects=true",
        ]
        if ca_file:
            flags += ["-c", "http.sslCAInfo=" + str(Path(ca_file).resolve())]

        def run(args, credential=None, check=True, local=True):
            remaining = min(command_timeout, deadline - time.monotonic())
            if remaining <= 0:
                raise SyncError("TIMEOUT")
            who, token = credential or ("", "")
            command = [git, *flags, *(["-C", str(checkout)] if local else []), *args]
            try:
                status, out, err = _run(
                    command,
                    dict(env, LJ_GIT_USERNAME=who, LJ_GIT_TOKEN=token),
                    remaining,
                )
            except _Failure as e:
                raise SyncError(e.code) from None
            if check and status:
                diagnostic = err + "\n" + out
                code = _classify(diagnostic, stage)
                if (
                    credential == source_credential
                    and not upstream_token
                    and "could not read" in diagnostic.lower()
                ):
                    code = "UPSTREAM_AUTH_REQUIRED"
                raise SyncError(code, diagnostic)
            return status, out.strip(), err

        def phase(value):
            nonlocal stage
            stage = value
            progress(value)

        target_credential = (login, platform_token)
        source_credential = (upstream_username, upstream_token)
        phase("clone")
        run(
            [
                "clone",
                "--no-checkout",
                "--single-branch",
                "--branch",
                target_branch,
                "--no-recurse-submodules",
                "--",
                origin,
                str(checkout),
            ],
            target_credential,
            local=False,
        )
        # Identity is for merge commits. It never grants permission to push.
        run(["config", "user.name", login])
        run(["config", "user.email", email])
        run(["checkout", "-B", target_branch, "origin/" + target_branch])
        old = run(["rev-parse", "HEAD"])[1]
        phase("fetch")
        remotes = run(["remote"])[1].splitlines()
        run(
            ["remote", "set-url", "upstream", upstream]
            if "upstream" in remotes
            else ["remote", "add", "upstream", upstream]
        )
        run(
            ["fetch", "--no-tags", "--no-recurse-submodules", "upstream"],
            source_credential,
        )
        if upstream_branch is None:
            advertised = run(
                ["ls-remote", "--symref", "upstream", "HEAD"], source_credential
            )[1]
            match = re.search(r"^ref: refs/heads/([^\s]+)\s+HEAD$", advertised, re.M)
            if match:
                upstream_branch = branch(match.group(1))
            else:
                candidates = run(
                    [
                        "for-each-ref",
                        "--format=%(refname:short)",
                        "refs/remotes/upstream/",
                    ]
                )[1].splitlines()
                upstream_branch = next(
                    (
                        name
                        for name in ["main", "master"]
                        if "upstream/" + name in candidates
                    ),
                    None,
                )
                if upstream_branch is None:
                    raise SyncError("UPSTREAM_BRANCH_UNKNOWN")
        phase("merge")
        status, _, error = run(
            ["merge", "--no-edit", "--no-gpg-sign", "upstream/" + upstream_branch],
            check=False,
        )
        if status:
            conflicted = bool(run(["diff", "--name-only", "--diff-filter=U"])[1])
            # Abort immediately on conflict; restore the job checkout, not live storage.
            if (checkout / ".git/MERGE_HEAD").exists():
                try:
                    run(["merge", "--abort"])
                except SyncError:
                    raise SyncError("MERGE_ABORT_FAILED") from None
            if conflicted:
                raise SyncError("MERGE_CONFLICT", "发生冲突，需手动解决；合并已中止。")
            raise SyncError("MERGE_FAILED", error)
        head = run(["rev-parse", "HEAD"])[1]
        run(
            ["merge-base", "--is-ancestor", old, "HEAD"]
        )  # Never discard destination history.
        run(["fsck", "--full", "--strict"])
        phase("authorize_push")
        before_push()  # Recheck identity + write ACL immediately.
        if head != old:
            phase("push")
            changed = True
            # Exact old-OID lease rejects concurrent writes; ancestor check above
            # ensures this is still a fast-forward of the fetched platform branch.
            run(
                [
                    "push",
                    "--porcelain",
                    "--force-with-lease=refs/heads/" + target_branch + ":" + old,
                    "origin",
                    "HEAD:refs/heads/" + target_branch,
                ],
                target_credential,
            )
        phase("verify")
        actual = run(
            ["ls-remote", "--refs", "origin", "refs/heads/" + target_branch],
            target_credential,
        )[1]
        if not actual or actual.split()[0] != head:
            raise SyncError("TARGET_CHANGED")
        phase("done")
    except SyncError as e:
        code, detail = e.code, e.detail
    except Exception:
        code = "INTERNAL_ERROR"
    finally:
        if temporary:
            try:
                temporary.cleanup()
            except Exception:
                code = "CLEANUP_FAILED"
    return {
        "ok": code == "OK",
        "code": code,
        "phase": stage,
        "head": head if code == "OK" else None,
        "error_log": redact(detail, secrets)[-2000:],
        "target_may_have_changed": changed,
    }
