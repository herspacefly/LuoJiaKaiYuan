"""Tests for the release verifier (no network, temporary files only)."""
import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import verify_release


def write(path, text):
    path.write_text(text, encoding='utf-8')
    return hashlib.sha256(path.read_bytes()).hexdigest()


class VerifyReleaseTests(unittest.TestCase):
    def setUp(self):
        self.folder = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(self.folder)
        self.app = self.root / 'app.py'
        self.digest = write(self.app, 'def handler():\n    return 1\n')
        self.manifest = self.root / 'manifest.json'

    def save(self, files):
        self.manifest.write_text(json.dumps({'files': files}), encoding='utf-8')

    def test_valid_manifest_verifies_with_the_running_interpreter(self):
        self.save([{'path': str(self.app), 'sha256': self.digest}])
        self.assertEqual(verify_release.main(
            ['--manifest', str(self.manifest), '--python', sys.executable]), 0)

    def test_digest_mismatch_is_reported(self):
        self.save([{'path': str(self.app), 'sha256': '0' * 64}])
        self.assertEqual(verify_release.main(
            ['--manifest', str(self.manifest), '--python', sys.executable]), 1)

    def test_missing_file_is_reported(self):
        self.save([{'path': str(self.root / 'absent.py'), 'sha256': '0' * 64}])
        self.assertEqual(verify_release.main(
            ['--manifest', str(self.manifest), '--python', sys.executable]), 1)

    def test_syntax_error_is_detected_by_the_target_interpreter(self):
        broken = self.root / 'broken.py'
        digest = write(broken, 'def broken(:\n    pass\n')
        self.save([{'path': str(broken), 'sha256': digest}])
        self.assertEqual(verify_release.main(
            ['--manifest', str(self.manifest), '--python', sys.executable]), 1)

    def test_manifest_rejects_relative_paths_and_duplicates(self):
        self.save([{'path': 'relative.py', 'sha256': '0' * 64}])
        with self.assertRaises(ValueError):
            verify_release.load_manifest(str(self.manifest))
        self.save([{'path': str(self.app), 'sha256': '0' * 64},
                   {'path': str(self.app), 'sha256': '0' * 64}])
        with self.assertRaises(ValueError):
            verify_release.load_manifest(str(self.manifest))

    def test_probe_failure_is_reported(self):
        self.save([{'path': str(self.app), 'sha256': self.digest}])
        with patch.object(verify_release, 'probe', return_value=['probe fail']):
            self.assertEqual(verify_release.main(
                ['--manifest', str(self.manifest), '--python', sys.executable,
                 '--probe', 'https://example.invalid/healthz']), 1)


if __name__ == '__main__':
    unittest.main()