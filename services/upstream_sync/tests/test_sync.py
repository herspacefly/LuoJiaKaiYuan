import concurrent.futures
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch
from cryptography.fernet import Fernet
from services.upstream_sync.api import Gitea, create_app
from services.upstream_sync.git_sync import SyncError, synchronize, upstream_url
from services.upstream_sync.queue import Queue
from services.upstream_sync.worker import run_one
from services.repository_import.service import _run


class Authority:
    allowed = True

    def identity(self, token):
        if token not in ("actor1", "actor2"):
            raise SyncError("UNAUTHENTICATED")
        return {
            "id": int(token[-1]),
            "login": "writer",
            "email": "writer@example.invalid",
        }

    def authorized(self, token, rid, user=None):
        if token not in ("actor1", "actor2"):
            raise SyncError("UNAUTHENTICATED")
        if not self.allowed or rid != 1:
            raise SyncError("NOT_FOUND")
        return {
            "id": int(token[-1]),
            "login": "writer",
            "email": "writer@example.invalid",
        }, {"id": 1, "full_name": "owner/repo", "default_branch": "main"}

    def origin_url(self, repo):
        return "https://gitea.example/owner/repo.git"


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.authority = Authority()
        self.config = {
            "public_origin": "https://platform.example",
            "state_dir": str(self.root / "queue"),
            "work_root": str(self.root),
            "encryption_key": Fernet.generate_key(),
            "gitea": self.authority,
            "upstreams": {
                "1": {"url": "https://github.com/owner/repo.git", "branch": "main"}
            },
        }
        self.app = create_app(self.config)
        self.client = self.app.test_client()
        self.queue = self.app.extensions["sync"]["queue"]

    def tearDown(self):
        self.tmp.cleanup()

    def call(self, method, path, token="actor1", **kwargs):
        return self.client.open(
            path,
            method=method,
            base_url="https://platform.example",
            headers={
                "Authorization": "Bearer " + token,
                "Origin": "https://platform.example",
                "Idempotency-Key": "request-unique-key",
            },
            **kwargs
        )

    def submit(self):
        return self.call(
            "POST",
            "/api/repos/1/sync",
            json={"upstream_token": "source-secret", "upstream_host": "github.com"},
        )

    def test_auth_origin_and_no_arbitrary_urls(self):
        self.assertEqual(
            self.call(
                "POST", "/api/repos/1/sync", token="invalid", json={}
            ).status_code,
            401,
        )
        self.assertEqual(
            self.call("POST", "/api/repos/2/sync", json={}).status_code, 404
        )
        self.assertEqual(
            self.call(
                "POST", "/api/repos/1/sync", json={"upstream": "http://127.0.0.1"}
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(
                "/api/repos/1/sync",
                base_url="https://platform.example",
                headers={"Origin": "https://evil.example"},
                json={},
            ).status_code,
            403,
        )

    def test_persisted_queue_encrypted_secrets_and_idempotency(self):
        first = self.submit()
        self.assertEqual(first.status_code, 202)
        identifier = first.json["task_id"]
        self.assertEqual(self.submit().json["task_id"], identifier)
        row = self.queue.get(identifier)
        self.assertNotIn(b"source-secret", row["credentials"])
        self.assertNotEqual(row["request_key"], "request-unique-key")
        self.assertEqual(len(row["request_key"]), 64)
        self.assertNotIn(b"actor1", self.queue.path.read_bytes())
        restarted = Queue(self.config["state_dir"], self.config["encryption_key"])
        self.assertEqual(restarted.get(identifier)["state"], "Queued")

    def test_workbench_preview_rechecks_policy_and_push_permission(self):
        endpoint = "/api/repos/1/sync"
        self.assertEqual(self.call("GET", endpoint, token="invalid").status_code, 401)
        preview = self.call("GET", endpoint).json
        self.assertEqual(preview["upstream_url"], "https://github.com/owner/repo.git")
        self.assertEqual(preview["target_branch"], "main")
        self.app.extensions["sync"]["registry"]["1"]["branch"] = "other"
        stale = self.call("POST", endpoint, json={"expected_config": preview["expected_config"]})
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(stale.json["code"], "POLICY_CHANGED")
        current = self.call("GET", endpoint).json
        accepted = self.call("POST", endpoint, json={"expected_config": current["expected_config"]})
        self.assertEqual(accepted.status_code, 202)

    def test_workbench_grant_expiring_before_push_finishes_without_writing(self):
        now = int(time.time())
        accepted = self.call("POST", "/api/repos/1/sync", json={"grant_expires": now + 60})
        self.assertEqual(accepted.status_code, 202)

        def sync_with_expired_grant(**options):
            with patch("services.upstream_sync.worker.time.time", return_value=now + 61):
                options["before_push"]()
            self.fail("expired task reached push")

        with patch("services.upstream_sync.worker.synchronize", side_effect=sync_with_expired_grant):
            self.assertTrue(run_one(self.app))
        row = self.queue.get(accepted.json["task_id"])
        self.assertEqual((row["state"], row["code"]), ("Failed", "UNAUTHENTICATED"))
        self.assertIsNone(row["credentials"])

    def test_status_owner_and_revoked_write_acl(self):
        identifier = self.submit().json["task_id"]
        path = "/api/tasks/" + identifier + "/status"
        self.assertEqual(self.call("GET", path, token="actor2").status_code, 404)
        self.assertEqual(self.call("GET", path, token="invalid").status_code, 401)
        self.assertEqual(
            self.call(
                "GET", "/api/tasks/" + ("a" * 24) + "/status", token="invalid"
            ).status_code,
            401,
        )
        self.assertEqual(self.call("GET", path).status_code, 200)
        self.authority.allowed = False
        self.assertEqual(self.call("GET", path).status_code, 404)

    def test_duplicate_repo_and_single_worker_claim(self):
        self.submit()
        self.assertEqual(
            self.call("POST", "/api/repos/1/sync", token="actor2", json={}).status_code,
            409,
        )
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            jobs = list(pool.map(lambda _: self.queue.claim(60), range(4)))
        self.assertEqual(sum(job is not None for job in jobs), 1)

    def test_expired_worker_does_not_replay_and_scrubs_credentials(self):
        identifier = self.submit().json["task_id"]
        job = self.queue.claim(60)
        with self.queue.db() as db:
            db.execute("UPDATE tasks SET lease=0 WHERE id=?", (identifier,))
        row = self.queue.get(identifier)
        self.assertEqual(row["state"], "Failed")
        self.assertIsNone(row["credentials"])
        with self.assertRaises(SyncError):
            self.queue.progress(job, "push")
        self.assertIsNone(self.queue.claim(60))

    def test_worker_rechecks_acl_and_catches_failures(self):
        identifier = self.submit().json["task_id"]
        self.authority.allowed = False
        with patch("services.upstream_sync.worker.synchronize") as git:
            self.assertTrue(run_one(self.app))
            git.assert_not_called()
        row = self.queue.get(identifier)
        self.assertEqual(row["state"], "Failed")
        self.assertIsNone(row["credentials"])

    def test_git_failure_marks_failed_and_scrubs(self):
        identifier = self.submit().json["task_id"]
        with patch(
            "services.upstream_sync.worker.synchronize",
            side_effect=RuntimeError("source-secret"),
        ):
            run_one(self.app)
        row = self.queue.get(identifier)
        self.assertEqual(row["code"], "WORKER_ERROR")
        self.assertEqual(row["detail"], "worker exception: RuntimeError")
        self.assertIsNone(row["credentials"])

    def test_upstream_token_is_bound_to_its_host(self):
        result = self.call(
            "POST",
            "/api/repos/1/sync",
            json={"upstream_token": "source-secret", "upstream_host": "gitlab.com"},
        )
        self.assertEqual(result.json["code"], "CREDENTIAL_HOST_MISMATCH")
        self.assertIsNone(self.queue.claim(60))

    def test_malformed_source_credentials_rejected_before_queueing(self):
        for token in ("\ud800", "\x7f", "not-a-token-中文"):
            result = self.call(
                "POST",
                "/api/repos/1/sync",
                json={"upstream_token": token, "upstream_host": "github.com"},
            )
            self.assertEqual(result.status_code, 400)
            self.assertEqual(result.json["code"], "BAD_REQUEST")
        self.assertIsNone(self.queue.claim(60))

    def test_native_migration_original_url_is_discovered(self):
        config = dict(self.config)
        config["upstreams"] = {}
        original = self.authority.authorized

        def metadata(token, rid, user=None):
            actor, repo = original(token, rid)
            repo["original_url"] = "https://github.com/original/upstream.git"
            return actor, repo

        self.authority.authorized = metadata
        app = create_app(config)
        with app.test_client() as client:
            result = client.post(
                "/api/repos/1/sync",
                base_url="https://platform.example",
                headers={
                    "Authorization": "Bearer actor1",
                    "Origin": "https://platform.example",
                    "Idempotency-Key": "native-original-key",
                },
                json={},
            )
        self.assertEqual(result.status_code, 202)
        manifest = json.loads(self.queue.get(result.json["task_id"])["manifest"])
        self.assertEqual(
            manifest["upstream"]["url"], "https://github.com/original/upstream.git"
        )

    def test_worker_invokes_live_acl_check_again_before_push(self):
        identifier = self.submit().json["task_id"]

        def git(**kwargs):
            self.authority.allowed = False
            kwargs["before_push"]()

        with patch("services.upstream_sync.worker.synchronize", side_effect=git):
            run_one(self.app)
        row = self.queue.get(identifier)
        self.assertEqual(row["state"], "Failed")
        self.assertEqual(row["code"], "NOT_FOUND")
        self.assertIsNone(row["credentials"])

    def test_worker_interruption_is_terminal_and_scrubs_credentials(self):
        identifier = self.submit().json["task_id"]
        with patch(
            "services.upstream_sync.worker.synchronize", side_effect=KeyboardInterrupt
        ):
            with self.assertRaises(KeyboardInterrupt):
                run_one(self.app)
        row = self.queue.get(identifier)
        self.assertEqual(row["state"], "Failed")
        self.assertEqual(row["code"], "CANCELLED")
        self.assertIsNone(row["credentials"])
        self.assertFalse((self.root / identifier).exists())

    def test_multiple_process_style_initializers_share_one_schema(self):
        folder = self.root / "concurrent-queue"
        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            queues = list(
                pool.map(
                    lambda _: Queue(folder, self.config["encryption_key"]), range(8)
                )
            )
        self.assertEqual(len(queues), 8)
        with queues[0].db() as db:
            self.assertIn(
                "changed", {row[1] for row in db.execute("PRAGMA table_info(tasks)")}
            )

    def test_sensitive_policy_fields_rejected(self):
        config = dict(self.config)
        config["upstreams"] = {
            "1": {"url": "https://github.com/owner/repo", "token": "oops"}
        }
        with self.assertRaises(ValueError):
            create_app(config)


class GiteaResponseTests(unittest.TestCase):
    def test_malformed_identity_is_a_safe_service_error(self):
        authority = Gitea("https://gitea.example")
        for value in (None, [], {"id": True}, {"id": 1}):
            with self.subTest(value=value), patch(
                "services.upstream_sync.api.Client"
            ) as client:
                client.return_value.get.return_value = value
                with self.assertRaises(SyncError) as error:
                    authority.identity("fixture-token")
                self.assertEqual(error.exception.code, "GITEA_UNAVAILABLE")

    def test_malformed_repository_is_a_safe_service_error(self):
        authority = Gitea("https://gitea.example")
        actor = {"id": 1, "login": "writer"}
        for value in (
            None,
            [],
            {"id": 1, "permissions": None},
            {"id": True, "permissions": {"push": True}},
        ):
            with self.subTest(value=value), patch(
                "services.upstream_sync.api.Client"
            ) as client:
                client.return_value.get.return_value = value
                with self.assertRaises(SyncError) as error:
                    authority.authorized("fixture-token", 1, user=actor)
                self.assertEqual(error.exception.code, "GITEA_UNAVAILABLE")


class GitTests(unittest.TestCase):
    def test_untrusted_source_and_branch_inputs(self):
        for value in [
            "file:///tmp/x",
            "https://token@github.com/o/r",
            "https://127.0.0.1/o/r",
            "https://github.com/o/r?token=x",
        ]:
            with self.assertRaises(SyncError):
                upstream_url(value, ["github.com"])

    def test_gitlab_subgroup_url_supported(self):
        url = "https://gitlab.com/group/subgroup/repo.git"
        self.assertEqual(upstream_url(url, ["gitlab.com"]), url)

    def fixture_case(self, kind):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            seed = root / "seed"
            up = root / "up.git"
            dest = root / "dest.git"
            jobs = root / "jobs"
            jobs.mkdir()

            def git(*args):
                return (
                    subprocess.check_output(
                        ["git", *map(str, args)], stderr=subprocess.DEVNULL
                    )
                    .decode()
                    .strip()
                )

            git("init", "-b", "master", seed)
            git("-C", seed, "config", "user.name", "Fixture")
            git("-C", seed, "config", "user.email", "f@example.invalid")
            (seed / "README").write_text("base\n")
            git("-C", seed, "add", ".")
            git("-C", seed, "commit", "-m", "base")
            git("clone", "--bare", seed, up)
            git("clone", "--bare", seed, dest)
            git("-C", seed, "remote", "add", "up", up)
            git("-C", seed, "remote", "add", "dest", dest)
            (
                seed / "README" if kind == "conflict" else seed / "upstream.txt"
            ).write_text("upstream\n")
            git("-C", seed, "add", ".")
            git("-C", seed, "commit", "-m", "upstream")
            git("-C", seed, "push", "up", "master")
            git("-C", seed, "reset", "--hard", "HEAD~1")
            (seed / "README" if kind == "conflict" else seed / "local.txt").write_text(
                "platform\n"
            )
            git("-C", seed, "add", ".")
            git("-C", seed, "commit", "-m", "platform")
            git("-C", seed, "push", "dest", "master")
            before = git("--git-dir=" + str(dest), "rev-parse", "master")
            commands = []

            def transport(cmd, env, timeout):
                commands.append(list(cmd))
                command = [
                    (
                        str(dest)
                        if value == "https://gitea.example/owner/repo.git"
                        else (
                            str(up)
                            if value == "https://github.com/owner/repo.git"
                            else value
                        )
                    )
                    for value in cmd
                ]
                command[command.index("protocol.allow=never")] = "protocol.allow=always"
                command[1:1] = ["-c", "protocol.file.allow=always"]
                return _run(command, env, timeout)

            def before_push():
                if kind == "revoked":
                    raise SyncError("FORBIDDEN")
                if kind == "race":
                    (seed / "raced.txt").write_text("concurrent\n")
                    git("-C", seed, "add", ".")
                    git("-C", seed, "commit", "-m", "raced")
                    git("-C", seed, "push", "dest", "master")

            with patch("services.upstream_sync.git_sync._run", side_effect=transport):
                result = synchronize(
                    origin="https://gitea.example/owner/repo.git",
                    upstream="https://github.com/owner/repo.git",
                    target_branch="master",
                    upstream_branch=None,
                    login="writer",
                    email="w@example.invalid",
                    platform_token="platform-secret",
                    upstream_token="upstream-secret",
                    work_root=jobs,
                    before_push=before_push,
                )
            self.assertEqual(list(jobs.iterdir()), [])
            self.assertNotIn("secret", result["error_log"])
            if kind == "conflict":
                self.assertEqual(result["code"], "MERGE_CONFLICT")
                self.assertTrue(
                    any("merge" in cmd and "--abort" in cmd for cmd in commands)
                )
                self.assertFalse(any("push" in cmd for cmd in commands))
                self.assertEqual(
                    git("--git-dir=" + str(dest), "rev-parse", "master"), before
                )
            elif kind == "revoked":
                self.assertEqual(result["code"], "FORBIDDEN")
                self.assertEqual(
                    git("--git-dir=" + str(dest), "rev-parse", "master"), before
                )
            elif kind == "race":
                self.assertEqual(result["code"], "TARGET_CHANGED")
                self.assertEqual(
                    git("--git-dir=" + str(dest), "show", "master:raced.txt"),
                    "concurrent",
                )
            else:
                self.assertTrue(result["ok"], result)
                self.assertEqual(
                    git("--git-dir=" + str(dest), "show", "master:local.txt"),
                    "platform",
                )
                self.assertEqual(
                    git("--git-dir=" + str(dest), "show", "master:upstream.txt"),
                    "upstream",
                )
                self.assertIn(
                    "writer", git("--git-dir=" + str(dest), "log", "-1", "--format=%an")
                )

    def test_merge_preserves_both_histories_and_detects_master(self):
        self.fixture_case("clean")

    def test_conflict_aborts_without_push(self):
        self.fixture_case("conflict")

    def test_revoked_write_aborts_before_push(self):
        self.fixture_case("revoked")

    def test_concurrent_remote_write_is_preserved(self):
        self.fixture_case("race")


if __name__ == "__main__":
    unittest.main()
