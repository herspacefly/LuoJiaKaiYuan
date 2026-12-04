"""Regression guards for deployment failures and preservation of live changes."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from services.upstream_sync.deploy import enable_server


class DeploymentTests(unittest.TestCase):
    def test_rendered_healthcheck_compiles_and_services_stay_isolated(self):
        compose = Path(__file__).with_name('compose.yaml')
        environment = dict(os.environ, REPOSITORY_SERVICES_IMAGE='test-image:local',
            REPOSITORY_CONFIG_DIR='/tmp/config', REPOSITORY_STATE_DIR='/tmp/state',
            REPOSITORY_SOCKET_DIR='/tmp/socket', REPOSITORY_PROXY_GID='991')
        value = json.loads(subprocess.check_output(['docker', 'compose', '-f', str(compose),
            'config', '--format', 'json'], env=environment))
        compile(value['services']['sync-api']['healthcheck']['test'][-1], '<rendered-healthcheck>', 'exec')
        for service in value['services'].values():
            self.assertFalse(service.get('ports'))
            self.assertFalse(service.get('privileged'))
            self.assertTrue(service['read_only'])
            self.assertIn('ALL', service['cap_drop'])
            self.assertEqual(set(service['networks']), {'egress'})
            self.assertFalse(any('/var/lib/gitea' in volume['target'] or 'docker.sock' in volume['target'] for volume in service['volumes']))

    def test_parallel_live_edits_abort_before_any_service_mutation(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            platform = root / 'platform'; platform.mkdir()
            deployment = root / 'deployment'; deployment.mkdir()
            backup = deployment / 'backup'; backup.mkdir()
            relative = '.local/office.Caddyfile'
            config = platform / relative; config.parent.mkdir()
            config.write_text('Original proxy configuration\n')
            digest = hashlib.sha256(config.read_bytes()).hexdigest()
            (backup / 'manifest.json').write_text(json.dumps({'before_sha256': {relative: digest}}))
            (deployment / 'backup-path').write_text(str(backup))
            config.write_text('Another maintainer changed this configuration\n')
            before = config.read_bytes()
            argv = ['enable_server.py', '--platform-dir', str(platform), '--deployment-dir', str(deployment), '--asset', str(root / 'asset.js')]
            with patch('sys.argv', argv), patch.object(enable_server.subprocess, 'run') as run:
                with self.assertRaisesRegex(RuntimeError, 'Live file changed since backup'):
                    enable_server.main()
                run.assert_not_called()
            self.assertEqual(config.read_bytes(), before)


if __name__ == '__main__':
    unittest.main()
