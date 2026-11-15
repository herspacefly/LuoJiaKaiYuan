"""Private fixture UID preparation; no Docker or real credentials."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import run
import provision


class FixtureMountTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.folder.chmod(0o700)
        (self.folder / 'secrets').mkdir(mode=0o700)
        self.paths = [self.folder / 'app.ini'] + [self.folder / 'secrets' / name for name in
                     (*run.b03.manage.SECRET_NAMES, 'gitea_signing_key', 'gitea_signing_key.pub')]
        for path in self.paths:
            run.b03.manage.private_file(path, 'synthetic fixture material\n')

    def test_root_changes_only_exact_private_files_without_opening_modes(self):
        with patch.object(provision.os, 'geteuid', return_value=0), \
             patch.object(provision.os, 'fchown') as chown:
            result = provision.prepare_private_mounts(self.folder)
        self.assertEqual(chown.call_count, len(self.paths))
        self.assertTrue(all(call.args[1:] == (1000, 1000) for call in chown.call_args_list))
        self.assertEqual(result['private_files'], len(self.paths))
        self.assertEqual(self.folder.stat().st_mode & 0o777, 0o700)
        self.assertEqual((self.folder / 'secrets').stat().st_mode & 0o777, 0o700)
        self.assertTrue(all(p.stat().st_mode & 0o777 == 0o600 for p in self.paths))

    def test_uid1000_needs_no_ownership_mutation(self):
        with patch.object(provision.os, 'geteuid', return_value=1000), \
             patch.object(provision.os, 'fchown') as chown:
            result = provision.prepare_private_mounts(self.folder)
        chown.assert_not_called()
        self.assertFalse(result['ownership_changed'])

    def test_unsupported_operator_uid_refused(self):
        with patch.object(provision.os, 'geteuid', return_value=1001), \
             patch.object(provision.os, 'fchown') as chown:
            with self.assertRaisesRegex(run.b03.manage.Refused, 'D02_FIXTURE_OPERATOR_UID'):
                provision.prepare_private_mounts(self.folder)
        chown.assert_not_called()

    def test_secret_symlink_refused_before_any_chown(self):
        self.paths[-1].unlink()
        self.paths[-1].symlink_to(self.paths[0])
        with patch.object(provision.os, 'geteuid', return_value=0), \
             patch.object(provision.os, 'fchown') as chown:
            with self.assertRaises(run.b03.manage.Refused):
                provision.prepare_private_mounts(self.folder)
        chown.assert_not_called()

    def test_secret_directory_symlink_refused(self):
        other = self.folder / 'outside'
        (self.folder / 'secrets').rename(other)
        (self.folder / 'secrets').symlink_to(other, target_is_directory=True)
        with patch.object(provision.os, 'fchown') as chown:
            with self.assertRaises(run.b03.manage.Refused):
                provision.prepare_private_mounts(self.folder)
        chown.assert_not_called()

    def test_less_private_file_refused_before_any_chown(self):
        self.paths[-1].chmod(0o644)
        with patch.object(provision.os, 'geteuid', return_value=0), \
             patch.object(provision.os, 'fchown') as chown:
            with self.assertRaisesRegex(run.b03.manage.Refused, 'D02_FIXTURE_PRIVATE_FILE'):
                provision.prepare_private_mounts(self.folder)
        chown.assert_not_called()

    def test_hard_link_cannot_chown_a_file_outside_the_exact_fixture_set(self):
        self.paths[-1].unlink()
        self.paths[-1].hardlink_to(self.paths[0])
        with patch.object(provision.os, 'geteuid', return_value=0), \
             patch.object(provision.os, 'fchown') as chown:
            with self.assertRaisesRegex(run.b03.manage.Refused, 'D02_FIXTURE_PRIVATE_FILE'):
                provision.prepare_private_mounts(self.folder)
        chown.assert_not_called()

    def test_fifo_is_rejected_without_waiting_for_a_writer(self):
        self.paths[-1].unlink()
        os.mkfifo(self.paths[-1], 0o600)
        with patch.object(provision.os, 'geteuid', return_value=0), \
             patch.object(provision.os, 'fchown') as chown:
            with self.assertRaisesRegex(run.b03.manage.Refused, 'D02_FIXTURE_PRIVATE_FILE'):
                provision.prepare_private_mounts(self.folder)
        chown.assert_not_called()


if __name__ == '__main__':
    unittest.main()
