"""No-service tests for SSH identity checks and protection of non-probe data."""
import copy
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

import verify_ssh


class SshProbeTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='b02-ssh-unit-')
        self.addCleanup(self.temp.cleanup)
        self.local = Path(self.temp.name)
        self.folder = self.local / 'ssh-probe-unit'
        self.folder.mkdir(mode=0o700)
        self.project = 'luojia-b02-ssh-123456789abc'
        self.main = 'luojia-b02-12345678'
        patch = mock.patch.object(verify_ssh.manage, 'LOCAL', self.local)
        patch.start(); self.addCleanup(patch.stop)

    def profile(self, folder=None, project=None):
        folder, project = folder or self.folder, project or self.project
        refs = verify_ssh.manage.image_refs(verify_ssh.manage.load_lock())
        return {'name': project, 'services': {
            'gitea': {'image': refs['gitea'], 'volumes': [], 'networks': {'data': {}, 'ssh_ingress': {}},
                      'ports': [{'host_ip': '127.0.0.1', 'target': 2222, 'published': '42123'}]},
            'postgres': {'image': refs['postgres'], 'volumes': [], 'networks': {'data': {}}}},
            'volumes': {name: {'name': project + '_' + name} for name in ('postgres_data', 'gitea_data', 'gitea_config')},
            'networks': {'data': {'name': project + '_data', 'internal': True},
                         'ssh_ingress': {'name': project + '_ssh_ingress', 'internal': False}},
            'secrets': {name: {'file': str(folder / 'secrets' / name)} for name in verify_ssh.manage.SECRET_NAMES}}

    def test_guard_accepts_only_owned_isolated_profile(self):
        verify_ssh.guard_profile(self.profile(), self.folder, self.project, self.main)

    def test_guard_rejects_shared_data_credentials_networks_and_public_ports(self):
        mutations = {
            'main project': lambda m: m.update(name=self.main),
            'main volume': lambda m: m['volumes']['gitea_data'].update(name=self.main + '_gitea_data'),
            'external volume': lambda m: m['volumes']['gitea_data'].update(external=True),
            'main credentials': lambda m: m['secrets']['gitea_secret_key'].update(file=str(self.local / 'secrets/gitea_secret_key')),
            'main network': lambda m: m['networks']['data'].update(name=self.main + '_data'),
            'public SSH': lambda m: m['services']['gitea']['ports'][0].update(host_ip='0.0.0.0'),
            'socket mount': lambda m: m['services']['gitea']['volumes'].append({'type': 'bind', 'source': '/var/run/docker.sock', 'read_only': True}),
        }
        for name, mutate in mutations.items():
            profile = copy.deepcopy(self.profile()); mutate(profile)
            with self.subTest(name=name), self.assertRaises(verify_ssh.manage.Refused):
                verify_ssh.guard_profile(profile, self.folder, self.project, self.main)

    def test_wrong_key_test_cannot_accept_connection_refusal_or_timeouts(self):
        verify_ssh.ssh_outcome(subprocess.CompletedProcess([], 255, '', 'Permission denied (publickey).'))
        for text in ('connection refused', 'connection timed out', 'Host key verification failed'):
            with self.subTest(text=text), self.assertRaises(verify_ssh.manage.Refused):
                verify_ssh.ssh_outcome(subprocess.CompletedProcess([], 255, '', text))

    def test_positive_auth_requires_expected_identity_and_no_shell(self):
        text = "Hi there, b02-ssh-probe! You've successfully authenticated, but Gitea does not provide shell access."
        verify_ssh.ssh_outcome(subprocess.CompletedProcess([], 1, text, ''), 'b02-ssh-probe')
        for result in (subprocess.CompletedProcess([], 255, text, ''), subprocess.CompletedProcess([], 1, text.replace('b02-ssh-probe', 'foreign'), ''),
                       subprocess.CompletedProcess([], 0, 'successfully authenticated with a shell', '')):
            with self.subTest(result=result), self.assertRaises(verify_ssh.manage.Refused):
                verify_ssh.ssh_outcome(result, 'b02-ssh-probe')

    def test_failed_startup_cleans_only_the_new_disposable_project(self):
        calls = []
        def run(args, **kwargs):
            calls.append(args)
            return subprocess.CompletedProcess(args, 1 if 'up' in args else 0, '', '')
        with mock.patch.object(verify_ssh.manage, 'check'), mock.patch.object(verify_ssh.manage, 'require_engine'), \
             mock.patch.object(verify_ssh.manage, 'settings', return_value={'COMPOSE_PROJECT_NAME': self.main}), \
             mock.patch.object(verify_ssh, 'make_profile', side_effect=lambda folder, project, port: self.profile(folder, project)), \
             mock.patch.object(verify_ssh.manage, 'run', side_effect=run):
            report = verify_ssh.probe()
        self.assertEqual(report['result'], 'FAIL')
        self.assertTrue(report['cleanup'].startswith('PASS'))
        cleanup = [call for call in calls if 'down' in call]
        self.assertEqual(len(cleanup), 1)
        self.assertNotIn(self.main, cleanup[0])
        self.assertIn('--volumes', cleanup[0])
        self.assertFalse(any(path.name.startswith('ssh-probe-') and path != self.folder for path in self.local.iterdir()))


if __name__ == '__main__':
    unittest.main()
