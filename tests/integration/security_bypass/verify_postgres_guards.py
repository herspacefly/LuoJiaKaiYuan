"""Local guard tests only; no database, Docker or network calls."""
from pathlib import Path
from stat import S_IFDIR
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import Mock, patch

import run_postgres as pg


class PostgresGuardTests(unittest.TestCase):
    def test_bootstrap_copy_is_exact_and_container_readable_without_source_mutation(self):
        source = pg.ROOT / 'infra/platform/postgres-init.sh'
        before = (source.read_bytes(), source.stat().st_mode)
        with tempfile.TemporaryDirectory() as folder, patch.object(pg.os, 'chown') as chown:
            target = pg.bootstrap_copy(Path(folder))
            self.assertEqual(target.read_bytes(), before[0])
            self.assertEqual(target.stat().st_mode & 0o777, 0o500)
            chown.assert_called_once_with(target, 1000, 1000)
            with self.assertRaises(FileExistsError): pg.bootstrap_copy(Path(folder))
        self.assertEqual((source.read_bytes(), source.stat().st_mode), before)

    def root(self, **changes):
        return SimpleNamespace(parent=Path('/tmp'), name='luojia-c08-native-d09-guard',
            is_symlink=lambda: False, stat=lambda: SimpleNamespace(st_uid=0, st_mode=S_IFDIR | 0o700), **changes)

    def test_rejects_non_root_and_unapproved_parent_before_command(self):
        with patch.object(pg.os, 'getuid', return_value=1000), patch.object(pg.subprocess, 'check_output') as command:
            with self.assertRaises(ValueError): pg.check_root(self.root())
            command.assert_not_called()
        root = self.root();root.parent=Path('/opt')
        with patch.object(pg.os, 'getuid', return_value=0), patch.object(pg.subprocess, 'check_output') as command:
            with self.assertRaises(ValueError): pg.check_root(root)
            command.assert_not_called()

    def test_rejects_public_permissions_symlink_and_dirty_checkout(self):
        for mode, symlink, dirty in ((0o755, False, b''), (0o700, True, b''), (0o700, False, b' M source.py')):
            root=self.root();root.stat=lambda: SimpleNamespace(st_uid=0, st_mode=S_IFDIR | mode)
            root.is_symlink=lambda: symlink
            with self.subTest(mode=mode, symlink=symlink, dirty=bool(dirty)), \
                    patch.object(pg.os, 'getuid', return_value=0), \
                    patch.object(pg.subprocess, 'check_output', return_value=dirty):
                with self.assertRaises(ValueError): pg.check_root(root)

    def test_clean_private_checkout_passes_without_docker(self):
        with patch.object(pg.os, 'getuid', return_value=0), \
                patch.object(pg.subprocess, 'check_output', return_value=b'') as git, \
                patch.object(pg, 'command') as docker:
            pg.check_root(self.root())
            self.assertEqual(git.call_args.args[0], ['git', 'status', '--porcelain'])
            docker.assert_not_called()


if __name__ == '__main__':
    unittest.main()
