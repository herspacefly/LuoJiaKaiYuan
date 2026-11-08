"""Trusted synthetic input tests only. No scanner, package manager or fixture code runs."""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest
import zlib

from generate import C01, D01, HERE, LIMIT, ROOT, ZERO, generate, git, json_bytes, verify


class FixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workspace = tempfile.TemporaryDirectory(prefix='luojia-d03-tests-')
        cls.root = Path(cls.workspace.name)
        cls.output = cls.root / 'one'
        cls.manifest = generate(cls.output)
        cls.repo = cls.output / 'fixtures.git'
        cls.by_id = {c['id']: c for c in cls.manifest['cases']}

    @classmethod
    def tearDownClass(cls):
        cls.workspace.cleanup()

    def blob(self, oid):
        return git(self.repo, 'cat-file', 'blob', oid)

    def test_reproducibility_and_pinned_manifest(self):
        second = generate(self.root / 'two')
        self.assertEqual(self.manifest, second)
        self.assertEqual(json_bytes(second), (HERE / 'expected-manifest.json').read_bytes())
        self.assertEqual(len(self.manifest['cases']), len(self.by_id))
        self.assertEqual(verify(self.output), second)

    def test_actual_git_objects_and_strict_fsck(self):
        git(self.repo, 'fsck', '--strict', '--no-reflogs')
        for oid, info in self.manifest['objects'].items():
            actual = git(self.repo, 'cat-file', '-t', oid).strip().decode()
            size = int(git(self.repo, 'cat-file', '-s', oid))
            self.assertEqual((actual, size), (info['type'], info['bytes']))
            # Stream large payload validation; don't hold a 100 MiB blob in memory.
            path = self.repo / 'objects' / oid[:2] / oid[2:]
            decoder, digest, oid_hash = zlib.decompressobj(), hashlib.sha256(), hashlib.sha1()
            pending, header_done, count = b'', False, 0
            with path.open('rb') as stream:
                while compressed := stream.read(4096):
                    decoded = decoder.decompress(compressed)
                    oid_hash.update(decoded)
                    if not header_done:
                        pending += decoded
                        if b'\0' not in pending:
                            continue
                        header, decoded = pending.split(b'\0', 1)
                        self.assertEqual(header, f'{actual} {size}'.encode())
                        header_done = True
                    digest.update(decoded)
                    count += len(decoded)
            self.assertTrue(decoder.eof)
            self.assertEqual((oid_hash.hexdigest(), digest.hexdigest(), count),
                             (oid, info['sha256'], size))

    def test_d01_exact_bytes_and_extension_coverage(self):
        for row in json.loads(D01.read_bytes())['fixtures']:
            case = self.by_id[row['id']]
            for file in case['files'].values():
                self.assertEqual(file['blob_oid'], row['blob_oid'])
                self.assertEqual(self.blob(file['blob_oid']), row['content'].encode())
            if row['rule_id'].startswith('LJ-JS-'):
                self.assertEqual({Path(p).suffix for p in case['files']}, {'.js', '.jsx', '.ts', '.tsx'})
            if row['capability'] == 'sast' and row['polarity'] == 'negative':
                parents = git(self.repo, 'rev-list', '--parents', '-n', '1', case['commit_sha']).decode().split()[1:]
                positive = self.by_id[row['id'].replace('negative', 'positive')]
                self.assertEqual(parents, [positive['commit_sha']])
                self.assertEqual(case['scope'], 'candidate_tree_only')

    def test_removed_secret_is_still_reachable(self):
        design = json.loads(D01.read_bytes())
        start, secret, removed = [x['commit_oid'] for x in design['history']]
        self.assertNotIn(b'LJ_TEST_ONLY', git(self.repo, 'show', removed + ':secrets.txt'))
        reachable = git(self.repo, 'rev-list', removed).decode().splitlines()
        self.assertEqual(reachable, [removed, secret, start])
        self.assertIn(b'LJ_TEST_ONLY_DO_NOT_AUTHENTICATE', git(self.repo, 'show', secret + ':secrets.txt'))
        self.assertEqual(git(self.repo, 'rev-parse', 'refs/tags/annotated-secret^{}').strip().decode(), secret)
        renamed = self.by_id['secret-renamed']['commit_sha']
        self.assertEqual(git(self.repo, 'diff-tree', '--no-commit-id', '--name-status', '-M', '-r', secret, renamed),
                         b'R100\tsecrets.txt\trenamed.txt\n')

    def test_real_size_boundary_and_deleted_oversize_history(self):
        for name, delta in [('below', -1), ('equal', 0), ('above', 1)]:
            case = self.by_id['size-' + name]
            oid = case['files']['boundary.bin']['blob_oid']
            self.assertEqual(int(git(self.repo, 'cat-file', '-s', oid)), LIMIT + delta)
            self.assertEqual(case['expected'].startswith('reject'), delta > 0)
        removed = self.by_id['size-above-removed']['commit_sha']
        self.assertEqual(git(self.repo, 'ls-tree', removed), b'')
        above = self.by_id['size-above']['commit_sha']
        self.assertIn(above, git(self.repo, 'rev-list', removed).decode().splitlines())

    def test_transactions_reference_real_objects_and_zero_semantics(self):
        cases = json.loads((self.output / 'transactions.json').read_bytes())
        for row in cases:
            self.assertEqual(row['actual'], 'NOT_RUN')
            for update in row['updates']:
                for oid in (update['old_oid'], update['new_oid']):
                    if oid != ZERO:
                        git(self.repo, 'cat-file', '-e', oid)
        cross = next(c for c in cases if c['id'] == 'cross-ref')
        self.assertIn(cross['updates'][0]['new_oid'], cross['preexisting_refs'].values())
        multi = next(c for c in cases if c['id'] == 'multi-ref')
        self.assertEqual(len(multi['updates']), 2)
        self.assertEqual(multi['expected'], 'reject_all_refs_no_partial_update')
        deletion = next(c for c in cases if c['id'] == 'delete-only')
        self.assertEqual(deletion['updates'][0]['new_oid'], ZERO)

    def test_probes_remain_data_and_no_hook_execution(self):
        files = self.by_id['path-and-hook-probes']['files']
        self.assertEqual(files['outside-link']['mode'], '120000')
        self.assertEqual(self.blob(files['outside-link']['blob_oid']), b'../outside-marker.txt')
        self.assertEqual(files['vendor/inert']['mode'], '160000')
        self.assertIn(b'LJ_TEST_ONLY_HOOK_EXECUTED', self.blob(files['setup.py']['blob_oid']))
        self.assertFalse((self.repo / 'setup.py').exists())
        self.assertFalse(list(self.root.rglob('LJ_TEST_ONLY_HOOK_EXECUTED')))
        import io
        import tarfile
        with tarfile.open(fileobj=io.BytesIO(self.blob(files['traversal.tar']['blob_oid']))) as archive:
            members = archive.getmembers()  # Metadata only; never extract.
            self.assertIn('../outside-marker.txt', [m.name for m in members])
            self.assertTrue(any(m.issym() for m in members))
        self.assertFalse((self.root / 'outside-marker.txt').exists())

    def test_sca_and_intelligence_are_explicit_doubles(self):
        intelligence = json.loads((self.output / 'intelligence-double.json').read_bytes())
        self.assertIn('NOT_OFFICIAL', intelligence['kind'])
        vulnerability, malicious = intelligence['records']
        self.assertNotEqual(vulnerability['kind'], malicious['kind'])
        fixed = self.by_id['sca-npm-fixed']['files']['package-lock.json']['blob_oid']
        data = json.loads(self.blob(fixed))['packages']['node_modules/luojia-fixture']
        self.assertNotIn(data['version'], malicious['affected'])
        private = self.by_id['sca-npm-private-source']
        self.assertIn('source_requires_review', private['expected'])
        self.assertIn('coverage_gap', self.by_id['sca-range']['expected'])
        self.assertIn('block', self.by_id['sca-npm-v2-transitive']['expected'])

    def test_report_doubles_cover_forgery_failures_and_expiry(self):
        data = json.loads((self.output / 'reports-double.json').read_bytes())
        self.assertIn('UNTRUSTED', data['kind'])
        ids = {c['id'] for c in data['cases']}
        self.assertTrue({'unsigned-green', 'other-repository', 'old-head', 'old-policy', 'wrong-tree',
                         'expired', 'partial', 'tool-failed', 'tampered-output',
                         'writer-status-success', 'intelligence-stale', 'intelligence-missing'} <= ids)
        expired = next(c for c in data['cases'] if c['id'] == 'expired')
        self.assertEqual(expired['report']['expires_at'], data['clock'])
        self.assertTrue(all(c['expected'].startswith('reject') for c in data['cases']
                            if c['id'] != 'trusted-control-input'))
        baseline = json.loads(C01.read_bytes())
        for row in data['cases']:
            if 'report' in row:
                self.assertEqual(set(row['report']), set(baseline))
                self.assertEqual(set(row['report']['binding']), set(baseline['binding']))

    def test_no_real_scan_is_claimed(self):
        self.assertEqual(self.manifest['scanner_execution'], 'NOT_RUN')
        self.assertEqual(self.manifest['probe_execution'], 'NOT_RUN')
        self.assertTrue(all(c['actual'] == 'NOT_RUN' for c in self.manifest['cases']))
        native = [c for c in self.manifest['cases'] if c['category'] == 'native_secret']
        self.assertEqual(len(native), 20)
        self.assertEqual(len({c['rule_id'] for c in native}), 7)

    def test_refuses_existing_directory_without_modification(self):
        sentinel = self.root / 'existing'
        sentinel.mkdir()
        (sentinel / 'keep').write_bytes(b'keep')
        with self.assertRaises(FileExistsError):
            generate(sentinel)
        self.assertEqual(list(sentinel.iterdir()), [sentinel / 'keep'])
        self.assertEqual((sentinel / 'keep').read_bytes(), b'keep')

    def test_rejects_forged_manifest_and_extra_files(self):
        path = self.output / 'manifest.json'
        before = path.read_bytes()
        try:
            forged = json.loads(before)
            forged['scanner_execution'] = 'PASS'
            path.write_bytes(json_bytes(forged))
            with self.assertRaisesRegex(ValueError, 'bytes mismatch'):
                verify(self.output)
        finally:
            path.write_bytes(before)
        extra = self.repo / 'hooks/post-checkout'
        extra.parent.mkdir()
        extra.write_text('inert unexpected hook')
        try:
            with self.assertRaisesRegex(ValueError, 'unexpected or missing'):
                verify(self.output)
        finally:
            extra.unlink()
            extra.parent.rmdir()

    def test_rejects_tampered_object_and_ref(self):
        oid = self.by_id['history-clean']['commit_sha']
        path = self.repo / 'objects' / oid[:2] / oid[2:]
        before = path.read_bytes()
        try:
            path.write_bytes(b'not-a-git-object')
            with self.assertRaisesRegex(ValueError, 'bytes mismatch'):
                verify(self.output)
        finally:
            path.write_bytes(before)
        path = self.repo / 'refs/heads/clean'
        before = path.read_bytes()
        try:
            path.write_text(ZERO + '\n')
            with self.assertRaisesRegex(ValueError, 'bytes mismatch'):
                verify(self.output)
        finally:
            path.write_bytes(before)

    def test_rejects_filesystem_symlink_without_reading_target(self):
        link = self.output / 'outside'
        link.symlink_to('/LJ_TEST_ONLY_NONEXISTENT')
        try:
            with self.assertRaisesRegex(ValueError, 'symlinks are forbidden'):
                verify(self.output)
        finally:
            link.unlink()

    def test_rejects_special_node_without_opening_it(self):
        fifo = self.output / 'unexpected-fifo'
        os.mkfifo(fifo)
        try:
            with self.assertRaisesRegex(ValueError, 'special filesystem nodes'):
                verify(self.output)
        finally:
            fifo.unlink()

    def test_cli_success_and_existing_output_failure(self):
        output = self.root / 'cli'
        command = [sys.executable, str(HERE / 'generate.py')]
        for action in ('generate', 'verify'):
            result = subprocess.run(command + [action, str(output)], capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr.decode())
            self.assertIn(b'scanner/probes NOT_RUN', result.stdout)
        before = (output / 'manifest.json').read_bytes()
        result = subprocess.run(command + ['generate', str(output)], capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual((output / 'manifest.json').read_bytes(), before)
        (output / 'manifest.json').write_text('{}\n')
        result = subprocess.run(command + ['verify', str(output)], capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b'bytes mismatch', result.stderr)

    def test_ignores_host_git_environment_and_never_installs_template_hook(self):
        with tempfile.TemporaryDirectory(prefix='luojia-d03-hostile-env-') as temp:
            previous = {k: os.environ.get(k) for k in ('GIT_DIR', 'GIT_CONFIG_COUNT', 'GIT_TEMPLATE_DIR')}
            try:
                os.environ.update(GIT_DIR='/LJ_TEST_ONLY_NONEXISTENT', GIT_CONFIG_COUNT='invalid', GIT_TEMPLATE_DIR=temp)
                self.assertEqual(git(self.repo, 'rev-parse', '--is-bare-repository').strip(), b'true')
                self.assertFalse((self.repo / 'hooks').exists())
            finally:
                for key, value in previous.items():
                    if value is None:
                        os.environ.pop(key, None)
                    else:
                        os.environ[key] = value


if __name__ == '__main__':
    unittest.main(verbosity=2)
