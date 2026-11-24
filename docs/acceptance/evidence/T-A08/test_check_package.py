"""Synthetic temporary Git repositories only; no platform/CI/scanner execution."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

import check_package as check


class PackageChecks(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="ta08-check-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.run_git("init", "-q")
        self.run_git("config", "user.email", "synthetic@example.invalid")
        self.run_git("config", "user.name", "T-A08 synthetic test")
        self.write("infra/config.json", "{}\n")
        self.write("docs/run.md", "# Synthetic\n")
        self.run_git("add", "infra", "docs")
        self.run_git("commit", "-qm", "synthetic candidate")
        self.source = self.run_git("rev-parse", "HEAD")
        self.package = {
            "format": "ta08-package-v1",
            "candidate": {"commit": self.source, "tree": self.run_git("rev-parse", "HEAD^{tree}"),
                          "runtime_paths": check.RUNTIME_PATHS.copy()},
            "bindings": [{"path": "infra/config.json", "sha256": hashlib.sha256(b"{}\n").hexdigest()}],
            "documents": ["docs/run.md"],
        }

    def run_git(self, *args):
        return subprocess.run(["git", "-C", str(self.root), *args], capture_output=True,
                              check=True, text=True).stdout.strip()

    def write(self, path, value):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(value)

    def dependency(self, task="T-B07"):
        report = "docs/reports/real.json"
        review = "docs/reports/review.md"
        self.write(report, '{"synthetic": true}\n')
        self.write(review, "Synthetic metadata only; not an approval\n")
        record = {"task_id": task, "source_commit": self.source, "status": "done",
                  "readiness": {key: True for key in
                                ("implementation_ready", "integration_ready", "acceptance_ready")},
                  "checks": [{"kind": "deployment", "result": "PASS", "exit_code": 0,
                              "evidence_path": report}],
                  "reviews": [{"decision": "approved", "source_commit": self.source, "record": review}]}
        path = f"docs/planning/ai-handoffs/{task}/handoff.json"
        self.write(path, json.dumps(record))
        return path, record

    def test_preparation_can_pass_without_releasing(self):
        report, code = check.inspect(self.root, self.package)
        self.assertEqual(code, 0)
        self.assertEqual(report["result"], "PASS_PREPARATION_ONLY")
        self.assertEqual(report["ac_release"], "BLOCKED")

    def test_preparation_passes_without_d07(self):
        # D07 removed by user direction; strict mode no longer blocks on it.
        self.dependency()
        report, code = check.inspect(self.root, self.package, True)
        self.assertEqual(code, 0)
        self.assertEqual(report["dependencies"][0]["result"], "METADATA_PRESENT")
        self.assertEqual(report["result"], "PASS_PREPARATION_ONLY")

    def test_missing_b07_still_blocks_strict_mode(self):
        report, code = check.inspect(self.root, self.package, True)
        self.assertEqual(code, 3)
        self.assertEqual(report["result"], "BLOCKED")
        self.assertEqual(report["ac_release"], "BLOCKED")

    def test_metadata_never_grants_acceptance(self):
        self.dependency()
        report, code = check.inspect(self.root, self.package, True)
        self.assertEqual(code, 0)
        self.assertEqual(report["ac_release"], "NOT_RUN")
        self.assertFalse(report["source"]["deployment_verified"])

    def test_changed_source_rejected_staged_and_unstaged(self):
        self.write("infra/config.json", '{"changed":true}\n')
        self.assertEqual(check.inspect(self.root, self.package)[1], 1)
        self.run_git("add", "infra/config.json")
        self.assertEqual(check.inspect(self.root, self.package)[1], 1)

    def test_removed_source_rejected(self):
        (self.root / "infra/config.json").unlink()
        self.assertEqual(check.inspect(self.root, self.package)[1], 1)

    def test_untracked_runtime_file_rejected(self):
        self.write("services/new.py", "# synthetic\n")
        self.assertEqual(check.inspect(self.root, self.package)[1], 1)

    def test_mode_change_rejected(self):
        (self.root / "infra/config.json").chmod(0o755)
        self.assertEqual(check.inspect(self.root, self.package)[1], 1)

    def test_pinned_digest_change_rejected(self):
        self.package["bindings"][0]["sha256"] = "0" * 64
        self.assertEqual(check.inspect(self.root, self.package)[1], 1)

    def test_tree_and_source_coverage_change_rejected(self):
        for key, value in (("tree", "0" * 40), ("runtime_paths", ["infra"]), ("commit", "HEAD")):
            with self.subTest(key=key):
                package = copy.deepcopy(self.package)
                package["candidate"][key] = value
                self.assertEqual(check.inspect(self.root, package)[1], 1)

    def test_path_escape_and_linked_parent_rejected(self):
        for value in ("../outside", "/etc/passwd", "C:/outside", "infra\\config.json", ""):
            with self.subTest(value=value), self.assertRaises(ValueError):
                check.safe_file(self.root, value)
        (self.root / "linked").symlink_to(self.root / "infra", target_is_directory=True)
        with self.assertRaises(ValueError):
            check.safe_file(self.root, "linked/config.json")

    def test_broken_document_link_rejected(self):
        self.write("docs/run.md", "[missing](missing.md)\n")
        self.assertEqual(check.inspect(self.root, self.package)[1], 1)

    def test_claimed_pass_without_real_report_rejected(self):
        path, record = self.dependency()
        (self.root / record["checks"][0]["evidence_path"]).unlink()
        self.assertEqual(check.dependency_metadata(self.root, "T-B07")["result"], "BLOCKED")
        self.write(path, "{invalid")
        self.assertEqual(check.dependency_metadata(self.root, "T-B07")["result"], "BLOCKED")

    def test_wrong_review_sha_and_not_ready_rejected(self):
        path, record = self.dependency()
        for mutate in (lambda r: r["reviews"][0].update(source_commit="0" * 40),
                       lambda r: r["readiness"].update(acceptance_ready=False),
                       lambda r: r.update(task_id="T-D07")):
            value = copy.deepcopy(record)
            mutate(value)
            self.write(path, json.dumps(value))
            self.assertEqual(check.dependency_metadata(self.root, "T-B07")["result"], "BLOCKED")

    def test_unmerged_dependency_source_rejected(self):
        path, record = self.dependency()
        self.run_git("checkout", "-qb", "synthetic-unmerged")
        self.write("other.txt", "unmerged\n")
        self.run_git("add", "other.txt")
        self.run_git("commit", "-qm", "unmerged dependency")
        record["source_commit"] = self.run_git("rev-parse", "HEAD")
        self.run_git("checkout", "-q", "--detach", self.source)
        self.write(path, json.dumps(record))
        self.assertEqual(check.dependency_metadata(self.root, "T-B07")["result"], "BLOCKED")

    def test_remote_approval_not_assumed_verified(self):
        path, record = self.dependency()
        record["reviews"][0]["record"] = "https://github.com/herspacefly/LuoJiaKaiYuan/pull/1"
        self.write(path, json.dumps(record))
        self.assertEqual(check.dependency_metadata(self.root, "T-B07")["result"], "BLOCKED")

    def test_unknown_format_rejected(self):
        self.package["format"] = "invented"
        self.assertEqual(check.inspect(self.root, self.package)[1], 1)


if __name__ == "__main__":
    unittest.main()
