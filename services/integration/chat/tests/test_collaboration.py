"""Tests for issues, pull requests, releases and bounded API actions."""
import json
import unittest
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

from c03.app import BoundaryError
from luojia_gitea.client import GiteaError, Response

from chat.collaboration import (perform_collab_action, prepare_collab_action, read_collab_action,
                                validate_collab_action)
from chat.gitea import RepositoryClient
from chat.turns import TurnRunner, validate_plan

BASE = 'a' * 40
HEAD = 'b' * 40
REPO = {'id': 7, 'owner': 'student', 'name': 'notes', 'private': True}
ROOT = '/api/v1/repos/student/notes'


def issue(number=3, state='open', title='作业要求', comments=1, pull=False):
    value = {'number': number, 'title': title, 'state': state, 'comments': comments,
             'labels': [{'id': 1, 'name': 'bug'}],
             'user': {'login': 'teacher'}, 'body': '请阅读 README。'}
    if pull:
        value['pull_request'] = {'merged': False}
    return value


def pull(number=5, state='open'):
    return {'number': number, 'title': '修正说明', 'state': state, 'merged': False, 'draft': False,
            'head': {'ref': 'feature/notes', 'sha': HEAD}, 'base': {'ref': 'main', 'sha': BASE},
            'user': {'login': 'teacher'}}


def release(tag='v1.0.0', name='v1.0.0'):
    return {'tag_name': tag, 'name': name, 'draft': False, 'prerelease': False,
            'created_at': '2026-11-30T00:00:00Z'}


