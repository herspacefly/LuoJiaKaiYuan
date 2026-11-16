import importlib.util
import copy
import json
import os
from pathlib import Path
import tempfile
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

    def test_named_bridge_empty_pools_and_firewall_booleans_are_mandatory(self):
        configuration = json.loads((Path(__file__).parents[1] / 'runtime/daemon.json').read_text())
        self.assertEqual(configuration['bridge'], 'lj-b04-ci')
        self.assertEqual(configuration['default-address-pools'], [])
        for key, value in [('bridge', 'none'), ('bridge', 'docker0'), ('bridge', 'foreign'),
                           ('default-address-pools', None), ('default-address-pools', [{'base': '10.0.0.0/8', 'size': 24}]),
                           ('iptables', True), ('iptables', 0), ('ip6tables', True), ('ip-forward', True),
                           ('ip-masq', True), ('ipv6', True), ('bip', '198.18.255.253/30')]:
            changed = copy.deepcopy(configuration)
            changed[key] = value
            with self.subTest(key=key, value=value), self.assertRaisesRegex(RuntimeError, 'configuration drift'):
                setup.validate_runtime_configuration(changed)
        configuration.pop('default-address-pools')
        with self.assertRaises(RuntimeError):
            setup.validate_runtime_configuration(configuration)

    def test_private_bridge_prestart_and_exact_daemon_arguments_required(self):
        service = (Path(__file__).parents[1] / 'runtime/luojia-b04-docker.service').read_text()
        setup.validate_runtime_service(service)
        for altered in (service.replace(setup.NETWORK_PRESTART + '\n', ''),
                        service.replace('runtime_network.py ensure', 'runtime_network.py rollback'),
                        service.replace('--containerd-plugins-namespace=luojia-b04-plugins',
                                        '--containerd-plugins-namespace=luojia-b04-plugins --default-address-pool=base=10.0.0.0/8,size=24'),
                        service + '\nExecStart=/usr/bin/dockerd\n'):
            with self.subTest(service=altered[-80:]), self.assertRaises(RuntimeError):
                setup.validate_runtime_service(altered)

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


class UnitInstallationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='tb04-unit-install-test-')
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.source = self.folder / 'source' / 'luojia-b04-docker.service'
        self.target = self.folder / 'installed' / self.source.name
        self.backup = self.folder / 'backup'
        for folder in (self.source.parent, self.target.parent, self.backup):
            folder.mkdir(mode=0o700)
        desired = (Path(__file__).parents[1] / 'runtime' / self.source.name).read_bytes()
        self.source.write_bytes(desired)
        self.legacy = desired.replace((setup.NETWORK_PRESTART + '\n').encode(), b'')

    def install(self):
        setup.install_runtime_unit(self.source, self.target, backup_dir=self.backup, owner_uid=os.geteuid())

    def test_only_exact_legacy_unit_gets_prestart_upgrade_and_private_backup(self):
        self.target.write_bytes(self.legacy)
        self.install()
        self.assertEqual(self.target.read_bytes(), self.source.read_bytes())
        old = self.backup / 'previous-docker.service'
        self.assertEqual(old.read_bytes(), self.legacy)
        self.assertEqual(old.stat().st_mode & 0o777, 0o600)
        self.install()
        self.assertEqual(old.read_bytes(), self.legacy)
        self.assertEqual(list(self.target.parent.iterdir()), [self.target])

    def test_new_unit_install_is_exact_and_does_not_create_fake_backup(self):
        self.install()
        self.assertEqual(self.target.read_bytes(), self.source.read_bytes())
        self.assertEqual(list(self.backup.iterdir()), [])

    def test_foreign_existing_unit_is_preserved(self):
        self.target.write_text('foreign service with same filename\n')
        before = self.target.read_bytes()
        with self.assertRaisesRegex(RuntimeError, 'existing unit differs'):
            self.install()
        self.assertEqual(self.target.read_bytes(), before)
        self.assertEqual(list(self.backup.iterdir()), [])

    def test_linked_hardlinked_or_other_writable_target_is_not_replaced(self):
        self.target.symlink_to(self.source)
        with self.assertRaises(RuntimeError):
            self.install()
        self.target.unlink()
        self.target.write_bytes(self.legacy)
        link = self.folder / 'unit-hardlink'
        os.link(self.target, link)
        with self.assertRaises(RuntimeError):
            self.install()
        link.unlink()
        self.target.chmod(0o666)
        with self.assertRaises(RuntimeError):
            self.install()
        self.assertEqual(self.target.read_bytes(), self.legacy)

    def test_unknown_backup_or_nonprivate_backup_directory_refuses_upgrade(self):
        self.target.write_bytes(self.legacy)
        old = self.backup / 'previous-docker.service'
        old.write_bytes(b'unknown prior unit')
        old.chmod(0o600)
        with self.assertRaisesRegex(RuntimeError, 'backup differs'):
            self.install()
        self.assertEqual(self.target.read_bytes(), self.legacy)
        old.unlink()
        self.backup.chmod(0o755)
        with self.assertRaisesRegex(RuntimeError, 'backup directory unsafe'):
            self.install()
        self.assertEqual(self.target.read_bytes(), self.legacy)
