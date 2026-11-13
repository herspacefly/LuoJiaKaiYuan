"""Trusted synthetic tests for the controller's fixed-probe admission boundary."""

import copy
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest


MODULE_PATH = Path(__file__).absolute().parents[1] / "admission.py"
SPEC = importlib.util.spec_from_file_location("tb04_admission_tests", MODULE_PATH)
admission = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(admission)


class AdmissionTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="tb04-admission-")
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        for name in (admission.WORKFLOW, *admission.CONFIGURATIONS):
            (self.root / name).write_text(f"fixed harmless synthetic {name}\n")
        self.policy = admission.seal_policy("a" * 40, self.root)
        self.write_policy()
        self.descriptor = admission.reviewed_descriptor(self.policy)

    def write_policy(self):
        (self.root / "admission-policy.json").write_text(json.dumps(self.policy))

    def reject(self, descriptor=None):
        with self.assertRaises(admission.AdmissionError):
            admission.admit(self.descriptor if descriptor is None else descriptor, root=self.root)

    def test_exact_reviewed_fixed_input_is_admitted(self):
        result = admission.admit(self.descriptor, root=self.root)
        self.assertTrue(result["admitted"])
        self.assertEqual(result["source_commit"], "a" * 40)
        self.assertFalse(result["human_D_approval"])
        self.assertEqual(len(result["admission_policy_sha256"]), 64)

    def test_unknown_repository_or_noncanonical_alias_is_rejected(self):
        for url in (
            "https://github.com/other/repository", admission.REPOSITORY_URL + ".git",
            admission.REPOSITORY_URL + "/", "git@github.com:herspacefly/LuoJiaKaiYuan.git",
        ):
            with self.subTest(url=url):
                self.reject({**self.descriptor, "repository_url": url})

    def test_unknown_commit_and_workflow_are_rejected(self):
        self.reject({**self.descriptor, "source_commit": "b" * 40})
        self.reject({**self.descriptor, "workflow_sha256": "b" * 64})
        self.reject({**self.descriptor, "extra_workflow": "other.py"})

    def test_fork_is_false_boolean_only(self):
        for value in (True, 0, 1, "false", None, []):
            with self.subTest(value=value):
                self.reject({**self.descriptor, "fork": value})

    def test_missing_extra_and_nonobject_descriptors_are_rejected(self):
        for key in self.descriptor:
            changed = copy.deepcopy(self.descriptor)
            del changed[key]
            self.reject(changed)
        self.reject({**self.descriptor, "root": "/tmp"})
        for value in ([], "", 0, False):
            self.reject(value)

    def test_digest_types_and_case_are_strict(self):
        for field in ("source_commit", "workflow_sha256"):
            for value in (False, 1, [], "A" * (40 if field == "source_commit" else 64)):
                with self.subTest(field=field, value=value):
                    self.reject({**self.descriptor, field: value})

    def test_all_configuration_hashes_are_required_exactly(self):
        for name in admission.CONFIGURATIONS:
            changed = copy.deepcopy(self.descriptor)
            changed["config_sha256"].pop(name)
            self.reject(changed)
            changed = copy.deepcopy(self.descriptor)
            changed["config_sha256"][name] = "b" * 64
            self.reject(changed)
        changed = copy.deepcopy(self.descriptor)
        changed["config_sha256"]["unapproved.yaml"] = "b" * 64
        self.reject(changed)

    def test_every_real_artifact_is_hashed_before_admission(self):
        for name in (admission.WORKFLOW, *admission.CONFIGURATIONS):
            path = self.root / name
            content = path.read_bytes()
            path.write_bytes(content + b"drift")
            with self.subTest(name=name):
                self.reject()
            path.write_bytes(content)

    def test_missing_bundle_material_fails_closed(self):
        for name in (admission.WORKFLOW, *admission.CONFIGURATIONS):
            path = self.root / name
            content = path.read_bytes()
            path.unlink()
            with self.subTest(name=name):
                self.reject()
            path.write_bytes(content)

    def test_symlink_even_with_matching_bytes_is_rejected(self):
        path = self.root / admission.WORKFLOW
        outside = self.root / "untrusted.py"
        path.rename(outside)
        path.symlink_to(outside)
        self.reject()

    def test_policy_symlink_and_hardlink_are_rejected(self):
        path = self.root / "admission-policy.json"
        alternate = self.root / "alternate.json"
        path.rename(alternate)
        path.symlink_to(alternate)
        self.reject()
        path.unlink()
        os.link(alternate, path)
        self.reject()

    def test_writable_policy_or_artifact_is_rejected(self):
        for name in ("admission-policy.json", admission.WORKFLOW):
            path = self.root / name
            mode = path.stat().st_mode
            path.chmod(0o666)
            self.reject()
            path.chmod(mode)

    def test_policy_fields_and_review_provenance_are_strict(self):
        original = copy.deepcopy(self.policy)
        for field in ("version", "repository_url", "workflow", "review"):
            self.policy = copy.deepcopy(original)
            self.policy.pop(field)
            self.write_policy()
            self.reject()
        self.policy = copy.deepcopy(original)
        self.policy["review"]["independent_review"] = "human D approved"
        self.write_policy()
        self.reject()

    def test_policy_cannot_name_another_workflow_or_outside_path(self):
        for value in ("other.py", "../probe.py", "/tmp/probe.py"):
            self.policy["workflow"]["path"] = value
            self.write_policy()
            self.reject()

    def test_duplicate_json_key_is_rejected(self):
        path = self.root / "admission-policy.json"
        raw = json.dumps(self.policy)
        path.write_text('{"version":"duplicate",' + raw[1:])
        self.reject()

    def test_policy_size_is_bounded(self):
        (self.root / "admission-policy.json").write_bytes(b" " * (admission.MAX_FILE_BYTES + 1))
        self.reject()

    def test_nonregular_material_is_rejected_without_blocking(self):
        path = self.root / admission.WORKFLOW
        path.unlink()
        os.mkfifo(path)
        self.reject()

    def test_seal_cli_records_explicit_commit_and_refuses_linked_policy(self):
        from contextlib import redirect_stdout
        import io
        with redirect_stdout(io.StringIO()):
            code = admission.main(["--seal", "--root", str(self.root), "--source-commit", "b" * 40])
        self.assertEqual(code, 0)
        policy = admission.load_policy(root=self.root)
        self.assertEqual(policy["source_commit"], "b" * 40)
        os.link(self.root / "admission-policy.json", self.root / "hardlink-policy.json")
        with redirect_stdout(io.StringIO()):
            code = admission.main(["--seal", "--root", str(self.root), "--source-commit", "c" * 40])
        self.assertEqual(code, 2)
        self.assertEqual(admission._parse_json((self.root / "admission-policy.json").read_bytes())["source_commit"], "b" * 40)

    def test_policy_does_not_hash_itself_or_require_a_circular_commit(self):
        resealed = admission.seal_policy("a" * 40, self.root)
        self.assertEqual(resealed, self.policy)
        result = admission.admit(self.descriptor, root=self.root)
        self.assertTrue(result["admitted"])

    def test_root_symlink_and_external_policy_are_rejected(self):
        link = self.root / "linked"
        link.symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(admission.AdmissionError):
            admission.admit(self.descriptor, root=link)
        with self.assertRaises(admission.AdmissionError):
            admission.admit(self.descriptor, root=self.root, policy_path=self.root.parent / "outside.json")

    def test_reviewed_descriptor_returns_an_independent_configuration_copy(self):
        descriptor = admission.reviewed_descriptor(self.policy)
        descriptor["config_sha256"].clear()
        self.assertEqual(set(self.policy["configuration"]), set(admission.CONFIGURATIONS))


if __name__ == "__main__":
    unittest.main()
