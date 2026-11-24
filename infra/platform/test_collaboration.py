#!/usr/bin/env python3
"""Unit and protocol-shape tests for the T-B03 disposable verifier."""
import copy
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import sys
from types import SimpleNamespace
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import manage
import verify_collaboration as collaboration


class ReportFailureTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='tb03-report-')
        self.addCleanup(self.temp.cleanup)
        self.report = Path(self.temp.name) / 'report.json'
        self.report.write_text(json.dumps({'result': 'PASS', 'checked_at': 'old-run'}))

    def assert_fresh_failure(self, target, error):
        with mock.patch.object(collaboration, target, side_effect=error), contextlib.redirect_stdout(io.StringIO()):
            code = collaboration.run_real_probe(self.report)
        report = json.loads(self.report.read_text())
        self.assertEqual(code, 1)
        self.assertEqual(report['result'], 'FAIL')
        self.assertNotEqual(report['checked_at'], 'old-run')
        self.assertNotIn('secret-sentinel', self.report.read_text())

    def test_unavailable_engine_invalidates_previous_pass(self):
        self.assert_fresh_failure('require_engine_for_probe', manage.Refused('Docker Engine unavailable'))

    def test_invalid_policy_invalidates_previous_pass_without_raw_exception(self):
        self.assert_fresh_failure('read_policy', ValueError('secret-sentinel'))

    def test_existing_probe_workspace_is_preserved_and_report_fails(self):
        folder = Path(self.temp.name) / collaboration.FOLDER_NAME
        folder.mkdir()
        marker = folder / 'foreign-marker'
        marker.write_text('preserve')
        with mock.patch.object(collaboration, 'PROBE_PARENT', Path(self.temp.name)), \
             mock.patch.object(collaboration, 'require_engine_for_probe', return_value={}), \
             contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(collaboration.run_real_probe(self.report), 1)
        self.assertEqual(marker.read_text(), 'preserve')
        self.assertEqual(json.loads(self.report.read_text())['result'], 'FAIL')

    def test_unexpected_network_exception_invalidates_old_report_without_secrets(self):
        self.assert_fresh_failure('execute_real_probe', RuntimeError('secret-sentinel'))

    def test_report_is_already_fail_before_runtime_starts(self):
        def execute(report):
            self.assertEqual(json.loads(self.report.read_text())['result'], 'FAIL')
            report['result'] = 'PASS'
        with mock.patch.object(collaboration, 'execute_real_probe', side_effect=execute), \
             contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(collaboration.run_real_probe(self.report), 0)

    def test_preexisting_workspace_and_secrets_survive_early_failure(self):
        folder = Path(self.temp.name) / collaboration.FOLDER_NAME
        folder.mkdir()
        marker = folder / 'secret-marker'
        marker.write_text('existing task data')
        with mock.patch.object(collaboration, 'PROBE_PARENT', Path(self.temp.name)), \
             mock.patch.object(collaboration, 'require_engine_for_probe', side_effect=manage.Refused('unavailable')), \
             contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(collaboration.run_real_probe(self.report), 1)
        self.assertEqual(marker.read_text(), 'existing task data')


class ActorSeparationTests(unittest.TestCase):
    def test_admin_team_uses_repository_admin_permission_instead_of_unit_permissions(self):
        teams = collaboration.read_policy()['organization']['teams']
        payload = collaboration.team_payload(teams[2])
        self.assertEqual(payload['permission'], 'admin')
        self.assertNotIn('units', payload)
        self.assertNotIn('units_map', payload)
        self.assertEqual(collaboration.team_payload(teams[0])['units'], ['repo.code', 'repo.issues', 'repo.pulls'])

    def test_only_bootstrap_account_is_site_administrator(self):
        calls = []
        def cli(args):
            calls.append(args)
            if args[:3] == ['admin', 'user', 'create']:
                return "generated random password is '" + 'x' * 40 + "'\n"
            return 't' * 40
        accounts = collaboration.create_accounts(SimpleNamespace(cli=cli))
        created = {args[args.index('--username') + 1]: args for args in calls if args[2] == 'create'}
        self.assertIn('bootstrap', accounts)
        self.assertIn('--admin', created[accounts['bootstrap']['username']])
        self.assertNotIn('--admin', created[accounts['admin']['username']])
        self.assertNotIn('all', collaboration.TOKEN_SCOPES['admin'])


