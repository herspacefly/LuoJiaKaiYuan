"""Tests for account-level actions: profile, keys, tokens, notifications, search."""
import json
import unittest
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

from c03.app import BoundaryError
from luojia_gitea.client import Response

from chat.account import (perform_account_action, prepare_account_action, read_account_action,
                          validate_account_action)
from chat.gitea import RepositoryClient
from chat.turns import TurnRunner

LOGIN = 'student'


def response(value, status=200):
    return Response(status, {'Content-Type': 'application/json'}, json.dumps(value).encode())


class AccountFake:
    def __init__(self):
        self.calls = []
        self.state = {
            'profile': {'login': LOGIN, 'full_name': '张同学', 'email': 's@example.invalid',
                        'website': 'https://example.invalid', 'location': '武汉', 'description': ''},
            'keys': [{'id': 3, 'title': 'laptop', 'fingerprint': 'SHA256:abc',
                      'created_at': '2026-11-01T00:00:00Z'}],
            'tokens': [{'id': 9, 'name': 'ci', 'scopes': ['write:repository'],
                        'created_at': '2026-11-02T00:00:00Z', 'last_used_at': ''}],
            'notifications': [{'id': 44, 'unread': True, 'subject': {'title': '提到你', 'type': 'Issue'},
                               'repository': {'full_name': 'student/notes'},
                               'updated_at': '2026-11-03T00:00:00Z'}],
            'orgs': [{'id': 2, 'username': 'lab', 'full_name': '实验室', 'description': ''}],
            'starred': False,
            'token_delete': True,
        }

    def __call__(self, method, url, headers, body, timeout, max_bytes):
        resource = urlsplit(url)
        self.calls.append((method, resource.path, parse_qs(resource.query)))
        path = resource.path.removeprefix('/api/v1')
        if (method, path) == ('GET', '/user'):
            return response(self.state['profile'])
        if (method, path) == ('PATCH', '/user'):
            self.state['profile'].update(json.loads(body))
            return response(self.state['profile'])
        if (method, path) == ('GET', '/user/keys'):
            return response(self.state['keys'])
        if (method, path) == ('POST', '/user/keys'):
            payload = json.loads(body)
            created = {'id': 5, 'title': payload['title'], 'fingerprint': 'SHA256:new',
                       'created_at': '2026-11-30T00:00:00Z'}
            self.state['keys'].append(created)
            return response(created, 201)
        if method == 'DELETE' and path.startswith('/user/keys/'):
            identifier = int(path.rsplit('/', 1)[1])
            self.state['keys'] = [item for item in self.state['keys'] if item['id'] != identifier]
            return Response(204, {}, b'')
        if (method, path) == ('GET', '/users/student/tokens'):
            return response(self.state['tokens'])
        if method == 'DELETE' and path.startswith('/users/student/tokens/'):
            identifier = int(path.rsplit('/', 1)[1])
            self.state['tokens'] = [item for item in self.state['tokens'] if item['id'] != identifier]
            return Response(204, {}, b'')
        if (method, path) == ('GET', '/notifications'):
            rows = self.state['notifications']
            if parse_qs(resource.query).get('all') == ['false']:
                rows = [item for item in rows if item['unread']]
            return response(rows)
        if (method, path) == ('PATCH', '/notifications/threads/44'):
            for item in self.state['notifications']:
                item['unread'] = False
            return Response(205, {}, b'')
        if (method, path) == ('PUT', '/notifications'):
            for item in self.state['notifications']:
                item['unread'] = False
            return Response(205, {}, b'')
        if (method, path) == ('GET', '/user/orgs'):
            return response(self.state['orgs'])
        if (method, path) == ('POST', '/orgs'):
            payload = json.loads(body)
            created = {'id': 7, 'username': payload['username'], 'full_name': payload.get('full_name', ''),
                       'description': payload.get('description', '')}
            self.state['orgs'].append(created)
            return response(created, 201)
        if (method, path) == ('GET', '/repos/search'):
            return response({'ok': True, 'data': [
                {'id': 7, 'name': 'notes', 'private': True, 'owner': {'login': 'student'}}]})
        if (method, path) == ('GET', '/users/search'):
            return response({'ok': True, 'data': [{'login': 'teacher', 'full_name': '老师'}]})
        if (method, path) == ('GET', '/repos/issues/search'):
            return response([{'number': 3, 'title': '作业要求', 'state': 'open',
                              'repository': {'full_name': 'student/notes'},
                              'labels': [{'name': 'bug'}]}])
        if path == '/user/starred/student/notes':
            if method == 'GET':
                return Response(204, {}, b'') if self.state['starred'] else Response(404, {}, b'{}')
            self.state['starred'] = method == 'PUT'
            return Response(204, {}, b'')
        if (method, path) == ('GET', '/user/milestones'):
            return response([{'id': 1, 'title': '期中'}])
        raise AssertionError(f'Unexpected fixture request {method} {resource.path}')


