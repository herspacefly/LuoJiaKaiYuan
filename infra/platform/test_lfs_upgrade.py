#!/usr/bin/env python3
"""Checks for the non-mutating LFS upgrade preparation."""
import configparser
import os
from pathlib import Path
import stat
import tempfile
import unittest

import lfs_upgrade


class LfsUpgradeTest(unittest.TestCase):
    def test_prepare_preserves_source_and_writes_private_complete_candidate(self):
        with tempfile.TemporaryDirectory(prefix='lfs-upgrade-unit-') as folder:
            root = Path(folder)
            source = root / 'app.ini'
            original = ('[server]\nROOT_URL = https://example.invalid/\nLFS_START_SERVER = false\n'
                        '[security]\nINSTALL_LOCK = true\n')
            source.write_text(original)
            source.chmod(0o600)
            output = root / 'prepared'
            receipt = lfs_upgrade.prepare(source, output)
            self.assertEqual(source.read_text(), original)
            self.assertEqual(receipt['status'], 'PREPARED_NOT_DEPLOYED')
            self.assertEqual(stat.S_IMODE(output.stat().st_mode), 0o700)
            for item in output.iterdir():
                self.assertEqual(stat.S_IMODE(item.stat().st_mode), 0o600)
            secret = (output / 'lfs_jwt_secret').read_text().strip()
            self.assertEqual(len(secret), 43)
            cfg = configparser.ConfigParser(interpolation=None)
            cfg.read(output / 'app.ini')
            self.assertTrue(cfg.getboolean('server', 'LFS_START_SERVER'))
            self.assertFalse(cfg.getboolean('server', 'LFS_ALLOW_PURE_SSH'))
            self.assertEqual(cfg.getint('server', 'LFS_MAX_FILE_SIZE'), 100_000_000)
            self.assertEqual(cfg.get('lfs', 'PATH'), '/var/lib/gitea/data/lfs')
            self.assertEqual(cfg.getint('repository.upload', 'MAX_FILES'), 1)

    def test_prepare_refuses_existing_output_without_changing_it(self):
        with tempfile.TemporaryDirectory(prefix='lfs-upgrade-unit-') as folder:
            root = Path(folder)
            source = root / 'app.ini'
            source.write_text('[server]\nROOT_URL = https://example.invalid/\n')
            source.chmod(0o600)
            output = root / 'prepared'
            output.mkdir()
            marker = output / 'keep'
            marker.write_text('unchanged')
            with self.assertRaises(FileExistsError):
                lfs_upgrade.prepare(source, output)
            self.assertEqual(marker.read_text(), 'unchanged')


if __name__ == '__main__':
    unittest.main()