class RewriteFixtureTests(unittest.TestCase):
    def test_rewrite_commit_has_unrelated_history_and_valid_signature(self):
        with tempfile.TemporaryDirectory(prefix='tb03-rewrite-') as td:
            root = Path(td)
            repo, key = root / 'repo', root / 'key'
            def git(*args):
                return collaboration.require_git_success(collaboration.git_run(list(args)), 'fixture Git')
            git('init', '-b', 'main', str(repo))
            git('-C', str(repo), 'config', 'user.name', 'T-B03 writer')
            git('-C', str(repo), 'config', 'user.email', 'b03-writer@example.invalid')
            (repo / 'fixture.txt').write_text('safe generated text\n')
            git('-C', str(repo), 'add', 'fixture.txt')
            git('-C', str(repo), 'commit', '-m', 'seed')
            original = git('-C', str(repo), 'rev-parse', 'main')
            result = manage.run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(key)])
            self.assertEqual(result.returncode, 0)
            rewrite = collaboration.create_rewrite_commit(repo, key)
            self.assertNotEqual(rewrite, original)
            self.assertEqual(git('-C', str(repo), 'rev-parse', rewrite + '^{tree}'),
                             git('-C', str(repo), 'rev-parse', 'main^{tree}'))
            self.assertEqual(collaboration.git_run(['-C', str(repo), 'merge-base', '--is-ancestor',
                                                  original, rewrite]).returncode, 1)
            self.assertIn('gpgsig -----BEGIN SSH SIGNATURE-----', git('-C', str(repo), 'cat-file', '-p', rewrite))
            allowed = root / 'allowed_signers'
            allowed.write_text('b03-writer@example.invalid ' + key.with_suffix('.pub').read_text())
            self.assertEqual(collaboration.git_run(['-C', str(repo), '-c', 'gpg.format=ssh', '-c',
                'gpg.ssh.allowedSignersFile=' + str(allowed), 'verify-commit', rewrite]).returncode, 0)


class BlameViewTests(unittest.TestCase):
    def fixture(self, commit='a' * 40, content='T-B03 safe feature content'):
        return ('<a href="/org/repo/commit/' + 'a' * 40 + '">navigation</a><table><tr>'
                '<td><a href="/org/repo/commit/' + commit + '">fixture commit</a></td>'
                '<td><span data-line-number="1"></span></td><td><code>' + content + '</code></td></tr></table>')

    def test_actual_blame_row_binds_line_content_to_commit(self):
        collaboration.validate_blame_view(self.fixture(), '/org/repo', 'a' * 40)

    def test_expected_commit_in_navigation_cannot_hide_wrong_line_author(self):
        with self.assertRaises(manage.Refused):
            collaboration.validate_blame_view(self.fixture(commit='b' * 40), '/org/repo', 'a' * 40)

    def test_wrong_file_content_cannot_pass_blame_check(self):
        with self.assertRaises(manage.Refused):
            collaboration.validate_blame_view(self.fixture(content='wrong line'), '/org/repo', 'a' * 40)


