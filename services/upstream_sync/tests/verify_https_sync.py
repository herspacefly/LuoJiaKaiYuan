"""API -> durable queue -> worker -> verified HTTPS -> real isolated Gitea.
The upstream is a private local GitHub protocol fixture, not github.com.
"""

import base64
import json
from pathlib import Path
import time
from unittest.mock import patch
from cryptography.fernet import Fernet
from services.repository_import import service as importer
from services.repository_import.tests.verify_https_gitea import fixture, command
from services.upstream_sync.api import create_app
from services.upstream_sync import git_sync
from services.upstream_sync.worker import run_one


def verify():
    checks = []

    def check(name, value):
        checks.append({"id": name, "result": "PASS" if value else "FAIL"})
        if not value:
            raise RuntimeError(name)

    receipt = {}
    with fixture(login_receipt=receipt) as (
        root,
        https,
        ca,
        source_token,
        target_token,
        source,
        seen,
        api,
        source_status,
        target_refs,
    ):
        target_token = receipt["worker_token"]
        source_url = "https://github.com/fixture/private.git"
        name = "sync-target"
        created = api(
            "POST", "/user/repos", {"name": name, "private": True, "auto_init": False}
        )
        jobs = root / "sync-jobs"
        jobs.mkdir(mode=0o700)
        original = importer._run
        commands = []

        def transport(cmd, env, timeout):
            commands.append(list(cmd))
            return original(
                [https + "/source.git" if x == source_url else x for x in cmd],
                env,
                timeout,
            )

        with patch.object(importer, "_run", side_effect=transport):
            seed = importer.import_repository(
                source_url,
                source_token,
                "importer/" + name,
                platform_url=https,
                target_username="importer",
                target_token=target_token,
                ca_file=ca,
                work_root=jobs,
                timeout=30,
            )
        check("seed-private-target", seed["ok"])
        for _ in range(60):
            repo = api("GET", "/repos/importer/" + name)
            if not repo["empty"]:
                break
            time.sleep(0.2)
        check("native-gitea-repository-ready", not repo["empty"])
        rid = created["id"]
        registry = {str(rid): {"url": source_url, "branch": "main"}}
        app = create_app(
            {
                "public_origin": https,
                "gitea_origin": https,
                "ca_file": ca,
                "encryption_key": Fernet.generate_key(),
                "state_dir": str(root / "sync-queue"),
                "work_root": str(jobs),
                "upstreams": registry,
                "command_timeout": 30,
                "total_timeout": 180,
            }
        )
        client = app.test_client()
        queue = app.extensions["sync"]["queue"]
        headers = {
            "Authorization": "Bearer " + target_token,
            "Origin": https,
            "Idempotency-Key": "sync-request-key-clean",
        }

        def route(method, path, **kwargs):
            return client.open(
                path, method=method, base_url=https, headers=headers, **kwargs
            )

        def git(*args, data=None):
            return command(["git", "--git-dir=" + str(source), *args], data)

        original_blob = git("rev-parse", "main:README.md")

        def upstream_commit(readme, extra=False):
            blob = git("hash-object", "-w", "--stdin", data=readme)
            entries = f"100644 blob {blob}\tREADME.md\n"
            if extra:
                other = git("hash-object", "-w", "--stdin", data=b"upstream addition\n")
                entries += f"100644 blob {other}\tupstream.txt\n"
            tree = git("mktree", data=entries.encode())
            parent = git("rev-parse", "main")
            oid = command(
                [
                    "git",
                    "-c",
                    "user.name=Upstream",
                    "-c",
                    "user.email=u@example.invalid",
                    "--git-dir=" + str(source),
                    "commit-tree",
                    tree,
                    "-p",
                    parent,
                ],
                b"upstream commit\n",
            )
            git("update-ref", "refs/heads/main", oid)

        api(
            "POST",
            "/repos/importer/" + name + "/contents/local.txt",
            {
                "content": base64.b64encode(b"platform history\n").decode(),
                "message": "platform change",
                "branch": "main",
            },
        )
        upstream_commit(b"fixture README data\n", extra=True)
        response = route(
            "POST",
            "/api/repos/" + str(rid) + "/sync",
            json={"upstream_token": source_token, "upstream_host": "github.com"},
        )
        check("authenticated-api-returns-task-immediately", response.status_code == 202)
        task = response.json["task_id"]
        path = "/api/tasks/" + task + "/status"
        check(
            "queued-status-before-consumer",
            route("GET", path).json["status"] == "Queued",
        )
        with patch.object(git_sync, "_run", side_effect=transport):
            run_one(app)
        state = route("GET", path).json
        check("worker-and-polling-status-succeed", state["status"] == "Succeeded")
        local = api("GET", "/repos/importer/" + name + "/contents/local.txt")
        remote = api("GET", "/repos/importer/" + name + "/contents/upstream.txt")
        check(
            "both-histories-available-on-real-gitea",
            base64.b64decode(local["content"]) == b"platform history\n"
            and base64.b64decode(remote["content"]) == b"upstream addition\n",
        )
        check(
            "terminal-task-credentials-scrubbed", queue.get(task)["credentials"] is None
        )
        original_file = api("GET", "/repos/importer/" + name + "/contents/README.md")
        api(
            "PUT",
            "/repos/importer/" + name + "/contents/README.md",
            {
                "content": base64.b64encode(b"platform edit\n").decode(),
                "sha": original_file["sha"],
                "message": "platform edits same line",
                "branch": "main",
            },
        )
        upstream_commit(b"upstream conflicting edit\n", extra=True)
        before = target_refs(name)
        commands.clear()
        headers["Idempotency-Key"] = "sync-request-key-conflict"
        response = route(
            "POST",
            "/api/repos/" + str(rid) + "/sync",
            json={"upstream_token": source_token, "upstream_host": "github.com"},
        )
        task = response.json["task_id"]
        with patch.object(git_sync, "_run", side_effect=transport):
            run_one(app)
        state = route("GET", "/api/tasks/" + task + "/status").json
        check(
            "conflict-status-failed-and-friendly",
            state["status"] == "Failed"
            and state["code"] == "MERGE_CONFLICT"
            and "发生冲突" in state["message"],
        )
        check(
            "native-merge-abort-executed",
            any("merge" in cmd and "--abort" in cmd for cmd in commands),
        )
        check("conflict-never-pushes", not any("push" in cmd for cmd in commands))
        check("real-platform-refs-unchanged-on-conflict", target_refs(name) == before)
        check("workspaces-cleaned", list(jobs.iterdir()) == [])
        check(
            "no-upstream-credential-forwarded-to-platform",
            "target_wrong_credential" not in seen
            and "platform_credential_to_source" not in seen,
        )
    return {
        "result": "PASS",
        "scope": "actual API/queue/worker + private HTTPS source fixture + locked real Gitea; not live GitHub or real browser",
        "checks": checks,
        "cleanup": "PASS",
    }


if __name__ == "__main__":
    try:
        print(json.dumps(verify(), indent=2))
    except Exception as error:
        print(
            json.dumps(
                {
                    "result": "FAIL",
                    "error_type": type(error).__name__,
                    "check": (
                        str(error)
                        if isinstance(error, RuntimeError)
                        else "fixture or transport"
                    ),
                }
            )
        )
        raise SystemExit(1)
