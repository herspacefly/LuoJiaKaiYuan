"""Unit checks for destructive-resource and operator/client separation boundaries."""
import copy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from luojia_gitea import verify_real as real
from luojia_gitea.client import GiteaError, Response


class SafetyTests(unittest.TestCase):
    def test_wrong_source_and_dirty_code_block_before_engine(self):
        head = SimpleNamespace(returncode=0, stdout='a'*40+'\n', stderr='')
        dirty = SimpleNamespace(returncode=1, stdout='', stderr='')
        with patch.object(real.manage, 'run', return_value=head), patch.object(real.manage, 'require_engine') as engine:
            with self.assertRaises(GiteaError) as exc: real.verify('b'*40)
            self.assertEqual(exc.exception.code, 'SOURCE_COMMIT_MISMATCH'); engine.assert_not_called()
        with patch.object(real.manage, 'run', side_effect=[head, dirty]), patch.object(real.manage, 'require_engine') as engine:
            with self.assertRaises(GiteaError) as exc: real.verify('a'*40)
            self.assertEqual(exc.exception.code, 'SOURCE_TREE_DIRTY'); engine.assert_not_called()

    def profile(self, folder, project):
        refs = real.manage.image_refs(real.manage.load_lock())
        model = {'name': project, 'services': {},
                 'volumes': {n: {'name': project+'_'+n} for n in
                             ('postgres_data', 'gitea_data', 'gitea_config', 'caddy_data', 'caddy_config')},
                 'networks': {n: {'name': project+'_'+n, 'internal': n != 'ingress'} for n in ('data', 'edge', 'ingress')},
                 'secrets': {n: {'file': str(folder/'secrets'/n), 'name': project+'_'+n} for n in real.manage.SECRET_NAMES}}
        for name in refs:
            model['services'][name] = {'image': refs[name], 'platform': 'linux/amd64', 'read_only': True,
                'cap_drop': ['ALL'], 'security_opt': ['no-new-privileges:true'], 'user': '1000:1000',
                'mem_limit': 128*1024**2, 'cpus': .5, 'pids_limit': 64,
                'networks': {n: {} for n in {'postgres': ['data'], 'gitea': ['data', 'edge'], 'caddy': ['edge', 'ingress']}[name]}}
        model['services']['caddy']['ports'] = [{'host_ip': '127.0.0.1', 'published': '25443', 'target': 8443, 'protocol': 'tcp'}]
        return model

    def test_cleanup_guard_rejects_shared_or_unsafe_resources(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(real, 'LOCAL', Path(tmp)):
            folder = Path(tmp)/'c02-test'; folder.mkdir(mode=0o700)
            project = 'luojia-c02-'+'a'*12
            model = self.profile(folder, project)
            real.guard(model, folder, project)
            def volume(p): p['volumes']['gitea_data']['name'] = 'maintenance-volume'
            def network(p): p['networks']['edge']['name'] = 'maintenance-edge'
            def port(p): p['services']['caddy']['ports'][0]['host_ip'] = '0.0.0.0'
            def secret(p): p['secrets']['gitea_secret_key']['file'] = '/host/main/secrets/key'
            def socket(p): p['services']['gitea']['volumes'] = [{'type': 'bind', 'source': '/var/run/docker.sock', 'read_only': True}]
            def image(p): p['services']['gitea']['image'] = 'gitea:latest'
            def privileged(p): p['services']['gitea']['privileged'] = True
            for mutate in (volume, network, port, secret, socket, image, privileged):
                with self.subTest(mutate=mutate.__name__):
                    changed = copy.deepcopy(model); mutate(changed)
                    with self.assertRaises(GiteaError): real.guard(changed, folder, project)
            with self.assertRaises(GiteaError): real.guard(model, folder, 'luojia-b02-'+'a'*8)

    def test_real_write_requires_explicit_flag_before_docker(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(real, 'verify') as verify, patch('sys.stdout', new_callable=io.StringIO):
            output = Path(tmp)/'report.json'
            rc = real.main(['--source-commit', 'a'*40, '--report', str(output)])
            self.assertEqual(rc, 2); verify.assert_not_called()
            self.assertEqual(json.loads(output.read_text())['result'], 'BLOCKED')

    def test_operator_http_errors_do_not_include_credentials_or_raw_body(self):
        api = object.__new__(real.FixtureAPI); api.base = 'https://fixture.invalid/api/v1'
        api.transport = lambda *args: Response(403, {}, b'sensitive-upstream-text')
        with self.assertRaises(GiteaError) as exc: api.call('DELETE', '/users/c02-owner/tokens/4', basic=('owner', 'private-password'))
        self.assertEqual(exc.exception.status, 403)
        self.assertNotIn('private-password', str(exc.exception)); self.assertNotIn('sensitive', str(exc.exception))


if __name__ == '__main__': unittest.main()
