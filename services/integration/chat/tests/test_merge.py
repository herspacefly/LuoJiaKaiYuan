"""Tests for pull-request merging and its confirmation flow."""
import json
import unittest
from unittest.mock import Mock
from urllib.parse import urlsplit

from c03.app import BoundaryError
from luojia_gitea.client import Response

from chat.gitea import RepositoryClient
from chat.git_operations import perform_git_action
from chat.turns import TurnRunner

BASE = 'a' * 40
HEAD = 'b' * 40
MERGE = 'c' * 40
REPO = {'id': 7, 'owner': 'student', 'name': 'notes', 'private': True}
PATH = '/api/v1/repos/student/notes'


def pull(state='open', merged=False, base_sha=BASE):
    return {'number': 5, 'title': '修正说明', 'state': state, 'merged': merged,
            'head': {'ref': 'feature/notes', 'sha': HEAD, 'repo': {'id': 7}},
            'base': {'ref': 'main', 'sha': base_sha, 'repo': {'id': 7}}}


class MergeFake:
    def __init__(self):
        self.calls = []
        self.merged = False
        self.state = 'open'
        self.merge_response = {'merged': True, 'sha': MERGE}
        self.merge_status = 200

    def __call__(self, method, url, headers, body, timeout, max_bytes):
        resource = urlsplit(url)
        self.calls.append((method, resource.path))
        if resource.path == '/api/v1/repositories/7':
            return self.json({'id': 7, 'owner': {'login': 'student'}, 'name': 'notes', 'private': True,
                              'permissions': {'pull': True, 'push': True}, 'default_branch': 'main',
                              'empty': False, 'archived': False, 'mirror': False})
        if resource.path == PATH and method == 'GET':
            return self.json({'id': 7, 'owner': {'login': 'student'}, 'name': 'notes', 'private': True,
                              'permissions': {'pull': True, 'push': True}, 'default_branch': 'main',
                              'empty': False, 'archived': False, 'mirror': False})
        if resource.path == PATH + '/pulls/5' and method == 'GET':
            if self.merged:
                return self.json(pull('closed', True, MERGE))
            return self.json(pull(self.state))
        if resource.path == PATH + '/pulls/5/merge' and method == 'POST':
            assert json.loads(body)['Do'] == 'squash'
            if self.merge_status != 200:
                return Response(self.merge_status, {'Content-Type': 'application/json'}, b'{}')
            if self.merge_response.get('merged') is True:
                self.merged = True
            return self.json(self.merge_response, self.merge_status)
        if resource.path == PATH + '/branches/main' and method == 'GET':
            return self.json({'name': 'main', 'protected': False, 'commit': {'id': MERGE if self.merged else BASE}})
        raise AssertionError(f'Unexpected fixture request {method} {resource.path}')

    @staticmethod
    def json(value, status=200):
        return Response(status, {'Content-Type': 'application/json'}, json.dumps(value).encode())


class MergeTests(unittest.TestCase):
    def setUp(self):
        self.fake = MergeFake()
        self.client = RepositoryClient('https://forge.example.invalid/api/v1', lambda: 'fixture',
                                       transport=self.fake, retries=0)
        self.action = {'type': 'merge_pull_request', 'repository': 'student/notes', 'number': 5}

    def test_squash_merge_is_verified_against_the_base_branch(self):
        result = perform_git_action(self.client, REPO, self.action)
        self.assertEqual((result['status'], result['method']), ('succeeded', 'squash'))
        self.assertEqual(result['commit_sha'], MERGE)
        self.assertTrue(result['pull_request']['merged'])
        self.assertEqual([call[0] for call in self.fake.calls],
                         ['GET', 'POST', 'GET', 'GET'])

    def test_unmergeable_response_is_reported_as_conflict(self):
        self.fake.merge_response = {'merged': False, 'message': 'conflicts'}
        with self.assertRaises(BoundaryError) as raised:
            perform_git_action(self.client, REPO, self.action)
        self.assertEqual(raised.exception.code, 'MERGE_CONFLICT')

    def test_platform_rejection_is_not_retried(self):
        self.fake.merge_status = 405
        with self.assertRaises(BoundaryError) as raised:
            perform_git_action(self.client, REPO, self.action)
        self.assertEqual(raised.exception.code, 'MERGE_REJECTED')
        self.assertEqual([call[0] for call in self.fake.calls], ['GET', 'POST'])

    def test_closed_or_merged_pull_requests_are_refused(self):
        self.fake.merged = True
        with self.assertRaises(BoundaryError) as raised:
            perform_git_action(self.client, REPO, self.action)
        self.assertEqual(raised.exception.code, 'PULL_REQUEST_MERGED')
        self.fake.merged = False
        self.fake.state = 'closed'
        with self.assertRaises(BoundaryError) as raised:
            perform_git_action(self.client, REPO, self.action)
        self.assertEqual(raised.exception.code, 'PULL_REQUEST_CLOSED')

    def test_merge_waits_for_confirmation_before_any_write(self):
        store = Mock()
        receipt = {'turn_id': '9a1e2c3d-0000-4000-8000-000000000002', 'actions': [], 'tools': []}
        runner = TurnRunner(store, {'id': 5, 'login': 'student'}, self.client, receipt, [], None,
                            workspace=7, agent_mode='full')
        result = runner.run_in_mode([self.action])
        self.assertEqual(result['status'], 'needs_confirmation')
        self.assertEqual(result['next_step']['action']['type'], 'merge_pull_request')
        self.assertFalse(any(method == 'POST' for method, _ in self.fake.calls))
        pending = store.save_turn.call_args.args[2]
        done = runner.run_in_mode([self.action], approved=pending)
        self.assertEqual(done['status'], 'succeeded')
        self.assertEqual(done['actions'][0]['commit_sha'], MERGE)


if __name__ == '__main__':
    unittest.main()
