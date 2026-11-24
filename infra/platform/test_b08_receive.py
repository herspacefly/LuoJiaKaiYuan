from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import subprocess
import os
import stat
from unittest.mock import patch

import b08_admission as admission
import b08_hooks as hooks
from verify_b08_receive import FormParser, find_form, validate_d08_root


ROOT = Path(__file__).resolve().parent


class ScannerRootTests(unittest.TestCase):
    def fixture(self, root):
        scanner = root / 'infra/scanner'
        (scanner / '.local/context').mkdir(parents=True)
        (scanner / 'controller.py').write_bytes(b'non-executable synthetic controller bytes')
        manifest = b'{"version":"synthetic"}'
        (scanner / '.local/context/manifest.json').write_bytes(manifest)
        pins = {'source_commit': '1' * 40, 'image_id': 'sha256:' + '2' * 64,
                'manifest_sha256': hashlib.sha256(manifest).hexdigest(),
                'controller_sha256': hashlib.sha256((scanner / 'controller.py').read_bytes()).hexdigest()}
        (scanner / '.local/activation.json').write_text(json.dumps(pins))
        return scanner, pins

    def test_repository_root_required_before_fixture_creation(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); scanner, pins = self.fixture(root)
            validate_d08_root(root, pins)
            with self.assertRaises(admission.Refused): validate_d08_root(scanner, pins)

    def test_stale_activation_and_manifest_are_refused(self):
        from verify_b08_receive import Refused
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); scanner, pins = self.fixture(root)
            with self.assertRaises(Refused): validate_d08_root(root, {**pins, 'source_commit': '3' * 40})
            (scanner / '.local/context/manifest.json').write_bytes(b'changed')
            with self.assertRaises(Refused): validate_d08_root(root, pins)


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


class Fixture:
    root_oid = "1" * 40
    tree_oid = "2" * 40
    blob_oid = "3" * 40

    def __init__(self, folder: Path):
        self.folder = folder
        self.context = folder / "context"
        (self.context / "packets").mkdir(parents=True)
        self.policy = json.loads((ROOT / "b08-policy.json").read_text())
        packet = {
            "version": "d08-fixed-packet-v1",
            "snapshot": {
                "refs": {"refs/heads/main": self.root_oid},
                "objects": {},
            },
            "updates": [],
            "mode": "initial",
        }
        packet_raw = encoded(packet)
        (self.context / "packets/clean-first-scan.json").write_bytes(packet_raw)
        expected = {
            "verdict": "pass",
            "roots": [self.root_oid],
            "covered_objects": [self.root_oid, self.tree_oid, self.blob_oid],
        }
        manifest = {
            "version": "d08-fixed-bundle-v1",
            "files": {"packets/clean-first-scan.json": hashlib.sha256(packet_raw).hexdigest()},
            "cases": {"clean-first-scan": expected},
        }
        manifest_raw = encoded(manifest)
        (self.context / "manifest.json").write_bytes(manifest_raw)
        self.policy["d08"]["manifest_sha256"] = hashlib.sha256(manifest_raw).hexdigest()
        self.policy_path = folder / "policy.json"
        self.policy_path.write_bytes(encoded(self.policy))
        registry = {
            "version": "tb08-registry-v1",
            "policy_sha256": hashlib.sha256(self.policy_path.read_bytes()).hexdigest(),
            "repositories": [{
                "repository_id": 7,
                "owner": "b08-admin",
                "name": "protected",
                "pusher_id": 8,
                "pusher_name": "b08-writer",
                "scanner_case": "clean-first-scan",
                "starting_refs": {},
            }],
        }
        self.registry_path = folder / "registry.json"
        self.registry_path.write_bytes(encoded(registry))
        self.expected = expected

    def request(self, *, root=None, blob_size=10, duplicate=False):
        root = root or self.root_oid
        lines = [
            "version tb08-hook-request-v1",
            "repo_id 7",
            "repo_owner b08-admin",
            "repo_name protected",
            "pusher_id 8",
            "pusher_name b08-writer",
            "object_format sha1",
            "updates 1",
            f"{'0' * 40} {root} refs/heads/main",
            "reachable 3",
            f"{root} commit 120",
            f"{self.tree_oid} tree 40",
            f"{self.blob_oid} blob {blob_size}",
        ]
        if duplicate:
            lines[-1] = f"{self.tree_oid} blob {blob_size}"
        return ("\n".join(lines) + "\n").encode()

    def outcome(self, **changes):
        now = datetime.now(timezone.utc)
        report = {
            "version": "d08-secret-report-v1",
            "kind": "secret",
            "status": "succeeded",
            "coverage": "complete",
            "verdict": "pass",
            "authorization": "NOT_A_PERMIT",
            "cleanup": "NOT_VERIFIED_BY_ADAPTER",
            "tool_version": "8.30.1",
            "profile_digest": self.policy["d08"]["profile_digest"],
            "covered_objects": self.expected["covered_objects"],
            "roots": self.expected["roots"],
            "created_at": now.isoformat(),
            "expires_at": (now + timedelta(hours=1)).isoformat(),
            "result_digest": "4" * 64,
        }
        report.update(changes.pop("report", {}))
        value = {
            "case_id": "clean-first-scan",
            "environment_id": "5" * 32,
            "execution": {"status": "succeeded"},
            "cleanup": {"status": "clean", "residue": False},
            "policy_status": "pass",
            "report": {"case_id": "clean-first-scan", "report": report},
        }
        value.update(changes)
        return value


class AdmissionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.fixture = Fixture(Path(self.temp.name))

    def controller(self, outcome=None):
        value = outcome or self.fixture.outcome()
        return admission.Admission(
            self.fixture.policy_path,
            self.fixture.registry_path,
            self.fixture.context,
            lambda _case: value,
        )

    def test_exact_fixed_clean_first_write_is_allowed(self):
        receipt = self.controller().admit(self.fixture.request())
        self.assertRegex(receipt, r"^[0-9a-f]{64}$")

    def test_unknown_root_and_object_coverage_are_rejected_before_scanner(self):
        called = []
        controller = admission.Admission(
            self.fixture.policy_path, self.fixture.registry_path, self.fixture.context,
            lambda case: called.append(case),
        )
        with self.assertRaisesRegex(admission.Refused, "SNAPSHOT_CASE_BINDING"):
            controller.admit(self.fixture.request(root="9" * 40))
        self.assertEqual(called, [])

    def test_duplicate_object_metadata_is_rejected(self):
        with self.assertRaisesRegex(admission.Refused, "REACHABLE_FORMAT"):
            self.controller().admit(self.fixture.request(duplicate=True))

    def test_blob_over_100_mib_is_rejected(self):
        with self.assertRaisesRegex(admission.Refused, "BLOB_TOO_LARGE"):
            self.controller().admit(self.fixture.request(blob_size=104857601))

    def test_block_unknown_and_cleanup_failure_never_allow(self):
        blocked = self.fixture.outcome(policy_status="block")
        blocked["report"]["report"]["verdict"] = "block"
        cleanup_failed = self.fixture.outcome(cleanup={"status": "failed", "residue": "unknown"})
        for value, code in ((blocked, "D08_NOT_PASS"),
                            (cleanup_failed, "D08_EXECUTION_OR_CLEANUP")):
            with self.subTest(code=code), self.assertRaisesRegex(admission.Refused, code):
                self.controller(value).admit(self.fixture.request())

    def test_expired_and_wrong_profile_reports_are_rejected(self):
        past = datetime.now(timezone.utc) - timedelta(days=2)
        cases = (
            {"created_at": past.isoformat(), "expires_at": (past + timedelta(hours=1)).isoformat()},
            {"profile_digest": "6" * 64},
        )
        for changes in cases:
            with self.subTest(changes=changes), self.assertRaises(admission.Refused):
                self.controller(self.fixture.outcome(report=changes)).admit(self.fixture.request())

    def test_registry_actor_binding_and_policy_drift_are_rejected(self):
        raw = self.fixture.request().replace(b"pusher_id 8", b"pusher_id 9")
        with self.assertRaisesRegex(admission.Refused, "IDENTITY_BINDING"):
            self.controller().admit(raw)
        self.fixture.policy_path.write_bytes(self.fixture.policy_path.read_bytes() + b"\n")
        with self.assertRaises(admission.Refused):
            self.controller().admit(self.fixture.request())

    def test_duplicate_ref_and_malformed_protocol_are_rejected(self):
        raw = self.fixture.request().replace(b"updates 1\n", b"updates 2\n" +
            (f"{'0' * 40} {self.fixture.root_oid} refs/heads/main\n").encode())
        with self.assertRaisesRegex(admission.Refused, "DUPLICATE_REF"):
            admission.parse_request(raw, 1048576)
        with self.assertRaises(admission.Refused):
            admission.parse_request(b"not-a-protocol\n", 1048576)

    def test_runner_rejects_a_different_activated_scanner_image_before_execution(self):
        controller = Path(self.temp.name) / "controller.py"
        controller.write_text("# trusted test controller\n")
        local = controller.parent / ".local"
        local.mkdir()
        identity = {key: self.fixture.policy["d08"][key] for key in ("source_commit", "image_id", "manifest_sha256")}
        (local / "activation.json").write_bytes(encoded(identity | {"image_id": "sha256:" + "0" * 64}))
        runner = admission.D08Runner(Path(__import__('sys').executable).resolve(), controller,
            hashlib.sha256(controller.read_bytes()).hexdigest(), expected_activation=identity)
        with patch.object(admission.subprocess, "Popen") as run:
            with self.assertRaisesRegex(admission.Refused, "D08_ACTIVATION_DRIFT"):
                runner("clean-first-scan")
            run.assert_not_called()

    def test_runner_timeout_allows_controller_finally_cleanup(self):
        controller = Path(self.temp.name) / "controller.py"
        marker = Path(self.temp.name) / "cleaned"
        controller.write_text('''import signal, time
from pathlib import Path
signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
try:
    time.sleep(10)
finally:
    Path(__file__).with_name("cleaned").write_text("clean")
''')
        runner = admission.D08Runner(Path(__import__('sys').executable).resolve(), controller,
            hashlib.sha256(controller.read_bytes()).hexdigest(), timeout=.5)
        with self.assertRaisesRegex(admission.Refused, "D08_UNAVAILABLE_OR_TIMEOUT"):
            runner("clean-first-scan")
        self.assertEqual(marker.read_text(), "clean")


class HookInstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "repositories"
        self.repo = self.root / "owner/demo.git"
        self.repo.parent.mkdir(parents=True)
        subprocess.run(["git", "init", "--bare", str(self.repo)], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        directory = self.repo / "hooks/pre-receive.d"
        directory.mkdir(parents=True, exist_ok=True)
        delegate = self.repo / "hooks/pre-receive"
        delegate.write_bytes(hooks.DELEGATE)
        delegate.chmod(0o755)
        (directory / "gitea").write_bytes(hooks.NATIVE)
        (directory / "gitea").chmod(0o755)

    def test_sync_preserves_delegate_and_verifies_two_owned_hooks(self):
        before = (self.repo / "hooks/pre-receive").read_bytes()
        result = hooks.run("sync", self.root, ROOT / "b08_hook.sh", ROOT / "b08_sentinel.sh")
        self.assertEqual(result["repository_count"], 1)
        self.assertEqual((self.repo / "hooks/pre-receive").read_bytes(), before)
        verified = hooks.run("verify", self.root, ROOT / "b08_hook.sh", ROOT / "b08_sentinel.sh")
        self.assertEqual(verified["result"], "PASS")
        self.assertEqual(next(iter(verified["repositories"].values()))["git_config"], hooks.GIT_CONFIG)

    def test_integrity_config_drift_fails_verification(self):
        hooks.run("sync", self.root, ROOT / "b08_hook.sh", ROOT / "b08_sentinel.sh")
        subprocess.run(["git", "--git-dir=" + str(self.repo), "config", "receive.fsckObjects", "false"], check=True)
        with self.assertRaisesRegex(hooks.Refused, "GIT_CONFIG_DRIFT"):
            hooks.run("verify", self.root, ROOT / "b08_hook.sh", ROOT / "b08_sentinel.sh")

    def test_missing_or_drifted_hook_fails_verification(self):
        hooks.run("sync", self.root, ROOT / "b08_hook.sh", ROOT / "b08_sentinel.sh")
        (self.repo / "hooks/pre-receive.d" / hooks.HOOK_NAME).unlink()
        with self.assertRaises(hooks.Refused):
            hooks.run("verify", self.root, ROOT / "b08_hook.sh", ROOT / "b08_sentinel.sh")

    def test_missing_delegate_must_not_verify(self):
        hooks.run("sync", self.root, ROOT / "b08_hook.sh", ROOT / "b08_sentinel.sh")
        (self.repo / "hooks/pre-receive").unlink()
        with self.assertRaises(hooks.Refused):
            hooks.run("verify", self.root, ROOT / "b08_hook.sh", ROOT / "b08_sentinel.sh")

    def test_noop_delegate_or_missing_native_hook_must_not_verify(self):
        hooks.run("sync", self.root, ROOT / "b08_hook.sh", ROOT / "b08_sentinel.sh")
        delegate = self.repo / "hooks/pre-receive"
        delegate.write_text("#!/bin/sh\nexit 0\n")
        with self.assertRaises(hooks.Refused):
            hooks.run("verify", self.root, ROOT / "b08_hook.sh", ROOT / "b08_sentinel.sh")
        delegate.write_bytes(hooks.DELEGATE)
        (self.repo / "hooks/pre-receive.d/gitea").unlink()
        with self.assertRaises(hooks.Refused):
            hooks.run("verify", self.root, ROOT / "b08_hook.sh", ROOT / "b08_sentinel.sh")

    def test_redirected_hooks_path_must_not_verify(self):
        hooks.run("sync", self.root, ROOT / "b08_hook.sh", ROOT / "b08_sentinel.sh")
        for value in ("/dev/null", ""):
            subprocess.run(["git", "--git-dir=" + str(self.repo), "config", "core.hooksPath", value], check=True)
            with self.subTest(value=value), self.assertRaises(hooks.Refused):
                hooks.run("verify", self.root, ROOT / "b08_hook.sh", ROOT / "b08_sentinel.sh")

    def test_symlink_repository_must_not_disappear_from_inventory(self):
        hooks.run("sync", self.root, ROOT / "b08_hook.sh", ROOT / "b08_sentinel.sh")
        (self.repo.parent / "omitted.git").symlink_to(self.repo, target_is_directory=True)
        with self.assertRaises(hooks.Refused):
            hooks.run("verify", self.root, ROOT / "b08_hook.sh", ROOT / "b08_sentinel.sh")

    def test_config_symlink_and_hardlink_are_rejected_without_changing_target(self):
        config = self.repo / "config"
        target = self.repo.parent / "outside-config"
        config.rename(target)
        before = target.read_bytes()
        for link in (lambda: config.symlink_to(target), lambda: os.link(target, config)):
            with self.subTest(link=link):
                link()
                try:
                    with self.assertRaisesRegex(hooks.Refused, "GIT_CONFIG_TYPE"):
                        hooks.run("sync", self.root, ROOT / "b08_hook.sh", ROOT / "b08_sentinel.sh")
                    self.assertEqual(target.read_bytes(), before)
                finally:
                    config.unlink()

    def test_failed_git_config_command_keeps_failure_and_metadata(self):
        config = self.repo / "config"
        config.chmod(0o640)
        before = config.stat()
        with self.assertRaisesRegex(hooks.Refused, "GIT_CONFIG_FAILED"):
            hooks._git_config(self.repo, "invalid-key", "value")
        after = config.stat()
        self.assertEqual((after.st_uid, after.st_gid, stat.S_IMODE(after.st_mode)),
                         (before.st_uid, before.st_gid, 0o640))


@unittest.skipUnless(os.geteuid() == 0, "requires root for real cross-UID filesystem checks")
class CrossUidHookInstallerTests(HookInstallerTests):
    """Real Git/CLI against disposable uid 1000, gid 1002 repositories."""

    def setUp(self):
        super().setUp()
        Path(self.temp.name).chmod(0o755)
        for path in (self.repo, *self.repo.rglob("*")):
            os.chown(path, 1000, 1002)
        self.config = self.repo / "config"
        self.config.chmod(0o600)

    def metadata(self):
        value = self.config.stat()
        return value.st_uid, value.st_gid, stat.S_IMODE(value.st_mode)

    def owner_read(self):
        return subprocess.run(
            ["git", "--git-dir=" + str(self.repo), "config", "--get", "core.bare"],
            user=1000, group=1002, extra_groups=[], check=False, capture_output=True,
            env={"PATH": "/usr/bin:/bin", "HOME": self.temp.name,
                 "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"},
        )

    def test_root_cli_sync_twice_and_verify_keep_owner_readable_private_config(self):
        # A normal repository command must actually encounter Git's trust guard.
        untrusted = subprocess.run(
            ["git", "-C", str(self.repo), "rev-parse", "--is-bare-repository"],
            capture_output=True, env={"PATH": "/usr/bin:/bin", "HOME": self.temp.name,
                                      "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"},
        )
        self.assertNotEqual(untrusted.returncode, 0)
        self.assertIn(b"dubious ownership", untrusted.stderr)
        self.assertEqual(self.owner_read().returncode, 0)
        before = self.metadata()
        self.assertEqual(before, (1000, 1002, 0o600))
        caller_config = Path(self.temp.name) / "caller.gitconfig"
        poisoned = b"[safe]\n\tdirectory = *\n[core]\n\thooksPath = /not-the-native-hooks\n"
        caller_config.write_bytes(poisoned)
        original = None
        for action in ("sync", "sync", "verify"):
            result = subprocess.run(
                [__import__("sys").executable, str(ROOT / "b08_hooks.py"), action,
                 "--repository-root", str(self.root)], capture_output=True,
                env=dict(os.environ, HOME=self.temp.name, GIT_CONFIG_GLOBAL=str(caller_config),
                         GIT_CONFIG_NOSYSTEM="1"),
            )
            self.assertEqual(result.returncode, 0, result.stderr.decode())
            self.assertEqual(json.loads(result.stdout)["result"], "PASS")
            self.assertEqual(self.metadata(), before)
            read = self.owner_read()
            self.assertEqual((read.returncode, read.stdout), (0, b"true\n"), read.stderr)
            raw = self.config.read_bytes()
            if original is not None:
                self.assertEqual(raw, original)
            original = raw
        self.assertNotIn(b"safe", self.config.read_bytes())
        self.assertEqual(caller_config.read_bytes(), poisoned)

    def test_root_git_failure_or_timeout_after_replace_restores_metadata(self):
        real_run = subprocess.run
        for failure in ("exit", "timeout"):
            with self.subTest(failure=failure):
                os.chown(self.config, 1000, 1002)
                def run_then_fail(args, **kwargs):
                    result = real_run(args, **kwargs)
                    self.assertEqual(result.returncode, 0)
                    # Git has really replaced config; emulate a failure after commit.
                    self.assertEqual(self.config.stat().st_uid, 0)
                    self.config.chmod(0o640)
                    if failure == "timeout":
                        raise subprocess.TimeoutExpired(args, 10)
                    return subprocess.CompletedProcess(args, 3, result.stdout, b"injected failure")

                with patch.object(hooks.subprocess, "run", side_effect=run_then_fail):
                    code = "GIT_CONFIG_FAILED" if failure == "exit" else "GIT_CONFIG_TIMEOUT"
                    with self.assertRaisesRegex(hooks.Refused, code):
                        hooks._git_config(self.repo, "receive.fsckObjects", "true")
                self.assertEqual(self.metadata(), (1000, 1002, 0o600))
                self.assertEqual(self.owner_read().returncode, 0)

    def test_root_metadata_restore_failure_is_not_success(self):
        with patch.object(hooks.os, "fchown", side_effect=PermissionError("injected chown failure")):
            with self.assertRaises(PermissionError):
                hooks._git_config(self.repo, "receive.fsckObjects", "true")


class HookExecutionTests(unittest.TestCase):
    def test_busybox_style_timeout_terminates_git_process_group(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "git").write_text('''#!/bin/sh
case "$1" in
  check-ref-format|cat-file) exit 0 ;;
  fsck) echo $$ > "$B08_TEST_PID"; exec sleep 10 ;;
esac
exit 2
''')
            # Reproduce target BusyBox timeout semantics on a GNU local host.
            (folder / "timeout").write_text('''#!/usr/bin/python3
import subprocess, sys
p = subprocess.Popen(sys.argv[4:])
try:
    code = p.wait(timeout=.2)
except subprocess.TimeoutExpired:
    p.terminate()
    try:
        p.wait(timeout=2)
    except subprocess.TimeoutExpired:
        p.kill(); p.wait()
    code = 124
sys.exit(code)
''')
            for name in ("git", "timeout"):
                (folder / name).chmod(0o755)
            env = dict(os.environ, PATH=str(folder) + ":" + os.environ["PATH"],
                       B08_TEST_PID=str(folder / "pid"), GITEA_REPO_ID="7", GITEA_REPO_USER_NAME="owner",
                       GITEA_REPO_NAME="demo", GITEA_PUSHER_ID="8", GITEA_PUSHER_NAME="writer")
            result = subprocess.run(["sh", str(ROOT / "b08_hook.sh")],
                input=("0" * 40 + " " + "1" * 40 + " refs/heads/main\n").encode(),
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, timeout=5)
            pid = int((folder / "pid").read_text())
            state = Path(f"/proc/{pid}/stat")
            try:
                self.assertTrue(not state.exists() or state.read_text().split()[2] == "Z", "Git child survived timeout")
                self.assertIn(b"HOOK_TIMEOUT", result.stderr)
            finally:
                if state.exists() and state.read_text().split()[2] != "Z":
                    os.kill(pid, 9)

    def test_failed_object_walk_keeps_its_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            fake = folder / "git"
            fake.write_text('''#!/bin/sh
case "$1" in
  check-ref-format|cat-file|fsck) exit 0 ;;
  rev-list) exit 1 ;;
esac
exit 2
''')
            fake.chmod(0o755)
            env = dict(os.environ, PATH=str(folder) + ":" + os.environ["PATH"],
                       GITEA_REPO_ID="7", GITEA_REPO_USER_NAME="owner", GITEA_REPO_NAME="demo",
                       GITEA_PUSHER_ID="8", GITEA_PUSHER_NAME="writer", LJ_B08_SOCKET=str(folder / "missing.sock"))
            result = subprocess.run(["sh", str(ROOT / "b08_hook.sh")],
                input=("0" * 40 + " " + "1" * 40 + " refs/heads/main\n").encode(),
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, timeout=5)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stderr, b"LJ-B08: receive rejected (OBJECT_WALK)\n")


class WebFormTests(unittest.TestCase):
    def test_login_form_is_selected_by_credential_fields_when_action_is_empty(self):
        parser = FormParser()
        parser.feed('''<form action="/search"><input name="q"></form>
            <form action=""><input name="user_name">
            <input name="password" type="password"></form>''')
        form = find_form(parser.forms, {"user_name", "password"})
        self.assertIsNotNone(form)
        self.assertEqual(set(form["fields"]), {"user_name", "password"})

    def test_edit_form_requires_root_relative_matching_action(self):
        parser = FormParser()
        parser.feed('''<form action="https://example.invalid/_edit/main/a">
            <textarea name="content">bad</textarea></form>
            <form action="/owner/repo/_edit/main/a">
            <textarea name="content">fixed</textarea></form>''')
        form = find_form(parser.forms, {"content"}, action_contains="/_edit/")
        self.assertEqual(form["fields"]["content"], "fixed")


if __name__ == "__main__":
    unittest.main()
