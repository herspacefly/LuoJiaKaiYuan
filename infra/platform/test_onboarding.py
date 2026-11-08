"""Account lifecycle regressions with a synthetic Gitea CLI; no service calls."""
import contextlib
import io
import json
from pathlib import Path
import stat
import tempfile
import unittest
from unittest import mock

import onboard


class OnboardingTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='b02-onboarding-unit-')
        self.addCleanup(self.temp.cleanup)
        self.local = Path(self.temp.name)
        self.local.chmod(0o700)
        for patch in (mock.patch.object(onboard.manage, 'LOCAL', self.local),
                      mock.patch.object(onboard.manage, 'settings', return_value={'COMPOSE_PROJECT_NAME': 'luojia-b02-12345678'}),
                      mock.patch.object(onboard.manage, 'check'), mock.patch.object(onboard.manage, 'require_engine')):
            patch.start(); self.addCleanup(patch.stop)
        self.database = {}
        self.commands = []

    def cli(self, args):
        self.commands.append(args)
        if args[0] == 'list':
            return 'ID Username Email IsActive IsAdmin 2FA Type\n' + ''.join(
                f'{row["id"]} {name} {row["email"]} true {str(row["admin"]).lower()} false User\n'
                for name, row in self.database.items())
        name = args[args.index('--username') + 1]
        if args[0] == 'generate-access-token':
            return str(self.database[name]['id']) * 40 + '\n'
        self.database[name] = {'id': len(self.database) + 1,
                               'email': args[args.index('--email') + 1], 'admin': '--admin' in args}
        return "generated random password is '" + 'unit-only-' + name + 'x' * 40 + "'\nUser created\n"

    def test_realistic_cli_bootstrap_is_private_nonleaking_and_idempotent(self):
        output = io.StringIO()
        with mock.patch.object(onboard, 'cli', side_effect=self.cli), contextlib.redirect_stdout(output):
            report = onboard.bootstrap()
            files = {p.name: p.read_bytes() for p in (self.local / 'onboarding').iterdir()}
            second = onboard.bootstrap()
        self.assertEqual(report['accounts'], second['accounts'])
        self.assertEqual(len([cmd for cmd in self.commands if cmd[0] == 'create']), 3)
        self.assertEqual(sum(row['admin'] for row in self.database.values()), 1)
        self.assertEqual(files, {p.name: p.read_bytes() for p in (self.local / 'onboarding').iterdir()})
        for path in (self.local / 'onboarding').iterdir():
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        for name, _, _ in onboard.ACCOUNTS:
            password = json.loads((self.local / 'onboarding' / (name + '.json')).read_text())['password']
            self.assertNotIn(password, json.dumps(report) + output.getvalue() + repr(self.commands))

    def test_foreign_existing_account_is_not_adopted_or_overwritten(self):
        self.database['b02-local-admin'] = {'id': 99, 'email': 'foreign@example.invalid', 'admin': True}
        with mock.patch.object(onboard, 'cli', side_effect=self.cli), self.assertRaises(onboard.manage.Refused):
            onboard.bootstrap()
        self.assertFalse(any(cmd[0] == 'create' for cmd in self.commands))

    def identity(self, token=None):
        for username, row in self.database.items():
            if token == str(row['id']) * 40:
                return 200, {'login': username, 'id': row['id'], 'is_admin': row['admin']}
        return 401, None

    def test_read_tokens_are_nonadmin_minimal_idempotent_and_not_exported(self):
        with mock.patch.object(onboard, 'cli', side_effect=self.cli), mock.patch.object(onboard.manage, 'export_ca'), \
             mock.patch.object(onboard, 'self_identity', side_effect=self.identity):
            report = onboard.bootstrap(prepare_read_tokens=True)
            onboard.bootstrap(prepare_read_tokens=True)
        commands = [cmd for cmd in self.commands if cmd[0] == 'generate-access-token']
        self.assertEqual(len(commands), 2)
        for cmd in commands:
            self.assertNotIn('b02-local-admin', cmd)
            self.assertEqual(cmd[cmd.index('--scopes') + 1], 'read:user')
        for username in ('b02-c-client', 'b02-d-reviewer'):
            data = json.loads((self.local / 'onboarding' / (username + '.json')).read_text())
            self.assertNotIn(data['read_token'], json.dumps(report) + repr(self.commands))
        self.assertEqual(len(report['authenticated_identity_checks']), 2)

    def test_lost_token_response_does_not_generate_duplicates_on_retry(self):
        def lose_token(args):
            output = self.cli(args)
            if args[0] == 'generate-access-token':
                raise onboard.manage.Refused('synthetic token response lost')
            return output
        with mock.patch.object(onboard.manage, 'export_ca'), mock.patch.object(onboard, 'self_identity', side_effect=self.identity):
            with mock.patch.object(onboard, 'cli', side_effect=lose_token), self.assertRaises(onboard.manage.Refused):
                onboard.bootstrap(prepare_read_tokens=True)
            with mock.patch.object(onboard, 'cli', side_effect=self.cli), self.assertRaises(onboard.manage.Refused):
                onboard.bootstrap(prepare_read_tokens=True)
        self.assertEqual(len([cmd for cmd in self.commands if cmd[0] == 'generate-access-token']), 1)

    def test_lost_create_response_leaves_journal_and_retry_does_not_rotate(self):
        def lose_response(args):
            result = self.cli(args)
            if args[0] == 'create':
                raise onboard.manage.Refused('synthetic response lost after create')
            return result
        with mock.patch.object(onboard, 'cli', side_effect=lose_response), self.assertRaises(onboard.manage.Refused):
            onboard.bootstrap()
        count = len(self.commands)
        with mock.patch.object(onboard, 'cli', side_effect=self.cli), self.assertRaises(onboard.manage.Refused):
            onboard.bootstrap()
        self.assertTrue(all(cmd[0] == 'list' for cmd in self.commands[count:]))
        state = json.loads((self.local / 'onboarding/state.json').read_text())
        self.assertEqual(state['accounts']['b02-local-admin']['state'], 'creating')

    def test_credential_symlink_or_bad_permissions_refused(self):
        with mock.patch.object(onboard, 'cli', side_effect=self.cli):
            onboard.bootstrap()
            target = self.local / 'onboarding/b02-c-client.json'
            target.chmod(0o644)
            with self.assertRaises(onboard.manage.Refused):
                onboard.bootstrap()
            target.chmod(0o600)
            original = target.read_bytes()
            target.unlink()
            outside = self.local / 'original'
            outside.write_bytes(original)
            target.symlink_to(outside)
            with self.assertRaises(onboard.manage.Refused):
                onboard.bootstrap()
            self.assertEqual(outside.read_bytes(), original)


if __name__ == '__main__':
    unittest.main()