class PolicyTests(unittest.TestCase):
    def load_raw(self):
        return json.loads(collaboration.POLICY_PATH.read_text())

    def write_policy(self, value):
        root = Path(tempfile.mkdtemp(prefix='tb03-policy-'))
        self.addCleanup(shutil.rmtree, root)
        path = root / 'policy.json'
        path.write_text(json.dumps(value))
        return path

    def test_committed_policy_is_valid(self):
        policy = collaboration.read_policy()
        self.assertEqual(policy['branch_policy']['status_check_contexts'], [])
        self.assertFalse(policy['branch_policy']['enable_status_check'])

    def test_fake_required_status_context_is_rejected(self):
        policy = self.load_raw()
        policy['branch_policy']['enable_status_check'] = True
        policy['branch_policy']['status_check_contexts'] = ['luojia/security']
        with self.assertRaises(manage.Refused):
            collaboration.read_policy(self.write_policy(policy))

    def test_direct_push_or_force_push_enablement_is_rejected(self):
        for key in ('enable_push', 'enable_force_push'):
            with self.subTest(key=key):
                policy = self.load_raw()
                policy['branch_policy'][key] = True
                with self.assertRaises(manage.Refused):
                    collaboration.read_policy(self.write_policy(policy))

    def test_missing_acceptance_limit_is_rejected(self):
        policy = self.load_raw()
        policy['not_claimed'].pop()
        with self.assertRaises(manage.Refused):
            collaboration.read_policy(self.write_policy(policy))

    def test_role_escalation_is_rejected(self):
        policy = self.load_raw()
        policy['roles'][2]['expected_private_permission'] = 'write'
        with self.assertRaises(manage.Refused):
            collaboration.read_policy(self.write_policy(policy))

    def test_role_tokens_only_gain_user_write_for_own_ssh_key_setup(self):
        for role in ('nonmember', 'read', 'write'):
            with self.subTest(role=role):
                self.assertIn('write:user', collaboration.TOKEN_SCOPES[role])
                self.assertNotIn('all', collaboration.TOKEN_SCOPES[role])
        self.assertIn('write:issue', collaboration.TOKEN_SCOPES['read'])
        self.assertNotIn('write:repository', collaboration.TOKEN_SCOPES['read'])


class RenderTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix='tb03-render-'))
        (self.root / 'secrets').mkdir(mode=0o700)
        self.addCleanup(shutil.rmtree, self.root)
        self.public = 'ssh-ed25519 ' + ('A' * 44) + ' tb03@example.invalid'
        manage.private_file(self.root / 'secrets/gitea_signing_key.pub', self.public + '\n')
        self.values = {name: '1' * 64 for name in manage.SECRET_NAMES}

    def test_rendered_profile_opens_only_collaboration_protocols(self):
        app_ini = collaboration.render_app_ini(self.root, self.values, 14443, 12222)
        caddyfile = collaboration.render_caddyfile(self.root)
        collaboration.validate_rendered_settings(app_ini, caddyfile, self.public)
        self.assertIn('DISABLE_HTTP_GIT = false', app_ini)
        self.assertIn('DISABLE_GIT_HOOKS = true', app_ini)
        self.assertIn('ACTIONS', app_ini.upper())
        self.assertIn('MERGES = always', app_ini)
        self.assertIn('max_size 32MB', caddyfile)

    def test_actions_enablement_is_rejected(self):
        app_ini = collaboration.render_app_ini(self.root, self.values, 14443, 12222)
        caddyfile = collaboration.render_caddyfile(self.root)
        app_ini = app_ini.replace('[actions]\nENABLED = false', '[actions]\nENABLED = true')
        with self.assertRaises(manage.Refused):
            collaboration.validate_rendered_settings(app_ini, caddyfile, self.public)

    def test_secret_free_proxy_config_is_readable_without_dac_override(self):
        collaboration.render_caddyfile(self.root)
        self.assertEqual((self.root / 'Caddyfile').stat().st_mode & 0o777, 0o644)
        self.assertEqual(self.root.stat().st_mode & 0o777, 0o700)
        app_ini = collaboration.render_app_ini(self.root, self.values, 14443, 12222)
        self.assertIn(self.values['gitea_db_password'], app_ini)
        self.assertEqual((self.root / 'app.ini').stat().st_mode & 0o777, 0o600)

    def test_unresolved_template_change_fails_closed(self):
        original = collaboration.manage.ROOT
        fake = self.root / 'platform'
        fake.mkdir()
        (fake / 'gitea.app.ini').write_text((manage.ROOT / 'gitea.app.ini').read_text().replace('DISABLE_SSH = false', 'DISABLE_SSH = maybe'))
        collaboration.manage.ROOT = fake
        try:
            with self.assertRaises(manage.Refused):
                collaboration.render_app_ini(self.root, self.values, 14443, 12222)
        finally:
            collaboration.manage.ROOT = original