class Fake:
    def __init__(self):
        self.calls = []
        self.state = {'issue': 'open', 'pulls': {5: pull()}, 'releases': [release('v0.9.0')],
                      'delete': False, 'review_status': 201, 'comment_body': None,
                      'comment_readback': None, 'review_readback': None, 'starred': False}
        self.admin = True
        self.push = True
        self.label_names = ['bug', 'docs']

    def repo(self):
        return {'id': 7, 'owner': {'login': 'student'}, 'name': 'notes', 'private': True,
                'permissions': {'pull': True, 'push': self.push, 'admin': self.admin},
                'default_branch': 'main', 'empty': False, 'archived': False, 'mirror': False}

    def __call__(self, method, url, headers, body, timeout, max_bytes):
        resource = urlsplit(url)
        self.calls.append((method, resource.path, parse_qs(resource.query), body))
        path = resource.path.removeprefix('/api/v1')
        if path == '/repositories/7' and method == 'GET':
            return self.json(self.repo())
        if path == '/repos/other/notes' and method == 'GET':
            return self.json({'id': 8, 'owner': {'login': 'other'}, 'name': 'notes', 'private': True,
                              'permissions': {'pull': True, 'push': True}})
        if path == '/repos/student/notes' and method == 'GET':
            if self.state['delete']:
                return Response(404, {'Content-Type': 'application/json'}, b'{}')
            return self.json(self.repo())
        if path == ROOT.removeprefix('/api/v1') + '/issues' and method == 'GET':
            rows = [issue(), issue(4, title='合并请求', pull=True)]
            return self.json(rows, headers={'X-Total-Count': '2'})
        if path == '/repos/student/notes/issues' and method == 'POST':
            payload = json.loads(body)
            created = issue(9, title=payload['title'], comments=0)
            created['labels'] = [{'id': 1, 'name': 'bug'}] if payload.get('labels') else []
            created['body'] = payload.get('body', '')
            self.state['created'] = created
            return self.json(created, 201)
        if path == '/repos/student/notes/issues/9' and method == 'GET':
            return self.json(self.state['created'])
        if path == '/repos/student/notes/issues/3' and method == 'GET':
            return self.json(issue(state=self.state['issue']))
        if path == '/repos/student/notes/issues/3' and method == 'PATCH':
            self.state['issue'] = json.loads(body)['state']
            return self.json(issue(state=self.state['issue']))
        if path == '/repos/student/notes/issues/3/comments' and method == 'GET':
            return self.json([{'id': 70, 'body': '收到。', 'user': {'login': 'teacher'}}])
        if path == '/repos/student/notes/issues/3/comments' and method == 'POST':
            payload = json.loads(body)
            self.state['comment_body'] = payload['body']
            return self.json({'id': 77, 'body': payload['body'], 'user': {'login': 'student'}}, 201)
        if path == '/repos/student/notes/issues/comments/77' and method == 'GET':
            text = self.state['comment_readback']
            return self.json({'id': 77, 'body': text if text is not None else self.state['comment_body'],
                              'user': {'login': 'student'}})
        if path == '/repos/student/notes/pulls' and method == 'GET':
            return self.json([self.state['pulls'][5]])
        if path == '/repos/student/notes/pulls/5' and method == 'GET':
            return self.json(self.state['pulls'][5])
        if path == '/repos/student/notes/pulls/5' and method == 'PATCH':
            self.state['pulls'][5] = pull(state=json.loads(body)['state'])
            return self.json(self.state['pulls'][5])
        if path == '/repos/student/notes/pulls/5/reviews' and method == 'POST':
            if self.state['review_status'] != 201:
                return Response(self.state['review_status'], {'Content-Type': 'application/json'}, b'{}')
            payload = json.loads(body)
            review = {'id': 31, 'state': payload['event'], 'body': payload.get('body', ''),
                      'user': {'login': 'student'}}
            self.state['review_readback'] = review
            return self.json(review, 201)
        if path == '/repos/student/notes/pulls/5/reviews' and method == 'GET':
            review = self.state['review_readback'] or {'id': 30, 'state': 'COMMENT', 'body': ''}
            return self.json([review])
        if path == '/repos/student/notes/releases' and method == 'GET':
            return self.json(self.state['releases'])
        if path == '/repos/student/notes/releases' and method == 'POST':
            payload = json.loads(body)
            created = release(payload['tag_name'], payload['name'])
            self.state['releases'].append(created)
            return self.json(created, 201)
        if path == '/repos/student/notes/labels' and method == 'GET':
            return self.json([{'id': index + 1, 'name': name, 'color': 'ff0000'}
                              for index, name in enumerate(self.label_names)])
        if path == '/repos/student/notes/forks' and method == 'POST':
            return self.json({'id': 88, 'owner': {'login': 'student'}, 'name': 'notes', 'private': True,
                              'fork': True, 'parent': {'id': 7}}, 202)
        if path == '/repositories/88' and method == 'GET':
            return self.json({'id': 88, 'owner': {'login': 'student'}, 'name': 'notes', 'private': True})
        if path == '/repos/student/notes' and method == 'DELETE':
            self.state['delete'] = True
            return Response(204, {}, b'')
        if path == '/user/starred/student/notes':
            if method == 'GET':
                return Response(204, {}, b'') if self.state['starred'] else Response(404, {}, b'{}')
            self.state['starred'] = method == 'PUT'
            return Response(204, {}, b'')
        if path == '/repos/student/notes/milestones' and method == 'GET':
            return self.json([{'id': 1, 'title': '期中'}])
        raise AssertionError(f'Unexpected fixture request {method} {resource.path}')

    @staticmethod
    def json(value, status=200, headers=None):
        merged = {'Content-Type': 'application/json', **(headers or {})}
        return Response(status, merged, json.dumps(value).encode())


