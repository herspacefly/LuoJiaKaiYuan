"""Fixed D03 build-context tests; no tool process, Docker or external source."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / 'services/scanner')]
import prepare
from context_double import INERT_TOOL, prepare_context
from luojia_scanner.objects import Rejected, plan


class PrepareTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packets, cls.expectations = prepare.fixed_packets()

    def test_exact_reviewed_native_case_set_and_original_object_bytes(self):
        original = json.loads((ROOT / 'tests/fixtures/luojia_safe/expected-manifest.json').read_bytes())
        native = {case['id']: case for case in original['cases'] if case['category'] == 'native_secret'}
        self.assertEqual(len(native), 50)
        actual = {case for case, expected in self.expectations.items() if expected['rule_id'] is not None}
        self.assertEqual(actual, set(native))
        for name, case in native.items():
            with self.subTest(case=name):
                packet = self.packets[name]
                self.assertEqual(packet['snapshot']['refs'], {case['ref']: case['commit_sha']})
                for file in case['files'].values():
                    oid = file['blob_oid']
                    row = packet['snapshot']['objects'][oid]
                    body = prepare.base64.b64decode(row['data'])
                    self.assertEqual(prepare.sha(body), original['objects'][oid]['sha256'])
                scope = plan(packet['snapshot'], packet['updates'], packet['mode'])
                self.assertEqual(set(packet['snapshot']['objects']), set(scope.covered_objects))

    def test_valid_cases_recompute_exact_expected_scope(self):
        for name, expected in self.expectations.items():
            if name in ('fault-incomplete-objects', 'fault-object-limit'):
                continue
            with self.subTest(case=name):
                packet = self.packets[name]
                scope = plan(packet['snapshot'], packet['updates'], packet['mode'])
                self.assertEqual(expected['binding_digest'], scope.binding_digest)
                self.assertEqual(expected['covered_objects'], list(scope.covered_objects))
                self.assertEqual(expected['snapshot_digest'], scope.snapshot_digest)
                self.assertEqual(expected['updates_digest'], scope.updates_digest)

    def test_clean_final_tree_cannot_remove_native_history_coverage(self):
        packet = self.packets['native-history-removed']
        scope = plan(packet['snapshot'])
        original = json.loads((ROOT / 'tests/fixtures/luojia_safe/expected-manifest.json').read_bytes())
        positive = next(c for c in original['cases'] if c['id'] == 'native-github-pat-positive')
        secret = positive['files']['SYNTHETIC-NO-AUTH.txt']['blob_oid']
        self.assertIn(secret, scope.covered_objects)
        self.assertEqual(self.expectations['native-history-removed']['verdict'], 'block')
        self.assertEqual(self.expectations['native-tag']['verdict'], 'block')
        self.assertEqual(self.expectations['native-cross-ref']['verdict'], 'block')

    def test_missing_and_oversized_object_packets_are_true_invalid_inputs(self):
        for name in ('fault-incomplete-objects', 'fault-object-limit'):
            packet = self.packets[name]
            with self.subTest(case=name), self.assertRaises(Rejected):
                plan(packet['snapshot'], packet['updates'], packet['mode'])
            self.assertEqual(self.expectations[name]['verdict'], 'unknown')

    def test_existing_destination_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'existing'
            path.mkdir()
            sentinel = path / 'keep.txt'
            sentinel.write_text('owned data')
            with patch.object(prepare, 'fixed_packets') as generate:
                with self.assertRaisesRegex(ValueError, 'DESTINATION_EXISTS'):
                    prepare.prepare(path, '1' * 40)
                generate.assert_not_called()
            self.assertEqual(sentinel.read_text(), 'owned data')

    def test_default_preparation_rejects_wrong_source_before_fixture_generation(self):
        with tempfile.TemporaryDirectory() as root:
            destination = Path(root) / 'new'
            with patch.object(prepare.subprocess, 'check_output', return_value='2' * 40), \
                 patch.object(prepare, 'fixed_packets') as generate:
                with self.assertRaisesRegex(ValueError, 'SOURCE_COMMIT_MISMATCH'):
                    prepare.prepare(destination, '1' * 40)
                generate.assert_not_called()
            self.assertFalse(destination.exists())

    def test_uncommitted_sources_are_not_packaged(self):
        def git_double(arguments, **kwargs):
            return '1' * 40 if arguments[1:3] == ['rev-parse', 'HEAD'] else b'unreviewed changed bytes'
        with tempfile.TemporaryDirectory() as root:
            destination = Path(root) / 'new'
            with patch.object(prepare.subprocess, 'check_output', side_effect=git_double), \
                 patch.object(prepare, 'fixed_packets') as generate:
                with self.assertRaisesRegex(ValueError, 'UNCOMMITTED_SOURCE'):
                    prepare.prepare(destination, '1' * 40)
                generate.assert_not_called()
            self.assertFalse(destination.exists())

    def test_context_manifest_and_update_profile_are_deterministic_and_data_only(self):
        with tempfile.TemporaryDirectory() as root:
            first = Path(root) / 'first'
            second = Path(root) / 'second'
            for destination in (first, second):
                with patch.object(prepare, 'fixed_packets', return_value=(copy.deepcopy(self.packets), copy.deepcopy(self.expectations))):
                    prepare_context(destination, '1' * 40)
            one = (first / 'manifest.json').read_bytes()
            self.assertEqual(one, (second / 'manifest.json').read_bytes())
            manifest = json.loads(one)
            self.assertEqual((first / 'tool/gitleaks').read_bytes(), INERT_TOOL)
            actual = {str(p.relative_to(first)) for p in first.rglob('*') if p.is_file()}
            self.assertEqual(actual, set(manifest['files']) | {'manifest.json'})
            for name, expected in manifest['files'].items():
                self.assertEqual(prepare.sha((first / name).read_bytes()), expected)
            original = (first / 'luojia_scanner/profiles/secret-v1.toml').read_bytes()
            update = (first / 'demo-rule-update.toml').read_bytes()
            self.assertNotIn(b'LJ-SECRET-MARKER', original)
            self.assertIn(b'LJ-SECRET-MARKER', update)
            self.assertEqual(manifest['profile_sha256'], prepare.sha(original))
            self.assertEqual(manifest['activation'], 'AUTHOR_SELF_CHECK_REQUIRED')
            self.assertEqual(manifest['cases']['marker-after-rule-update']['operation'], 'rules_v2')
            self.assertFalse(any('__pycache__' in name or name.endswith(('.tar', '.tgz')) for name in actual))

    def test_real_tool_reader_rejects_missing_and_corrupt_bytes(self):
        lock_path = ROOT / 'services/scanner/luojia_scanner/profiles/profile.lock.json'
        lock_raw = lock_path.read_bytes()
        for error in (FileNotFoundError('missing tool'), None):
            def read(path):
                if path == lock_path:
                    return lock_raw
                if error is not None:
                    raise error
                return INERT_TOOL
            with self.subTest(missing=error is not None), patch.object(Path, 'read_bytes', read):
                with self.assertRaises(FileNotFoundError if error else ValueError):
                    prepare.verified_tool_bytes()

    def test_real_preparation_refuses_corrupt_tool_before_creating_context(self):
        original_read = Path.read_bytes
        binary = ROOT / 'services/scanner/.local/tools/gitleaks-8.30.1-linux-amd64'
        def read(path):
            return INERT_TOOL if path == binary else original_read(path)
        with tempfile.TemporaryDirectory() as root, patch.object(Path, 'read_bytes', read), \
             patch.object(prepare, 'fixed_packets', return_value=(self.packets, self.expectations)):
            destination = Path(root) / 'must-not-exist'
            with self.assertRaisesRegex(ValueError, 'TOOL_INTEGRITY'):
                prepare.prepare(destination, '1' * 40, require_committed=False)
            self.assertFalse(destination.exists())


if __name__ == '__main__':
    unittest.main()
