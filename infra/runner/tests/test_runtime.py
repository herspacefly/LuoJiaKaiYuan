import importlib.util
import copy
import json
from pathlib import Path
import unittest
import tomllib
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('setup_runtime', Path(__file__).parents[1] / 'setup_runtime.py')
setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup)


class MountOwnershipTests(unittest.TestCase):
    def test_plugin_namespace_requires_explicit_supported_cli_option(self):
        service = (Path(__file__).parents[1] / 'runtime/luojia-b04-docker.service').read_text()
        setup.validate_runtime_service(service)
        with self.assertRaisesRegex(RuntimeError, 'CLI option missing'):
            setup.validate_runtime_service(service.replace(' --containerd-plugins-namespace=luojia-b04-plugins', ''))

    def test_containerd_four_old_grpc_section_is_refused(self):
        configuration = tomllib.loads((Path(__file__).parents[1] / 'runtime/containerd.toml').read_text())
        setup.validate_containerd_configuration(configuration)
        wrong = copy.deepcopy(configuration)
        wrong['grpc'] = wrong['plugins'].pop('io.containerd.server.v1.grpc')
        with self.assertRaisesRegex(RuntimeError, 'containerd configuration drift'):
            setup.validate_containerd_configuration(wrong)

    def test_shared_containerd_or_namespace_is_refused(self):
        configuration = json.loads((Path(__file__).parents[1] / 'runtime/daemon.json').read_text())
        setup.validate_runtime_configuration(configuration)
        for key, value in [('containerd', '/run/containerd/containerd.sock'),
                           ('containerd-namespace', 'moby'), ('hosts', ['unix:///var/run/docker.sock'])]:
            changed = copy.deepcopy(configuration)
            changed[key] = value
            with self.subTest(key=key), self.assertRaisesRegex(RuntimeError, 'configuration drift'):
                setup.validate_runtime_configuration(changed)

    def facts(self, **changed):
        mount = {'target': '/var/lib/luojia-b04', 'source': '/dev/loop0',
                 'fstype': 'ext4', 'options': 'rw,nosuid,nodev,relatime'}
        mount.update(changed)
        return json.dumps({'filesystems': [mount]})

    def test_exact_bounded_runtime_mount(self):
        with patch.object(setup, 'run', side_effect=[self.facts(), '/var/lib/luojia-b04.ext4']):
            setup.verify_mount()

    def test_foreign_backing_file_is_refused(self):
        with patch.object(setup, 'run', side_effect=[self.facts(), '/var/lib/other.ext4']):
            with self.assertRaisesRegex(RuntimeError, 'foreign backing'):
                setup.verify_mount()

    def test_foreign_or_unsafe_mount_never_proceeds(self):
        for changed in ({'source': '/dev/vda3'}, {'options': 'rw'}, {'fstype': 'xfs'},
                        {'target': '/var/lib/docker'}):
            with self.subTest(changed=changed), patch.object(setup, 'run', return_value=self.facts(**changed)) as run:
                with self.assertRaisesRegex(RuntimeError, 'foreign or unsafe'):
                    setup.verify_mount()
                self.assertEqual(run.call_count, 1)