class CollaborationTests(unittest.TestCase):
    def setUp(self):
        self.fake = Fake()
        self.client = RepositoryClient('https://forge.example.invalid/api/v1', lambda: 'fixture',
                                       transport=self.fake, retries=0)

    def read(self, action):
        return read_collab_action(self.client, REPO, action)

    def test_issue_list_excludes_pull_requests(self):
        result = self.read({'type': 'list_issues', 'repository': 'student/notes'})
        self.assertEqual(result['status'], 'succeeded')
        self.assertEqual([item['number'] for item in result['issues']], [3])
        self.assertNotIn('body', result['issues'][0])
        self.assertEqual(self.fake.calls[0][2]['type'], ['issues'])

    def test_get_issue_returns_recent_comments(self):
        result = self.read({'type': 'get_issue', 'repository': 'student/notes', 'number': 3})
        self.assertEqual(result['issue']['number'], 3)
        self.assertEqual(result['comments'][0]['body'], '收到。')

    def test_issue_number_and_state_are_validated(self):
        for action in ({'type': 'get_issue', 'repository': 'student/notes', 'number': 0},
                       {'type': 'list_issues', 'repository': 'student/notes', 'state': 'merged'},
                       {'type': 'create_issue', 'repository': 'student/notes', 'title': ''},
                       {'type': 'create_issue', 'repository': 'student/notes', 'title': 'a',
                        'labels': ['bug', 'bug']}):
            with self.subTest(action=action):
                with self.assertRaises(BoundaryError) as raised:
                    validate_collab_action(action)
                self.assertEqual(raised.exception.code, 'MODEL_INVALID_RESPONSE')

    def test_create_issue_resolves_labels_and_reads_back(self):
        action = {'type': 'create_issue', 'repository': 'student/notes', 'title': '新任务',
                  'body': '请提交作业。', 'labels': ['bug']}
        expected = prepare_collab_action(self.client, REPO, action)
        self.assertEqual(expected['labels'], [{'id': 1, 'name': 'bug'}])
        result = perform_collab_action(self.client, REPO, action, expected)
        self.assertEqual(result['status'], 'succeeded')
        self.assertEqual(result['issue']['number'], 9)
        self.assertEqual(result['issue']['labels'], ['bug'])

    def test_unknown_label_is_reported_before_any_write(self):
        action = {'type': 'create_issue', 'repository': 'student/notes', 'title': '新任务',
                  'labels': ['不存在']}
        with self.assertRaises(BoundaryError) as raised:
            prepare_collab_action(self.client, REPO, action)
        self.assertEqual(raised.exception.code, 'ISSUE_LABEL_UNKNOWN')
        self.assertEqual([call[0] for call in self.fake.calls], ['GET'])

    def test_comment_is_verified_by_reading_it_back(self):
        action = {'type': 'comment_issue', 'repository': 'student/notes', 'number': 3, 'body': '收到。'}
        expected = prepare_collab_action(self.client, REPO, action)
        result = perform_collab_action(self.client, REPO, action, expected)
        self.assertEqual(result['status'], 'succeeded')
        self.assertEqual(result['comment']['id'], 77)
        self.fake.state['comment_readback'] = '被改动'
        expected = prepare_collab_action(self.client, REPO, action)
        result = perform_collab_action(self.client, REPO, action, expected)
        self.assertEqual((result['status'], result['code']), ('unknown', 'API_CREATE_UNVERIFIED'))

    def test_issue_close_requires_unchanged_target(self):
        action = {'type': 'update_issue', 'repository': 'student/notes', 'number': 3, 'state': 'closed'}
        expected = prepare_collab_action(self.client, REPO, action)
        self.fake.state['issue'] = 'closed'
        with self.assertRaises(BoundaryError) as raised:
            perform_collab_action(self.client, REPO, action, expected)
        self.assertEqual(raised.exception.code, 'ISSUE_CHANGED')

    def test_review_must_match_the_approved_head(self):
        action = {'type': 'review_pull_request', 'repository': 'student/notes', 'number': 5,
                  'event': 'approve'}
        expected = prepare_collab_action(self.client, REPO, action)
        result = perform_collab_action(self.client, REPO, action, expected)
        self.assertEqual((result['status'], result['review']['state']), ('succeeded', 'APPROVED'))
        self.fake.state['pulls'][5] = {**pull(), 'head': {'ref': 'feature/notes', 'sha': 'c' * 40}}
        with self.assertRaises(BoundaryError) as raised:
            perform_collab_action(self.client, REPO, action, expected)
        self.assertEqual(raised.exception.code, 'PULL_REQUEST_CHANGED')

    def test_rejected_review_is_not_retried(self):
        action = {'type': 'review_pull_request', 'repository': 'student/notes', 'number': 5,
                  'event': 'request_changes'}
        expected = prepare_collab_action(self.client, REPO, action)
        self.fake.state['review_status'] = 422
        with self.assertRaises(BoundaryError) as raised:
            perform_collab_action(self.client, REPO, action, expected)
        self.assertEqual(raised.exception.code, 'REVIEW_REJECTED')

    def test_release_requires_absent_tag_and_reads_back(self):
        action = {'type': 'create_release', 'repository': 'student/notes', 'tag': 'v1.0.0',
                  'title': 'v1.0.0'}
        expected = prepare_collab_action(self.client, REPO, action)
        result = perform_collab_action(self.client, REPO, action, expected)
        self.assertEqual((result['status'], result['release']['tag']), ('succeeded', 'v1.0.0'))
        with self.assertRaises(BoundaryError) as raised:
            prepare_collab_action(self.client, REPO, action)
        self.assertEqual(raised.exception.code, 'RELEASE_TAG_EXISTS')

    def test_delete_requires_repository_admin(self):
        action = {'type': 'delete_repository', 'repository': 'student/notes'}
        self.fake.admin = False
        with self.assertRaises(BoundaryError) as raised:
            prepare_collab_action(self.client, REPO, action)
        self.assertEqual(raised.exception.code, 'REPOSITORY_ADMIN_REQUIRED')
        self.fake.admin = True
        expected = prepare_collab_action(self.client, REPO, action)
        result = perform_collab_action(self.client, REPO, action, expected)
        self.assertEqual(result['status'], 'succeeded')
        self.assertEqual(result['target'], 'student/notes')
        self.assertNotIn('repository', result)

    def test_fork_is_verified_against_the_authenticated_account(self):
        action = {'type': 'fork_repository', 'repository': 'student/notes'}
        expected = prepare_collab_action(self.client, REPO, action)
        self.assertEqual(perform_collab_action(self.client, REPO, action, expected, login='student')['status'],
                         'succeeded')
        result = perform_collab_action(self.client, REPO, action, expected, login='other')
        self.assertEqual((result['status'], result['code']), ('unknown', 'FORK_UNVERIFIED'))

    def test_generic_api_rejects_denied_paths_and_missing_method(self):
        for action in ({'type': 'read_api', 'repository': 'student/notes', 'path': 'contents/README.md'},
                       {'type': 'read_api', 'repository': 'student/notes', 'path': '../admin'},
                       {'type': 'call_api', 'repository': 'student/notes', 'path': 'labels', 'method': 'GET'},
                       {'type': 'call_api', 'repository': 'student/notes', 'path': 'labels', 'method': 'POST',
                        'body': {'names': ['x' * 9000]}}):
            with self.subTest(action=action):
                with self.assertRaises(BoundaryError):
                    validate_collab_action(action)

    def test_read_api_returns_bounded_json(self):
        result = self.read({'type': 'read_api', 'repository': 'student/notes', 'path': 'milestones'})
        self.assertEqual(result['status'], 'succeeded')
        self.assertIn('期中', result['api']['detail'])

    def test_call_api_writes_then_reports_readback(self):
        action = {'type': 'call_api', 'repository': 'student/notes', 'path': 'milestones',
                  'method': 'GET', 'body': {}}
        action['method'] = 'POST'
        expected = prepare_collab_action(self.client, REPO, action)

        class Echo(Fake):
            def __call__(self, method, url, headers, body, timeout, max_bytes):
                resource = urlsplit(url)
                path = resource.path.removeprefix('/api/v1')
                self.calls.append((method, path, None, body))
                if method == 'POST':
                    return self.json({'id': 2, 'title': '期末'}, 201)
                if method == 'GET':
                    return self.json([{'id': 2, 'title': '期末'}])
                raise AssertionError(path)

        echo = Echo()
        client = RepositoryClient('https://forge.example.invalid/api/v1', lambda: 'fixture',
                                  transport=echo, retries=0)
        result = perform_collab_action(client, REPO, action, expected)
        self.assertEqual(result['status'], 'succeeded')
        self.assertIn('期末', result['api']['detail'])
        self.assertEqual(result['api']['method'], 'POST')

    def test_plan_accepts_collaboration_actions_and_rejects_extra_fields(self):
        plan = {'actions': [
            {'type': 'list_issues', 'repository': 'student/notes'},
            {'type': 'create_issue', 'repository': 'student/notes', 'title': '新任务', 'labels': ['bug']},
        ]}
        self.assertEqual(validate_plan(plan, set()), plan)
        bad = {'actions': [{'type': 'create_issue', 'repository': 'student/notes', 'title': 'x',
                            'unknown': True}]}
        with self.assertRaises(BoundaryError):
            validate_plan(bad, set())

    def test_star_and_unstar_are_verified(self):
        action = {'type': 'star_repository', 'repository': 'student/notes'}
        expected = prepare_collab_action(self.client, REPO, action)
        self.assertFalse(expected['starred'])
        result = perform_collab_action(self.client, REPO, action, expected)
        self.assertEqual(result['status'], 'succeeded')
        self.assertTrue(self.fake.state['starred'])
        with self.assertRaises(BoundaryError) as raised:
            prepare_collab_action(self.client, REPO, action)
        self.assertEqual(raised.exception.code, 'STAR_EXISTS')
        undo = {'type': 'unstar_repository', 'repository': 'student/notes'}
        expected = prepare_collab_action(self.client, REPO, undo)
        self.assertEqual(perform_collab_action(self.client, REPO, undo, expected)['status'], 'succeeded')
        self.assertFalse(self.fake.state['starred'])

    def test_runner_confirms_then_executes_issue_creation(self):
        store = Mock()
        receipt = {'turn_id': '9a1e2c3d-0000-4000-8000-000000000000', 'actions': [], 'tools': []}
        runner = TurnRunner(store, {'id': 5, 'login': 'student'}, self.client, receipt, [], None,
                            workspace=7, agent_mode='full')
        action = {'type': 'create_issue', 'repository': 'workspace', 'title': '新任务'}
        pending_result = runner.run_in_mode([action])
        self.assertEqual(pending_result['status'], 'needs_confirmation')
        self.assertEqual(pending_result['next_step']['type'], 'approve_action')
        pending = store.save_turn.call_args.args[2]
        self.assertEqual(pending['action'], action)
        done = runner.run_in_mode([action], approved=pending)
        self.assertEqual(done['status'], 'succeeded')
        self.assertEqual(done['actions'][0]['type'], 'create_issue')
        self.assertEqual(done['actions'][0]['issue']['number'], 9)

    def test_runner_accepts_native_issue_creation_by_read_only_collaborator(self):
        self.fake.admin = self.fake.push = False
        store = Mock()
        receipt = {'turn_id': '9a1e2c3d-0000-4000-8000-000000000002', 'actions': [], 'tools': []}
        runner = TurnRunner(store, {'id': 5, 'login': 'guest'}, self.client, receipt, [], None,
                            workspace=7, agent_mode='workspace')
        action = {'type': 'create_issue', 'repository': 'workspace', 'title': '协作建议'}
        self.assertEqual(runner.run_in_mode([action])['status'], 'needs_confirmation')
        pending = store.save_turn.call_args.args[2]
        self.assertEqual(runner.run_in_mode([action], approved=pending)['status'], 'succeeded')

    def test_update_pull_request_reopens_unmerged_request(self):
        self.fake.state['pulls'][5] = pull(state='closed')
        action = {'type': 'update_pull_request', 'repository': 'student/notes', 'number': 5, 'state': 'open'}
        pending = prepare_collab_action(self.client, REPO, action)
        result = perform_collab_action(self.client, REPO, action, pending)
        self.assertEqual(result['pull_request']['state'], 'open')
        self.fake.state['pulls'][5] = {**pull(state='closed'), 'merged': True}
        with self.assertRaisesRegex(BoundaryError, 'PULL_REQUEST_CLOSED'):
            prepare_collab_action(self.client, REPO, action)

    def test_workspace_mode_refuses_collaboration_writes_to_other_repositories(self):
        store = Mock()
        receipt = {'turn_id': '9a1e2c3d-0000-4000-8000-000000000001', 'actions': [], 'tools': []}
        runner = TurnRunner(store, {'id': 5, 'login': 'student'}, self.client, receipt, [], None,
                            workspace=7, agent_mode='workspace')
        action = {'type': 'comment_issue', 'repository': 'other/notes', 'number': 3, 'body': '收到。'}
        done = runner.run_in_mode([action])
        self.assertEqual(done['status'], 'failed')
        self.assertEqual(done['actions'][0]['code'], 'WORKSPACE_WRITE_REQUIRED')

    def test_api_json_surfaces_status_codes(self):
        client = RepositoryClient('https://forge.example.invalid/api/v1', lambda: 'fixture',
                                  transport=lambda *args: Response(403, {}, b''), retries=0)
        with self.assertRaises(GiteaError) as raised:
            client.api_json('GET', '/repos/student/notes/issues')
        self.assertEqual((raised.exception.code, raised.exception.status), ('FORBIDDEN', 403))


if __name__ == '__main__':
    unittest.main()