class GitOutcomeTests(unittest.TestCase):
    def test_authorization_rejection_is_accepted(self):
        result = SimpleNamespace(returncode=1, stdout='', stderr='remote: 403 permission denied')
        collaboration.require_git_rejection(result, 'negative case')

    def test_disabled_anonymous_credential_prompt_is_an_auth_rejection(self):
        result = SimpleNamespace(returncode=1, stdout='',
                                 stderr="fatal: could not read Username: terminal prompts disabled")
        collaboration.require_git_rejection(result, 'anonymous private clone')

    def test_gitea_ssh_repository_acl_rejection_is_accepted(self):
        result = SimpleNamespace(returncode=1, stdout='',
                                 stderr='user key 1 has no "read" permission for org/private')
        collaboration.require_git_rejection(result, 'nonmember private SSH clone')

    def test_transport_failure_is_not_an_acl_rejection(self):
        for message in ('fatal: connection refused', 'SSL certificate problem: unable to get local issuer certificate'):
            with self.subTest(message=message):
                result = SimpleNamespace(returncode=1, stdout='', stderr=message)
                with self.assertRaises(manage.Refused):
                    collaboration.require_git_rejection(result, 'negative case')

    def test_success_is_not_a_rejection(self):
        result = SimpleNamespace(returncode=0, stdout='', stderr='')
        with self.assertRaises(manage.Refused):
            collaboration.require_git_rejection(result, 'negative case')

    def test_http_remote_contains_username_but_not_token(self):
        account = {'username': 'b03-writer', 'token': 'do-not-embed-this-token'}
        remote = collaboration.http_remote(8443, account, 'org', 'repo')
        self.assertIn('b03-writer@', remote)
        self.assertNotIn(account['token'], remote)


