"""Offline upgrades and official account API behavior; no real credentials."""
import configparser
from pathlib import Path
import tempfile
import unittest

import repository_onboarding as onboarding


class UpgradeTests(unittest.TestCase):
    def test_upgrade_preserves_secrets_and_unrelated_settings_and_is_idempotent(self):
        original = ('APP_NAME = Example\n[database]\nPASSWD = synthetic-only\n'
                    '[repository]\nUSER_MAX_CREATION_LIMIT=0\nDISABLE_HTTP_GIT=false\n'
                    '[security]\nEGRESS_MODE=strict\nDISABLE_GIT_HOOKS=true\n')
        upgraded = onboarding.render(original)
        self.assertEqual(upgraded, onboarding.render(upgraded))
        self.assertIn('PASSWD = synthetic-only', upgraded)
        self.assertIn('DISABLE_GIT_HOOKS=true', upgraded)
        self.assertIn('DISABLE_HTTP_GIT=false', upgraded)
        cfg = configparser.ConfigParser(interpolation=None)
        cfg.read_string('[DEFAULT]\n' + upgraded)
        self.assertEqual(cfg.get('security', 'EGRESS_MODE'), 'strict')
        self.assertEqual(cfg.getint('repository', 'USER_MAX_CREATION_LIMIT'), -1)

    def test_duplicate_or_invalid_configuration_fails(self):
        for text in ['[repository]\nMAX_CREATION_LIMIT=0\nMAX_CREATION_LIMIT=5', '[repository\n']:
            with self.subTest(text=text), self.assertRaises(configparser.Error): onboarding.render(text)

    def test_prepare_preserves_original_and_uses_private_exclusive_output(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'original.ini'
            source.write_text('[repository]\nMAX_CREATION_LIMIT=0\n')
            source.chmod(0o600)
            output = Path(folder) / 'prepared'
            original = source.read_bytes()
            result = onboarding.prepare(source, output)
            self.assertEqual(result['status'], 'PREPARED_NOT_DEPLOYED')
            self.assertEqual(source.read_bytes(), original)
            self.assertEqual((output / 'app.ini.before').read_bytes(), original)
            self.assertEqual((output / 'app.ini').stat().st_mode & 0o777, 0o600)
            with self.assertRaises(FileExistsError): onboarding.prepare(source, output)
            link = Path(folder) / 'symlink'
            link.symlink_to(source)
            with self.assertRaises(OSError): onboarding.private_read(link)

    def test_template_contains_unlimited_defaults_and_fetch_integrity_checks(self):
        text = Path(__file__).with_name('gitea.app.ini').read_text()
        cfg = configparser.ConfigParser(interpolation=None)
        cfg.read_string('[DEFAULT]\n' + text)
        for name in ('MAX_CREATION_LIMIT', 'USER_MAX_CREATION_LIMIT', 'ORG_MAX_CREATION_LIMIT'):
            self.assertEqual(cfg.getint('repository', name), -1)
        self.assertTrue(cfg.getboolean('git.config', 'fetch.fsckObjects'))
        self.assertFalse(cfg.getboolean('migrations', 'SKIP_TLS_VERIFY'))
        self.assertFalse(cfg.getboolean('security', 'IMPORT_LOCAL_PATHS'))


class API:
    def __init__(self, count=53):
        self.rows = [{'id': i + 1, 'login': 'user' + str(i), 'source_id': 9,
                      'login_name': 'external-' + str(i)} for i in range(count)]
        self.writes = []

    def request(self, method, path, payload=None):
        if path == '/user': return {'is_admin': True}
        if method == 'GET':
            page = int(path.split('page=')[1])
            return self.rows[(page - 1) * 50:page * 50]
        self.writes.append((path, payload))
        row = next(row for row in self.rows if path.endswith('/' + row['login']))
        return row.copy()


class NormalizeTests(unittest.TestCase):
    def test_paginated_plan_does_not_write_or_claim_limit_readback(self):
        api = API()
        report = onboarding.normalize_users(api)
        self.assertEqual(report['accounts'], 53)
        self.assertEqual(api.writes, [])
        self.assertEqual(report['limit_readback'], 'NOT_EXPOSED_BY_GITEA_API')

    def test_apply_preserves_external_authentication_and_only_resets_limits(self):
        api = API()
        report = onboarding.normalize_users(api, True)
        self.assertEqual(report['api_acknowledged'], 53)
        for _, body in api.writes:
            self.assertEqual(body['source_id'], 9)
            self.assertTrue(body['login_name'].startswith('external-'))
            self.assertEqual(body['max_repo_creation'], -1)
            self.assertEqual(set(body), {'source_id', 'login_name', 'max_repo_creation'})

    def test_pagination_repetition_aborts_before_any_write(self):
        api = API(50)
        api.rows *= 2
        with self.assertRaises(ValueError): onboarding.normalize_users(api, True)
        self.assertFalse(api.writes)

    def test_non_administrator_cannot_normalize(self):
        class NonAdmin:
            def request(self, *args): return {'is_admin': False}
        with self.assertRaises(ValueError): onboarding.normalize_users(NonAdmin(), True)


if __name__ == '__main__': unittest.main()
