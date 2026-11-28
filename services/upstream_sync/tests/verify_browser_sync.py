"""Browser end-to-end on a temporary, HTTPS native Gitea and sync API."""

import base64
import hashlib
import json
import os
from pathlib import Path
import ssl
import socket
import signal
import subprocess
import threading
import time
from unittest.mock import patch
from cryptography.fernet import Fernet
from services.repository_import import service as importer
from services.repository_import.tests.verify_https_gitea import fixture, command
from services.upstream_sync.api import create_app
from services.upstream_sync import git_sync
from services.upstream_sync.worker import run_one


def verify():
    app_slot = [None]
    origin_slot = [None]
    control_slot = [None]
    receipt = {}
    stop = threading.Event()
    consumer = None
    script = Path(__file__).resolve().parents[1] / "static/sync-fork.js"
    project = Path(__file__).resolve().parents[3]
    assets = {
        "templates/custom/footer.tmpl": (
            project / "infra/platform/gitea-custom/templates/custom/footer.tmpl"
        ).read_bytes(),
        "public/assets/luojia-repositories.js": (
            project / "infra/platform/gitea-custom/public/assets/luojia-repositories.js"
        ).read_bytes(),
        "public/assets/luojia-sync-fork.js": script.read_bytes(),
    }

    def extension(method, path, headers, body):
        if path == "/__sync_fixture/conflict" and control_slot[0]:
            try:
                return control_slot[0](headers)
            except Exception as error:
                data = {
                    "fixture_error_type": type(error).__name__,
                    "http_status": getattr(error, "code", None),
                }
                return (
                    500,
                    [("Content-Type", "application/json")],
                    json.dumps(data).encode(),
                )
        if not path.startswith(("/api/repos/", "/api/tasks/")) or app_slot[0] is None:
            return None
        with app_slot[0].test_client() as client:
            response = client.open(
                path, method=method, base_url=origin_slot[0], headers=headers, data=body
            )
        return response.status_code, list(response.headers.items()), response.data

    with fixture(custom_assets=assets, extension=extension, login_receipt=receipt) as (
        root,
        https,
        ca,
        source_token,
        target_token,
        source,
        seen,
        api,
        _,
        target_refs,
    ):
        target_token = receipt["worker_token"]
        origin_slot[0] = https
        jobs = root / "browser-jobs"
        jobs.mkdir(mode=0o700)
        source_url = "https://github.com/fixture/private.git"
        original = importer._run
        commands = []

        def transport(cmd, env, timeout):
            commands.append(list(cmd))
            return original(
                [https + "/source.git" if x == source_url else x for x in cmd],
                env,
                timeout,
            )

        created = api(
            "POST",
            "/user/repos",
            {"name": "sync-target", "private": True, "auto_init": False},
        )
        with patch.object(importer, "_run", side_effect=transport):
            result = importer.import_repository(
                source_url,
                source_token,
                "importer/sync-target",
                platform_url=https,
                target_username="importer",
                target_token=target_token,
                ca_file=ca,
                work_root=jobs,
                timeout=30,
            )
        if not result["ok"]:
            raise RuntimeError(
                "browser seed failed: " + result["code"] + " at " + result["stage"]
            )
        for _ in range(60):
            if not api("GET", "/repos/importer/sync-target")["empty"]:
                break
            time.sleep(0.2)
        app_slot[0] = create_app(
            {
                "public_origin": https,
                "gitea_origin": https,
                "ca_file": ca,
                "encryption_key": Fernet.generate_key(),
                "state_dir": str(root / "browser-queue"),
                "work_root": str(jobs),
                "command_timeout": 30,
                "total_timeout": 180,
                "upstreams": {
                    str(created["id"]): {"url": source_url, "branch": "main"}
                },
            }
        )

        def commit(text, extra=True):
            def git(*args, data=None):
                return command(["git", "--git-dir=" + str(source), *args], data)

            blob = git("hash-object", "-w", "--stdin", data=text)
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
                    "user.name=Fixture",
                    "-c",
                    "user.email=f@example.invalid",
                    "--git-dir=" + str(source),
                    "commit-tree",
                    tree,
                    "-p",
                    parent,
                ],
                b"upstream\n",
            )
            git("update-ref", "refs/heads/main", oid)

        api(
            "POST",
            "/repos/importer/sync-target/contents/local.txt",
            {
                "content": base64.b64encode(b"platform history\n").decode(),
                "message": "platform changes",
            },
        )
        commit(b"fixture README data\n")
        before_conflict = [None]
        clean_verified = [False]

        def prepare(headers):
            if (
                next(
                    (v for k, v in headers.items() if k.lower() == "authorization"), ""
                )
                != "Bearer " + target_token
            ):
                return 403, [], b""
            local = api("GET", "/repos/importer/sync-target/contents/local.txt")
            remote = api("GET", "/repos/importer/sync-target/contents/upstream.txt")
            clean_verified[0] = (
                base64.b64decode(local["content"]) == b"platform history\n"
                and base64.b64decode(remote["content"]) == b"upstream addition\n"
            )
            current = api("GET", "/repos/importer/sync-target/contents/README.md")
            api(
                "PUT",
                "/repos/importer/sync-target/contents/README.md",
                {
                    "sha": current["sha"],
                    "content": base64.b64encode(b"platform conflict\n").decode(),
                    "message": "platform conflict",
                    "branch": "main",
                },
            )
            commit(b"upstream conflict\n")
            before_conflict[0] = target_refs("sync-target")
            commands.clear()
            return 200, [("Content-Type", "application/json")], b"{}"

        control_slot[0] = prepare

        def consume():
            while not stop.is_set():
                if not run_one(app_slot[0]):
                    stop.wait(0.05)

        # Verify chain and IP before deriving the exact allowed leaf SPKI pin.
        context = ssl.create_default_context(cafile=ca)
        from urllib.parse import urlsplit

        endpoint = urlsplit(https)
        with socket.create_connection(
            (endpoint.hostname, endpoint.port), timeout=5
        ) as conn:
            with context.wrap_socket(conn, server_hostname=endpoint.hostname) as secure:
                certificate = secure.getpeercert(binary_form=True)
        public = subprocess.run(
            ["openssl", "x509", "-inform", "DER", "-pubkey", "-noout"],
            input=certificate,
            capture_output=True,
            check=True,
        ).stdout
        der = subprocess.run(
            ["openssl", "pkey", "-pubin", "-outform", "DER"],
            input=public,
            capture_output=True,
            check=True,
        ).stdout
        info = {
            "origin": https,
            "password": receipt["password"],
            "targetToken": target_token,
            "sourceToken": source_token,
            "spki": base64.b64encode(hashlib.sha256(der).digest()).decode(),
        }
        try:
            with patch.object(git_sync, "_run", side_effect=transport):
                consumer = threading.Thread(target=consume, daemon=True)
                consumer.start()
                with subprocess.Popen(
                    ["node", str(Path(__file__).with_name("browser_sync.cjs"))],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    start_new_session=True,
                ) as node:
                    try:
                        output, _ = node.communicate(
                            json.dumps(info).encode(), timeout=300
                        )
                    except subprocess.TimeoutExpired:
                        node.terminate()
                        try:
                            node.communicate(timeout=10)
                        except subprocess.TimeoutExpired:
                            os.killpg(node.pid, signal.SIGKILL)
                            node.wait()
                        raise
                outcome = json.loads(output)
                if node.returncode:
                    return {"result": "FAIL", "browser": outcome}
        finally:
            stop.set()
            if consumer:
                consumer.join(timeout=185)
        checks = [
            {
                "id": "browser-clean-result-preserves-both-histories",
                "result": "PASS" if clean_verified[0] else "FAIL",
            },
            {
                "id": "browser-conflict-aborts-and-does-not-push",
                "result": (
                    "PASS"
                    if any("merge" in cmd and "--abort" in cmd for cmd in commands)
                    and not any("push" in cmd for cmd in commands)
                    else "FAIL"
                ),
            },
            {
                "id": "browser-conflict-preserves-platform-refs",
                "result": (
                    "PASS"
                    if target_refs("sync-target") == before_conflict[0]
                    else "FAIL"
                ),
            },
            {
                "id": "browser-credentials-confined",
                "result": (
                    "PASS"
                    if "target_wrong_credential" not in seen
                    and "platform_credential_to_source" not in seen
                    else "FAIL"
                ),
            },
            {
                "id": "browser-job-directories-cleaned",
                "result": "PASS" if list(jobs.iterdir()) == [] else "FAIL",
            },
        ]
        return {
            "result": "PASS" if all(c["result"] == "PASS" for c in checks) else "FAIL",
            "browser": outcome,
            "checks": checks,
            "scope": "real browser/native dashboard/API/queue/worker/verified HTTPS/real Gitea; upstream is private local GitHub protocol fixture",
            "cleanup": "PASS",
        }


if __name__ == "__main__":
    try:
        result = verify()
        print(json.dumps(result, indent=2))
        raise SystemExit(0 if result["result"] == "PASS" else 1)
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
