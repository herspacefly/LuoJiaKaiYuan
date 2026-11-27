import json
import unittest
from unittest.mock import Mock

from c03.app import BoundaryError
from luojia_gitea.client import GiteaError, Response

from chat.ci_workflows import list_ci_workflows, perform_ci_action
from chat.gitea import RepositoryClient


REPO = {'id': 16, 'owner': 'student', 'name': 'course', 'private': True}
ORIGIN = 'https://platform.example'
ACTION = {'type': 'run_workflow', 'repository': 'workspace', 'workflow': '测试.yml', 'ref': 'HEAD'}


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.transport = Mock()
        self.client = RepositoryClient(ORIGIN + '/api/v1', lambda: 'fixture-token', transport=self.transport)

    def test_default_branch_dispatch_records_exact_run_and_same_origin_url(self):
        raw = {**REPO, 'owner': {'login': REPO['owner']}, 'permissions': {'push': True, 'pull': True},
               'default_branch': 'course/main'}
        self.transport.side_effect = [
            Response(200, {'Content-Type': 'application/json'}, json.dumps(raw).encode()),
            Response(200, {}, json.dumps({'workflow_run_id': 135,
                                          'html_url': ORIGIN + '/student/course/actions/runs/9'}).encode()),
        ]
        result = perform_ci_action(self.client, REPO, dict(ACTION, inputs={'mode': 'test'}))
        self.assertEqual((result['run_id'], result['run_state'], result['workflow_url']),
                         (135, 'submitted', '/student/course/actions/runs/9'))
        method, url, headers, body, *_ = self.transport.call_args.args
        self.assertEqual((method, url), ('POST', ORIGIN + '/api/v1/repos/student/course/actions/workflows/'
                                               '%E6%B5%8B%E8%AF%95.yml/dispatches?return_run_details=true'))
        self.assertEqual(headers['Authorization'], 'Bearer fixture-token')
        self.assertEqual(json.loads(body), {'ref': 'refs/heads/course/main', 'inputs': {'mode': 'test'}})
        self.assertEqual(self.transport.call_count, 2)

    def test_dispatch_denial_and_ambiguous_failure_are_not_retried(self):
        action = dict(ACTION, ref='refs/tags/v2')
        self.transport.return_value = Response(403, {}, b'forbidden')
        with self.assertRaisesRegex(BoundaryError, 'CI_WORKFLOW_DENIED'):
            perform_ci_action(self.client, REPO, action)
        self.transport.assert_called_once()
        self.transport.reset_mock()
        self.transport.side_effect = GiteaError('UPSTREAM_TIMEOUT')
        self.assertEqual(perform_ci_action(self.client, REPO, action)['status'], 'unknown')
        self.transport.assert_called_once()

    def test_list_and_validation_use_repository_workflow_ids(self):
        self.transport.return_value = Response(200, {'Content-Type': 'application/json'}, json.dumps({
            'total_count': 2,
            'workflows': [{'id': 'check.yml', 'state': 'active', 'name': '检查'}, {'id': '../outside.yml'}],
        }).encode())
        result = list_ci_workflows(self.client, REPO)
        self.assertEqual(result['workflows'], [{'id': 'check.yml', 'state': 'active', 'name': '检查'}])
        self.transport.reset_mock()
        with self.assertRaises(ValueError):
            perform_ci_action(self.client, REPO, dict(ACTION, workflow='../outside.yml'))
        self.transport.assert_not_called()
