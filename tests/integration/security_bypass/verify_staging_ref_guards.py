"""Real temporary Git; a PR read must observe restored refs after a stale probe."""
from pathlib import Path
import os
import stat
import subprocess
import tempfile
from types import SimpleNamespace
import unittest

import bootstrap
from c03.app import BoundaryError
from staging_control import StagingSuite, native


class RefRestoration(unittest.TestCase):
    def test_private_operator_umask_keeps_only_git_refs_readable(self):
        with tempfile.TemporaryDirectory(prefix='d09-ref-permissions-') as folder:
            repo = Path(folder)
            native.git(repo, 'init', '-q')
            tree = native.git(repo, 'mktree', input_bytes=b'').decode().strip()
            def commit(parent):
                return native.git(repo, '-c', 'user.name=D09 synthetic fixture', '-c', 'user.email=d09@example.invalid',
                    'commit-tree', tree, *(['-p', parent] if parent else []), input_bytes=b'fixed\n').decode().strip()
            base = commit(None)
            head = commit(base)
            previous = os.umask(0o077)
            try:
                for oid in (base, head, base):
                    native.git(repo, 'update-ref', 'refs/heads/main', oid)
                    path = repo / '.git/refs/heads/main'
                    self.assertEqual(path.read_text().strip(), oid)
                    self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o644)
                secret = repo / 'private-control-file'
                secret.write_text('synthetic')
                self.assertEqual(stat.S_IMODE(secret.stat().st_mode), 0o600)
            finally:
                os.umask(previous)

    def test_rejection_record_reads_pr_only_after_ref_restore(self):
        self.check_probe(accepted=False)

    def test_unexpected_acceptance_still_restores_and_fails(self):
        self.check_probe(accepted=True)

    def check_probe(self, *, accepted):
        with tempfile.TemporaryDirectory(prefix='d09-ref-guard-') as folder:
            repo = Path(folder)
            def git(*args, data=None):
                return subprocess.check_output(['git', '-C', str(repo), *args], input=data).decode().strip()
            git('init', '-q')
            tree = git('mktree', data=b'')
            identity = ['-c', 'user.name=D09 synthetic fixture', '-c', 'user.email=d09@example.invalid']
            base = git(*identity, 'commit-tree', tree, data=b'base\n')
            head = git(*identity, 'commit-tree', tree, '-p', base, data=b'head\n')
            git('update-ref', 'refs/heads/main', base)
            git('update-ref', 'refs/heads/pr-success', head)
            refs = lambda: dict(line.split() for line in git('for-each-ref', '--format=%(refname) %(objectname)').splitlines())
            before = refs()
            for ref, old, moved in [('refs/heads/pr-success', head, base), ('refs/heads/main', base, head)]:
                records = []
                def commit(binding, callback):
                    self.assertEqual(refs()[ref], moved)
                    if not accepted:
                        raise BoundaryError('REF_TRANSACTION_REJECTED', 409)
                def record(*args, **kwargs):
                    self.assertEqual(refs(), before, 'PR read while refs are temporarily invalid')
                    self.assertEqual(kwargs['refs_during_rejection'][ref], moved)
                    records.append(kwargs)
                suite = SimpleNamespace(repo=repo, refs=refs,
                    adapter=SimpleNamespace(writer=SimpleNamespace(commit=commit)), record=record)
                if accepted:
                    with self.assertRaisesRegex(ValueError, 'Changed Git ref was accepted'):
                        StagingSuite.stale_ref_negative(suite, ref, old, moved, {})
                    self.assertFalse(records)
                else:
                    StagingSuite.stale_ref_negative(suite, ref, old, moved, {})
                    self.assertEqual(len(records), 1)
                    self.assertEqual(records[0]['error'], 'REF_TRANSACTION_REJECTED')
                self.assertEqual(refs(), before)


if __name__ == '__main__':
    unittest.main()