class AccountTests(unittest.TestCase):
    def setUp(self):
        self.fake = AccountFake()
        self.client = RepositoryClient('https://forge.example.invalid/api/v1', lambda: 'fixture',
                                       transport=self.fake, retries=0)

    def read(self, action):
        return read_account_action(self.client, action, LOGIN)

    def test_profile_and_lists(self):
        profile = self.read({'type': 'get_profile'})
        self.assertEqual(profile['profile']['login'], LOGIN)
        keys = self.read({'type': 'list_ssh_keys'})
        self.assertEqual(keys['ssh_keys'][0]['title'], 'laptop')
        tokens = self.read({'type': 'list_access_tokens'})
        self.assertEqual(tokens['access_tokens'][0]['name'], 'ci')
        self.assertEqual(self.read({'type': 'list_organizations'})['organizations'][0]['name'], 'lab')

    def test_notifications_show_unread_count_and_can_be_marked(self):
        listed = self.read({'type': 'list_notifications'})
        self.assertEqual((listed['unread'], listed['notifications'][0]['unread']), (1, True))
        action = {'type': 'mark_notifications_read'}
        expected = prepare_account_action(self.client, action, LOGIN)
        result = perform_account_action(self.client, action, expected, LOGIN)
        self.assertEqual(result['status'], 'succeeded')
        self.assertEqual(self.read({'type': 'list_notifications'})['unread'], 0)

    def test_single_notification_mark_is_verified(self):
        action = {'type': 'mark_notifications_read', 'id': 44}
        result = perform_account_action(self.client, action, {}, LOGIN)
        self.assertEqual((result['status'], result['notification_id']), ('succeeded', 44))

    def test_ssh_key_creation_and_deletion_are_verified(self):
        action = {'type': 'create_ssh_key', 'title': 'desktop',
                  'key': 'ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAITestKeyHere laptop'}
        expected = prepare_account_action(self.client, action, LOGIN)
        created = perform_account_action(self.client, action, expected, LOGIN)
        self.assertEqual((created['status'], created['ssh_key']['id']), ('succeeded', 5))
        delete = {'type': 'delete_ssh_key', 'id': 5}
        snapshot = prepare_account_action(self.client, delete, LOGIN)
        removed = perform_account_action(self.client, delete, snapshot, LOGIN)
        self.assertEqual(removed['status'], 'succeeded')
        self.assertNotIn(5, [item['id'] for item in self.fake.state['keys']])

    def test_ssh_key_creation_detects_a_changed_key_list(self):
        action = {'type': 'create_ssh_key', 'title': 'desktop',
                  'key': 'ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAITestKeyHere laptop'}
        expected = prepare_account_action(self.client, action, LOGIN)
        self.fake.state['keys'].append({'id': 6, 'title': 'other', 'fingerprint': 'x'})
        with self.assertRaises(BoundaryError):
            perform_account_action(self.client, action, expected, LOGIN)

    def test_delete_access_token_removes_only_the_listed_token(self):
        action = {'type': 'delete_access_token', 'id': 9}
        expected = prepare_account_action(self.client, action, LOGIN)
        result = perform_account_action(self.client, action, expected, LOGIN)
        self.assertEqual(result['status'], 'succeeded')
        self.assertEqual(self.fake.state['tokens'], [])

    def test_profile_update_sends_only_changed_fields(self):
        action = {'type': 'update_profile', 'settings': {'full_name': '张同学', 'location': '北京'}}
        expected = prepare_account_action(self.client, action, LOGIN)
        result = perform_account_action(self.client, action, expected, LOGIN)
        self.assertEqual(result['status'], 'succeeded')
        patch = next(call for call in self.fake.calls if call[0] == 'PATCH')
        self.assertEqual(patch[1], '/api/v1/user')
        self.assertEqual(self.fake.state['profile']['location'], '北京')

    def test_organization_creation_is_verified(self):
        action = {'type': 'create_organization', 'name': 'newlab'}
        expected = prepare_account_action(self.client, action, LOGIN)
        result = perform_account_action(self.client, action, expected, LOGIN)
        self.assertEqual((result['status'], result['organization']['name']), ('succeeded', 'newlab'))
        with self.assertRaises(BoundaryError) as raised:
            prepare_account_action(self.client, action, LOGIN)
        self.assertEqual(raised.exception.code, 'ORGANIZATION_EXISTS')

    def test_platform_search_covers_repositories_users_and_issues(self):
        repos = self.read({'type': 'search_platform', 'query': 'notes'})
        self.assertEqual(repos['repositories'][0]['name'], 'notes')
        users = self.read({'type': 'search_platform', 'query': '老师', 'kind': 'users'})
        self.assertEqual(users['users'][0]['login'], 'teacher')
        issues = self.read({'type': 'search_platform', 'query': '作业', 'kind': 'issues'})
        self.assertEqual(issues['issues'][0]['repository'], 'student/notes')

    def test_account_api_paths_are_restricted(self):
        for action in ({'type': 'read_account_api', 'path': 'repos/student/notes/issues'},
                       {'type': 'read_account_api', 'path': 'admin/users'},
                       {'type': 'call_account_api', 'method': 'GET', 'path': 'user/keys'},
                       {'type': 'call_account_api', 'method': 'DELETE', 'path': '../user'}):
            with self.subTest(action=action):
                with self.assertRaises(BoundaryError):
                    validate_account_action(action)
        result = self.read({'type': 'read_account_api', 'path': 'user/milestones'})
        self.assertIn('期中', result['api']['detail'])

    def test_account_writes_need_full_mode_and_confirmation(self):
        store = Mock()
        receipt = {'turn_id': '9a1e2c3d-0000-4000-8000-000000000003', 'actions': [], 'tools': []}
        action = {'type': 'create_ssh_key', 'title': 'desktop',
                  'key': 'ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAITestKeyHere laptop'}
        runner = TurnRunner(store, {'id': 5, 'login': LOGIN}, self.client, receipt, [], None,
                            agent_mode='workspace')
        denied = runner.run_in_mode([action])
        self.assertEqual((denied['status'], denied['actions'][0]['code']),
                         ('failed', 'AGENT_PERMISSION_DENIED'))
        self.assertEqual(self.fake.calls, [])
        full = TurnRunner(store, {'id': 5, 'login': LOGIN}, self.client,
                          {'turn_id': '9a1e2c3d-0000-4000-8000-000000000004', 'actions': [],
                           'tools': []}, [], None, agent_mode='full')
        pending = full.run_in_mode([action])
        self.assertEqual(pending['status'], 'needs_confirmation')
        done = full.run_in_mode([action], approved=store.save_turn.call_args.args[2])
        self.assertEqual(done['status'], 'succeeded')
        self.assertEqual(done['actions'][0]['ssh_key']['id'], 5)

    def test_invalid_ssh_key_and_profile_are_rejected_before_any_request(self):
        for action in ({'type': 'create_ssh_key', 'title': 'x', 'key': 'not-a-key'},
                       {'type': 'create_ssh_key', 'title': 'x',
                        'key': 'ssh-ed25519 AAAA\n-----BEGIN OPENSSH PRIVATE KEY-----'},
                       {'type': 'update_profile', 'settings': {'website': 'http://insecure.example'}},
                       {'type': 'update_profile', 'settings': {}},
                       {'type': 'delete_ssh_key', 'id': 0}):
            with self.subTest(action=action):
                with self.assertRaises(BoundaryError):
                    validate_account_action(action)
        self.assertEqual(self.fake.calls, [])


if __name__ == '__main__':
    unittest.main()
