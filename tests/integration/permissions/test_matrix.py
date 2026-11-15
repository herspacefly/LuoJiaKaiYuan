"""Policy and negative-control regressions; Git results here are explicit doubles."""
from subprocess import CompletedProcess
from types import SimpleNamespace
import hashlib
import json
import unittest
from unittest.mock import patch

import run  # sets the paths for the unchanged B03/C02 modules
import matrix


class MatrixControlTests(unittest.TestCase):
    def test_api_500_is_still_refused_and_only_fixed_category_and_hash_are_recorded(self):
        payload = {'message': 'permission denied: SYNTHETIC_SECRET_MUST_NOT_BE_EXPORTED'}
        report = {}
        ctx = SimpleNamespace(_d02_report=report)
        ctx.api = SimpleNamespace(request=lambda *args, **kwargs: (500, payload, {}))
        with self.assertRaisesRegex(run.b03.manage.Refused, 'D02_UNEXPECTED_HTTP_STATUS'):
            matrix.request(ctx, 'GET', '/api/v1/repos/synthetic/public/contents/README.md', role='anonymous')
        result = report['active_request']
        self.assertEqual(result['http_status'], 500)
        self.assertEqual(result['server_error_category'], 'filesystem_permission')
        self.assertEqual(result['error_body_sha256'], hashlib.sha256(
            json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest())
        self.assertNotIn('SYNTHETIC_SECRET', json.dumps(report))

    def test_unrecognized_500_body_is_not_guessed_or_exported(self):
        self.assertEqual(matrix.server_error_category({'message': {'untrusted': 'SYNTHETIC_SECRET'}}), 'unclassified')
        self.assertEqual(matrix.server_error_category('SYNTHETIC_SECRET'), 'unclassified')

    def test_merge_readiness_waits_on_get_without_replaying_a_mutation(self):
        pending = {'head': {'sha': 'a' * 40}, 'merged': False, 'state': 'open', 'mergeable': False}
        ready = {**pending, 'mergeable': True}
        with patch.object(matrix, 'request', side_effect=[(200, pending, {}), (200, ready, {})]) as request, \
             patch.object(matrix.time, 'sleep'):
            self.assertEqual(matrix.wait_for_pull_ready(None, '/owned/pr', 'a' * 40), 2)
        self.assertTrue(all(call.args[1] == 'GET' for call in request.call_args_list))
        with patch.object(matrix, 'request', return_value=(200, pending, {})), self.assertRaises(run.b03.manage.Refused):
            matrix.wait_for_pull_ready(None, '/owned/pr', 'a' * 40, timeout=0)
        with patch.object(matrix, 'request', return_value=(200, ready, {})), self.assertRaises(run.b03.manage.Refused):
            matrix.wait_for_pull_ready(None, '/owned/pr', 'b' * 40)

    def test_merge_acl_uses_native_405_while_private_objects_stay_hidden(self):
        self.assertEqual(matrix.expected_merge_status('nonmember', 'public'), 405)
        self.assertEqual(matrix.expected_merge_status('read', 'private'), 405)
        self.assertEqual(matrix.expected_merge_status('nonmember', 'private'), 404)
        self.assertEqual(matrix.expected_merge_status('anonymous', 'public'), 401)
        self.assertEqual(matrix.expected_merge_status('admin', 'private'), 200)

    def test_team_unit_order_is_irrelevant_but_permission_change_is_rejected(self):
        before = {'permission': 'none', 'units': ['repo.issues', 'repo.code'],
                  'units_map': {'repo.issues': 'write', 'repo.code': 'write'},
                  'includes_all_repositories': False, 'can_create_org_repo': False}
        reordered = {**before, 'units': ['repo.code', 'repo.issues']}
        self.assertEqual(matrix.team_authority(before), matrix.team_authority(reordered))
        escalated = {**reordered, 'units_map': {'repo.issues': 'write', 'repo.code': 'admin'}}
        self.assertNotEqual(matrix.team_authority(before), matrix.team_authority(escalated))

    def test_cookie_principal_comes_from_protected_profile_input(self):
        profile = b'<a href="/b03-admin">public profile</a><input id="username" name="name" value="b03-reader">'
        self.assertEqual(matrix.web_principal(profile), 'b03-reader')
        self.assertIsNone(matrix.web_principal(b'<a href="/b03-reader">b03-reader</a>'))

    def test_private_anonymous_api_hides_repository_before_authentication_challenge(self):
        self.assertEqual(matrix.expected_api_denial('anonymous', 'private'), 404)
        self.assertEqual(matrix.expected_api_denial('nonmember', 'private'), 404)
        self.assertEqual(matrix.expected_api_denial('anonymous', 'public'), 401)
        self.assertEqual(matrix.expected_api_denial('read', 'private'), 403)

    def test_public_ssh_requires_an_authenticated_key(self):
        self.assertTrue(matrix.expected_read('anonymous', 'public', 'https'))
        self.assertFalse(matrix.expected_read('anonymous', 'public', 'ssh'))
        self.assertTrue(matrix.expected_read('nonmember', 'public', 'ssh'))
        self.assertFalse(matrix.expected_read('nonmember', 'private', 'ssh'))

    def test_reader_and_writer_do_not_inherit_admin_authority(self):
        self.assertEqual(matrix.permission_bits('read'), {'admin': False, 'push': False, 'pull': True})
        self.assertEqual(matrix.permission_bits('write'), {'admin': False, 'push': True, 'pull': True})
        self.assertEqual(matrix.permission_bits('admin'), {'admin': True, 'push': True, 'pull': True})
        with self.assertRaises(ValueError):
            matrix.expected_write('bootstrap')

    def test_network_and_tls_failures_cannot_pass_as_acl_denials(self):
        for message in ['Connection refused', 'Host key verification failed', 'SSL certificate problem',
                        'Could not resolve host', 'operation timed out', 'network is unreachable']:
            with self.subTest(message=message), self.assertRaises(run.b03.manage.Refused):
                matrix.assert_git_outcome(CompletedProcess(['git'], 128, '', message), False)

    def test_success_and_unclassified_errors_cannot_pass_as_acl_denials(self):
        for code, message in [(0, ''), (128, 'fatal: invalid refspec')]:
            with self.subTest(code=code), self.assertRaises(run.b03.manage.Refused):
                matrix.assert_git_outcome(CompletedProcess(['git'], code, '', message), False)
        outcome = matrix.assert_git_outcome(CompletedProcess(['git'], 128, '', 'Permission denied (publickey).'), False)
        self.assertEqual(outcome['exit_code'], 128)
        self.assertEqual(outcome['expected'], 'deny')

    def test_gitea_private_ssh_write_denial_is_a_recognized_acl_result(self):
        message = 'Gitea: User key 2:td02-nonmember has no "write" permission for private fixture'
        outcome = matrix.assert_git_outcome(CompletedProcess(['git'], 128, '', message), False)
        self.assertEqual(outcome['expected'], 'deny')
        with self.assertRaises(run.b03.manage.Refused):
            matrix.assert_git_outcome(CompletedProcess(['git'], 128, '', message + '\nConnection refused'), False)


if __name__ == '__main__':
    unittest.main()