class ProfileGuardTests(unittest.TestCase):
    def setUp(self):
        self.local_created = collaboration.ensure_local_root()
        self.folder = Path(tempfile.mkdtemp(prefix=collaboration.FOLDER_PREFIX, dir=manage.LOCAL))
        self.folder.chmod(0o700)
        self.addCleanup(self.cleanup)
        (self.folder / 'secrets').mkdir(mode=0o700)
        for name in set(manage.SECRET_NAMES) | {'gitea_signing_key', 'gitea_signing_key_pub'}:
            filename = name.replace('_pub', '.pub')
            manage.private_file(self.folder / 'secrets' / filename, 'fixture\n')
        manage.private_file(self.folder / 'app.ini', 'fixture\n')
        manage.private_file(self.folder / 'Caddyfile', 'fixture\n')
        self.project = 'luojia-b03-collab-' + 'a' * 12
        self.https_port = 14443
        self.ssh_port = 12222
        self.model = self.valid_model()

    def cleanup(self):
        if self.folder.exists():
            shutil.rmtree(self.folder)
        if self.local_created:
            try:
                manage.LOCAL.rmdir()
            except OSError:
                pass

    def valid_model(self):
        volumes = {name: {'name': f'{self.project}_{name}'} for name in
                   ('postgres_data', 'gitea_data', 'gitea_config', 'caddy_data', 'caddy_config')}
        networks = {
            'ingress': {'name': f'{self.project}_ingress', 'internal': False},
            'ssh_ingress': {'name': f'{self.project}_ssh_ingress', 'internal': False},
            'edge': {'name': f'{self.project}_edge', 'internal': True},
            'data': {'name': f'{self.project}_data', 'internal': True},
        }
        secrets = {}
        for name in set(manage.SECRET_NAMES) | {'gitea_signing_key', 'gitea_signing_key_pub'}:
            secrets[name] = {'name': f'{self.project}_{name}',
                             'file': str(self.folder / 'secrets' / name.replace('_pub', '.pub'))}
        common = {
            'read_only': True, 'cap_drop': ['ALL'], 'security_opt': ['no-new-privileges:true'],
            'healthcheck': {'test': ['CMD', 'true']}, 'platform': 'linux/amd64',
        }
        services = {
            'postgres': {**common, 'image': collaboration.EXPECTED_IMAGE_REFS['postgres'],
                         'networks': {'data': None}, 'volumes': [
                             {'type': 'volume', 'source': 'postgres_data', 'target': '/data'},
                             {'type': 'bind', 'source': str(manage.ROOT / 'postgres-init.sh'),
                              'target': '/init.sh', 'read_only': True}]},
            'gitea': {**common, 'image': collaboration.EXPECTED_IMAGE_REFS['gitea'],
                      'command': [collaboration.GITEA_COMMAND],
                      'networks': {'edge': None, 'data': None, 'ssh_ingress': None}, 'volumes': [
                          {'type': 'volume', 'source': 'gitea_data', 'target': '/data'},
                          {'type': 'volume', 'source': 'gitea_config', 'target': '/config'},
                          {'type': 'bind', 'source': str(self.folder / 'app.ini'),
                           'target': '/etc/gitea/app.ini', 'read_only': True}],
                      'ports': [{'host_ip': '127.0.0.1', 'target': 2222, 'published': str(self.ssh_port),
                                 'protocol': 'tcp', 'mode': 'ingress'}]},
            'caddy': {**common, 'image': collaboration.EXPECTED_IMAGE_REFS['caddy'],
                      'networks': {'edge': None, 'ingress': None}, 'volumes': [
                          {'type': 'volume', 'source': 'caddy_data', 'target': '/data'},
                          {'type': 'volume', 'source': 'caddy_config', 'target': '/config'},
                          {'type': 'bind', 'source': str(self.folder / 'Caddyfile'),
                           'target': '/etc/caddy/Caddyfile', 'read_only': True}],
                      'ports': [{'host_ip': '127.0.0.1', 'target': 8443, 'published': str(self.https_port),
                                 'protocol': 'tcp', 'mode': 'ingress'}]},
        }
        return {'name': self.project, 'services': services, 'volumes': volumes,
                'networks': networks, 'secrets': secrets}

    def assert_valid(self, model=None):
        collaboration.guard_profile(model or self.model, self.folder, self.project, self.https_port, self.ssh_port)

    def test_minimal_owned_profile_is_accepted(self):
        self.assert_valid()

    def test_database_port_is_rejected(self):
        changed = copy.deepcopy(self.model)
        changed['services']['postgres']['ports'] = [{'host_ip': '127.0.0.1', 'target': 5432, 'published': '15432'}]
        with self.assertRaises(manage.Refused):
            self.assert_valid(changed)

    def test_docker_socket_bind_is_rejected(self):
        changed = copy.deepcopy(self.model)
        changed['services']['gitea']['volumes'].append(
            {'type': 'bind', 'source': '/var/run/docker.sock', 'target': '/var/run/docker.sock', 'read_only': True})
        with self.assertRaises(manage.Refused):
            self.assert_valid(changed)

    def test_privileged_container_is_rejected(self):
        changed = copy.deepcopy(self.model)
        changed['services']['gitea']['privileged'] = True
        with self.assertRaises(manage.Refused):
            self.assert_valid(changed)

    def test_external_volume_is_rejected(self):
        changed = copy.deepcopy(self.model)
        changed['volumes']['gitea_data']['name'] = 'shared-user-data'
        with self.assertRaises(manage.Refused):
            self.assert_valid(changed)


if __name__ == '__main__':
    unittest.main()
