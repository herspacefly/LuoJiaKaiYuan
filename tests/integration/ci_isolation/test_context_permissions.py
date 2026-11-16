"""Trusted synthetic build contexts and an explicit Docker substitute only."""
import ast
import contextlib
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import tempfile
import types
import unittest
from unittest import mock


RUNNER_ROOT = Path(__file__).resolve().parents[3] / 'infra/runner'
SOURCES = ('Dockerfile.actions-sample', 'actions_samples.py')
PRIVATE = ['docker', '--host', 'unix:///run/luojia-b04/docker.sock']


@contextlib.contextmanager
def umask(value):
    previous = os.umask(value)
    try:
        yield
    finally:
        os.umask(previous)


class BuildContextPermissionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='td04-synthetic-build-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.sources = self.root / 'sources'
        self.local = self.root / 'local'
        self.sources.mkdir(mode=0o700)
        self.local.mkdir(mode=0o700)
        self.contents = {name: ('trusted synthetic ' + name + '\n').encode() for name in SOURCES}
        for name, content in self.contents.items():
            (self.sources / name).write_bytes(content)
            (self.sources / name).chmod(0o600)
        (self.sources / 'isolation-policy.json').write_text('{"synthetic":true}\n')
        (self.sources / 'base-image.lock.json').write_text(json.dumps({'image': {
            'repository': 'synthetic/base', 'platform_digest': 'sha256:' + '1' * 64}}))
        # Extra source material is deliberately excluded from the build context.
        (self.sources / 'synthetic-private-config.json').write_text('{"private":true}\n')
        self.original = {'version': 'synthetic-controller'}
        self.controller = self.root / 'synthetic-controller.json'
        self.controller.write_text(json.dumps(self.original))
        self.receipt = self.root / 'synthetic-image-receipt.json'
        self.receipt.write_text(json.dumps({'base_content_id': 'sha256:' + '2' * 64,
            'base_image': 'synthetic/base@sha256:' + '1' * 64}))
        self.contexts = []
        self.commands = []
        self.writes = []
        self.fail_build = False

        def trusted_path(value):
            mapped = {
                '/opt/luojia/b04-demo/infra/runner/controller.json': self.controller,
                '/opt/luojia/b04-demo/image-receipt.json': self.receipt,
            }
            return mapped.get(str(value), Path(value))

        def require(condition, message):
            if not condition:
                raise ValueError(message)

        def private_json(path, config):
            self.writes.append((path, config))

        substitute = types.SimpleNamespace(require=require,
            sha=lambda value: hashlib.sha256(value).hexdigest(),
            command=self.docker_substitute, private_json=private_json)
        # Execute only the actual function under review. All external paths and
        # commands resolve to the above trusted fixtures/substitute, not Docker.
        filename = RUNNER_ROOT / 'actions_suite.py'
        tree = ast.parse(filename.read_text(), filename=str(filename))
        functions = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'prepare_sample']
        self.assertEqual(len(functions), 1)
        namespace = {'json': json, 'Path': trusted_path, 'ROOT': self.sources,
                     'tempfile': tempfile, 'shutil': shutil, 'demo': substitute, 'PRIVATE': PRIVATE}
        exec(compile(ast.Module(body=functions, type_ignores=[]), str(filename), 'exec'), namespace)
        self.prepare = namespace['prepare_sample']

    def docker_substitute(self, command, **options):
        self.commands.append((command, options))
        self.assertEqual(command[:3], PRIVATE)
        if command[3] == 'build':
            folder = Path(command[-1])
            self.contexts.append(folder)
            self.assertEqual(stat.S_IMODE(folder.stat().st_mode), 0o700)
            self.assertEqual({item.name for item in folder.iterdir()}, set(SOURCES))
            for name in SOURCES:
                target = folder / name
                self.assertEqual(target.read_bytes(), self.contents[name])
                self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o644)
                # Container COPY gets world-readable, non-executable sources;
                # the host still requires traversal of this private directory.
                self.assertTrue(target.stat().st_mode & stat.S_IROTH)
            self.assertEqual(command[4:6], ['--network=none', '--pull=false'])
            self.assertEqual(options['timeout'], 120)
            self.assertEqual(options['env'], {'PATH':'/usr/local/bin:/usr/bin:/bin',
                'HOME':str(self.local), 'DOCKER_BUILDKIT':'0'})
            if self.fail_build:
                raise RuntimeError('synthetic Docker build failure')
            return ''
        self.assertEqual(command[3:5], ['image', 'inspect'])
        return json.dumps([{'Id':'sha256:' + '3' * 64}])

    def test_fixed_sources_are_readable_under_restrictive_umask_without_opening_directory(self):
        for mask in (0o022, 0o077):
            with self.subTest(umask=oct(mask)), umask(mask):
                result = self.prepare(self.local)
                self.assertEqual(result['version'], self.original['version'])
                self.assertEqual(result['image_id'], 'sha256:' + '3' * 64)
                self.assertFalse(self.contexts[-1].exists())
                self.assertEqual(self.writes[-1][0], self.local / 'controller.json')
                for name in SOURCES:
                    self.assertEqual(stat.S_IMODE((self.sources / name).stat().st_mode), 0o600)

    def test_build_failure_removes_context_and_never_inspects_or_writes_config(self):
        self.fail_build = True
        with umask(0o077), self.assertRaisesRegex(RuntimeError, 'synthetic Docker build failure'):
            self.prepare(self.local)
        self.assertEqual(len(self.commands), 1)
        self.assertFalse(self.contexts[0].exists())
        self.assertEqual(self.writes, [])

    def test_mode_failure_refuses_before_docker_and_cleans_partial_context(self):
        original_chmod = Path.chmod

        def fail_sample_mode(target, mode, *args, **kwargs):
            if target.name == 'actions_samples.py' and target.parent.name.startswith('fixed-build-'):
                raise PermissionError('synthetic chmod denied')
            return original_chmod(target, mode, *args, **kwargs)

        with mock.patch.object(Path, 'chmod', fail_sample_mode), umask(0o077):
            with self.assertRaisesRegex(PermissionError, 'synthetic chmod denied'):
                self.prepare(self.local)
        self.assertEqual(self.commands, [])
        self.assertEqual(list(self.local.iterdir()), [])
        self.assertEqual(self.writes, [])

    def test_base_provenance_failure_never_builds(self):
        self.receipt.write_text(json.dumps({'base_content_id':'sha256:' + '2' * 64,
            'base_image':'synthetic/other@sha256:' + '1' * 64}))
        with self.assertRaisesRegex(ValueError, 'provenance drift'):
            self.prepare(self.local)
        self.assertEqual(self.commands, [])
        self.assertEqual(list(self.local.iterdir()), [])
        self.assertEqual(self.writes, [])


if __name__ == '__main__':
    unittest.main()
