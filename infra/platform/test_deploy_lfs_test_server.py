import configparser
import json
import os
from pathlib import Path
import stat
import tempfile
import unittest

import deploy_lfs_test_server as deployment


class DeployLfsTestServerTests(unittest.TestCase):
    def fixture(self, root):
        platform = root / 'platform'
        (platform / '.local/secrets').mkdir(parents=True)
        (platform / 'gitea-custom/templates/custom').mkdir(parents=True)
        (platform / 'gitea-custom/public/assets/css').mkdir(parents=True)
        (platform / 'gitea-custom/public/assets').mkdir(parents=True, exist_ok=True)
        app = platform / '.local/app.ini'
        app.write_text('APP_NAME = 珞珈开源\n[server]\nROOT_URL = https://localhost:18443/\nLFS_START_SERVER = false\n[database]\nPASSWD = keep-secret\n')
        app.chmod(0o600)
        (platform / 'gitea-custom/templates/custom/header.tmpl').write_text(
            '<link rel="stylesheet" href="{{AssetUrlPrefix}}/css/luojia.css?v=9">\n<script src="chat.js"></script>\n')
        (platform / 'gitea-custom/templates/custom/footer.tmpl').write_text(
            '<script src="existing-chat.js"></script>\n')
        (platform / 'gitea-custom/public/assets/css/luojia.css').write_text('.existing-chat{}\n')
        source = root / 'source/public/assets'
        source.mkdir(parents=True)
        (source / 'luojia-lfs.js').write_text('const LFS = true;\n')
        (source / 'luojia-file-view.js').write_text('const PREVIEW = true;\n')
        return platform, root / 'source'

    def test_apply_preserves_existing_ui_and_creates_private_recoverable_delta(self):
        with tempfile.TemporaryDirectory(prefix='lfs-server-deploy-') as folder:
            platform, source = self.fixture(Path(folder))
            receipt = deployment.apply(platform, source,
                'https://121.199.46.119:18443', stamp='20261127T000000Z')
            self.assertEqual(receipt['status'], 'APPLIED_RESTART_REQUIRED')
            parser = configparser.ConfigParser(interpolation=None)
            parser.read_string('[DEFAULT]\n' + (platform / '.local/app.ini').read_text())
            self.assertEqual(parser.get('server', 'ROOT_URL'),
                             'https://121.199.46.119:18443/')
            self.assertTrue(parser.getboolean('server', 'LFS_START_SERVER'))
            self.assertEqual(parser.getint('server', 'LFS_MAX_FILE_SIZE'), 100_000_000)
            self.assertEqual(parser.get('database', 'PASSWD'), 'keep-secret')
            footer = (platform / 'gitea-custom/templates/custom/footer.tmpl').read_text()
            self.assertIn('existing-chat.js', footer)
            self.assertEqual(footer.count('luojia-lfs.js'), 1)
            self.assertEqual(footer.count('luojia-file-view.js'), 1)
            header = (platform / 'gitea-custom/templates/custom/header.tmpl').read_text()
            self.assertIn('chat.js', header)
            self.assertIn('luojia.css?v=20261127-lfs1', header)
            css = (platform / 'gitea-custom/public/assets/css/luojia.css').read_text()
            self.assertIn('.existing-chat{}', css)
            self.assertEqual(css.count(deployment.CSS_MARKER), 1)
            secret = platform / '.local/secrets/lfs_jwt_secret'
            self.assertEqual(stat.S_IMODE(secret.stat().st_mode), 0o600)
            override = json.loads((platform / 'lfs-test.override.json').read_text())
            self.assertEqual(override['services']['gitea']['volumes'][0]['target'],
                             '/run/secrets/lfs_jwt_secret')
            backup = platform / '.local/lfs-deploy-backup-20261127T000000Z'
            self.assertEqual(stat.S_IMODE(backup.stat().st_mode), 0o700)
            self.assertIn('keep-secret', (backup / 'app.ini').read_text())
            self.assertEqual(stat.S_IMODE((backup / 'app.ini').stat().st_mode), 0o600)

    def test_dry_run_does_not_change_platform(self):
        with tempfile.TemporaryDirectory(prefix='lfs-server-deploy-') as folder:
            platform, source = self.fixture(Path(folder))
            before = (platform / '.local/app.ini').read_bytes()
            result = deployment.inspect(platform, source,
                                        'https://121.199.46.119:18443')
            self.assertEqual(result['status'], 'READY_TO_APPLY')
            self.assertEqual((platform / '.local/app.ini').read_bytes(), before)
            self.assertFalse((platform / '.local/secrets/lfs_jwt_secret').exists())

    def test_rejects_ambiguous_origin_and_public_app_config(self):
        with tempfile.TemporaryDirectory(prefix='lfs-server-deploy-') as folder:
            platform, source = self.fixture(Path(folder))
            with self.assertRaises(deployment.Refused):
                deployment.inspect(platform, source, 'http://121.199.46.119:18443')
            (platform / '.local/app.ini').chmod(0o644)
            with self.assertRaises(deployment.Refused):
                deployment.inspect(platform, source, 'https://121.199.46.119:18443')


if __name__ == '__main__':
    unittest.main()
