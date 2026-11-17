import datetime as dt
import importlib.util
import json
import os
from pathlib import Path
import tarfile
import tempfile
import unittest


SCRIPT = Path(__file__).with_name("tb06_recovery.py")
SPEC = importlib.util.spec_from_file_location("tb06_recovery", SCRIPT)
recovery = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(recovery)
POLICY = Path(__file__).resolve().parents[1] / "infra/platform/b06-policy.json"


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.snapshot = self.root / "snapshot"
        (self.snapshot / "public/postgres").mkdir(parents=True, mode=0o700)
        (self.snapshot / "public/gitea_data/git/repositories/demo.git").mkdir(parents=True, mode=0o700)
        (self.snapshot / "secrets/platform_local/secrets").mkdir(parents=True, mode=0o700)
        os.chmod(self.snapshot, 0o700)
        os.chmod(self.snapshot / "public", 0o700)
        os.chmod(self.snapshot / "secrets", 0o700)
        for database in ("gitea", "integration"):
            (self.snapshot / f"public/postgres/{database}.dump").write_bytes(database.encode())
        (self.snapshot / "public/gitea_data/git/repositories/demo.git/HEAD").write_text("ref: refs/heads/main\n")
        (self.snapshot / "secrets/platform_local/secrets/gitea_secret_key").write_text("fixture-only\n")
        now = dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")
        policy = recovery.load_json(POLICY)
        self.receipt = {
            "version": "tb06-maintenance-v1",
            "checkpoint_id": "checkpoint-fixture-0001",
            "issued_at": now,
            "source_project": "luojia-b02-deadbeef",
            "writers": {name: "not_deployed" for name in policy["required_closed_or_paused_writers"]},
            "in_flight_transactions": 0,
            "residue": {name: 0 for name in policy["required_zero_residue"]},
            "evidence": [{"check": "trusted synthetic fixture", "result": "PASS"}],
        }
        (self.snapshot / "maintenance-receipt.json").write_text(json.dumps(self.receipt))
        self.bundle = self.root / "bundle"

    def tearDown(self):
        self.temp.cleanup()

    def pack(self):
        return recovery.pack(self.snapshot, self.bundle, POLICY)

    def test_pack_verify_restore_keeps_writers_locked(self):
        index = self.pack()
        self.assertEqual(index["checkpoint_id"], self.receipt["checkpoint_id"])
        recovery.verify_bundle(self.bundle, POLICY)
        target = self.root / "target"
        target.mkdir(mode=0o700)
        target_id = recovery.prepare_target(target)
        lock = recovery.restore(self.bundle, POLICY, target, target_id)
        self.assertFalse(lock["controls"]["writers_enabled"])
        self.assertEqual((target / "restored/public/postgres/gitea.dump").read_bytes(), b"gitea")
        secret = target / "restored/secrets/platform_local/secrets/gitea_secret_key"
        self.assertEqual(secret.read_text(), "fixture-only\n")
        self.assertEqual(secret.stat().st_mode & 0o777, 0o600)

    def test_rejects_stale_maintenance_receipt(self):
        self.receipt["issued_at"] = "2020-01-01T00:00:00Z"
        (self.snapshot / "maintenance-receipt.json").write_text(json.dumps(self.receipt))
        with self.assertRaisesRegex(recovery.Refused, "stale"):
            self.pack()

    def test_rejects_missing_writer_inventory(self):
        self.receipt["writers"].pop("queue")
        (self.snapshot / "maintenance-receipt.json").write_text(json.dumps(self.receipt))
        with self.assertRaisesRegex(recovery.Refused, "writer inventory"):
            self.pack()

    def test_rejects_running_job_residue(self):
        self.receipt["residue"]["running_jobs"] = 1
        (self.snapshot / "maintenance-receipt.json").write_text(json.dumps(self.receipt))
        with self.assertRaisesRegex(recovery.Refused, "residue remains"):
            self.pack()

    def test_preserves_contained_relative_symlink(self):
        link = self.snapshot / "public/gitea_data/git/repositories/demo.git/link"
        os.symlink("HEAD", link)
        self.pack()
        target = self.root / "target"
        target.mkdir(mode=0o700)
        target_id = recovery.prepare_target(target)
        recovery.restore(self.bundle, POLICY, target, target_id)
        restored = target / "restored/public/gitea_data/git/repositories/demo.git/link"
        self.assertTrue(restored.is_symlink())
        self.assertEqual(os.readlink(restored), "HEAD")

    def test_rejects_escaping_symlink_input(self):
        os.symlink("../../../../../../outside",
                   self.snapshot / "public/gitea_data/git/repositories/demo.git/link")
        with self.assertRaisesRegex(recovery.Refused, "escaping symlink"):
            self.pack()

    def test_rejects_tampered_archive(self):
        self.pack()
        with (self.bundle / "platform-data.tar.gz").open("ab") as stream:
            stream.write(b"tamper")
        with self.assertRaisesRegex(recovery.Refused, "archive digest"):
            recovery.verify_bundle(self.bundle, POLICY)

    def test_rejects_nonblank_target(self):
        self.pack()
        target = self.root / "target"
        target.mkdir(mode=0o700)
        target_id = recovery.prepare_target(target)
        (target / "foreign").write_text("do not overwrite")
        with self.assertRaisesRegex(recovery.Refused, "no longer blank"):
            recovery.restore(self.bundle, POLICY, target, target_id)

    def test_rejects_wrong_target_id(self):
        self.pack()
        target = self.root / "target"
        target.mkdir(mode=0o700)
        recovery.prepare_target(target)
        with self.assertRaisesRegex(recovery.Refused, "target id"):
            recovery.restore(self.bundle, POLICY, target, "tb06-target-wrong")

    def test_rejects_relative_target(self):
        old = Path.cwd()
        try:
            os.chdir(self.root)
            Path("relative").mkdir(mode=0o700)
            with self.assertRaisesRegex(recovery.Refused, "absolute"):
                recovery.prepare_target(Path("relative"))
        finally:
            os.chdir(old)

    def test_secret_archive_has_separate_distribution_label(self):
        index = self.pack()
        self.assertEqual(index["archives"]["platform-secrets.tar.gz"]["distribution"],
                         "separate-protected-channel")
        self.assertNotIn("fixture-only", (self.bundle / "backup-index.json").read_text())

    def test_restore_refuses_second_application(self):
        self.pack()
        target = self.root / "target"
        target.mkdir(mode=0o700)
        target_id = recovery.prepare_target(target)
        recovery.restore(self.bundle, POLICY, target, target_id)
        with self.assertRaisesRegex(recovery.Refused, "no longer blank"):
            recovery.restore(self.bundle, POLICY, target, target_id)

    def test_policy_refuses_open_restore_defaults(self):
        policy = recovery.load_json(POLICY)
        policy["restore_defaults"]["writers_enabled"] = True
        with self.assertRaisesRegex(recovery.Refused, "fail closed"):
            recovery.validate_policy(policy)

    def test_empty_git_directories_and_exact_hook_mode_survive_restore(self):
        repo = self.snapshot / "public/gitea_data/git/repositories/empty.git"
        for name in ("objects/info", "objects/pack", "refs/heads", "refs/tags", "hooks/pre-receive.d"):
            (repo / name).mkdir(parents=True, exist_ok=True)
        (repo / "HEAD").write_text("ref: refs/heads/main\n")
        hook = repo / "hooks/pre-receive.d/50-luojia-b08-receive"
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o555)
        self.pack()
        target = self.root / "target"
        target.mkdir(mode=0o700)
        target_id = recovery.prepare_target(target)
        recovery.restore(self.bundle, POLICY, target, target_id)
        restored = target / "restored/public/gitea_data/git/repositories/empty.git"
        self.assertTrue((restored / "objects/pack").is_dir())
        self.assertTrue((restored / "refs/heads").is_dir())
        self.assertEqual((restored / "hooks/pre-receive.d/50-luojia-b08-receive").stat().st_mode & 0o777, 0o555)


if __name__ == "__main__":
    unittest.main()
