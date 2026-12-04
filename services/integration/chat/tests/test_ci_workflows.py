import json
import unittest
from unittest.mock import Mock

from c03.app import BoundaryError
from luojia_gitea.client import GiteaError, Response

from chat.ci_workflows import list_ci_workflows, perform_ci_action, prepare_ci_action, read_ci_runs
from chat.gitea import RepositoryClient
from chat.turns import TurnRunner, validate_plan


REPO = {'id': 16, 'owner': 'student', 'name': 'course', 'private': True}
ORIGIN = 'https://platform.example'
ACTION = {'type': 'run_workflow', 'repository': 'workspace', 'workflow': '测试.yml', 'ref': 'HEAD'}
RUN = {'id': 135, 'repository_id': 16, 'run_number': 9, 'status': 'queued', 'run_attempt': 1,
       'head_sha': '1' * 40, 'html_url': ORIGIN + '/student/course/actions/runs/9'}


def response(value, status=200):
    return Response(status, {'Content-Type': 'application/json'}, json.dumps(value).encode())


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

    def test_reads_paged_run_data_and_keeps_only_same_origin_workspace_links(self):
        run = {'id': 135, 'repository_id': 16, 'run_number': 9, 'status': 'completed',
               'conclusion': 'success', 'head_branch': 'main', 'html_url': ORIGIN + '/student/course/actions/runs/9'}
        self.transport.side_effect = [
            Response(200, {'Content-Type': 'application/json'},
                     json.dumps({'total_count': 41, 'workflow_runs': [run]}).encode()),
            Response(200, {'Content-Type': 'application/json'},
                     json.dumps({**run, 'html_url': 'https://outside.invalid/student/course/actions/runs/9'}).encode()),
        ]
        _, listed = read_ci_runs(self.client, REPO, {'type': 'list_ci_runs', 'page': 2})
        self.assertTrue(listed['more'])
        self.assertEqual(listed['runs'][0]['workflow_url'], '/student/course/actions/runs/9')
        _, read = read_ci_runs(self.client, REPO, {'type': 'get_ci_run', 'run_id': 135})
        self.assertEqual(read['runs'], [{'id': 135, 'number': 9, 'status': 'completed', 'conclusion': 'success',
                                         'head_branch': 'main', 'workflow_url': '/student/course/actions'}])
        self.assertTrue(self.transport.call_args.args[1].endswith('/repos/student/course/actions/runs/135'))

    def test_repository_scoped_zero_id_can_use_matching_embedded_repository(self):
        action = {'type': 'get_ci_run', 'repository': 'workspace', 'run_id': 135}
        scoped = {**RUN, 'repository_id': 0, 'repository': {'id': REPO['id']}}
        self.transport.side_effect = [response(scoped), response({**scoped, 'repository': {'id': 23}})]
        self.assertEqual(read_ci_runs(self.client, REPO, action)[1]['runs'][0]['id'], 135)
        with self.assertRaisesRegex(GiteaError, 'INVALID_CI_RUN'):
            read_ci_runs(self.client, REPO, action)

    def test_cancel_and_rerun_verify_same_run_state_after_one_native_request(self):
        cancelled = {**RUN, 'status': 'completed', 'conclusion': 'cancelled'}
        for kind, verb, before, after, status in (
                ('cancel_ci_run', 'cancel', RUN, cancelled, 200),
                ('rerun_ci_run', 'rerun', cancelled, {**RUN, 'run_attempt': 2}, 201)):
            with self.subTest(kind=kind):
                action = {'type': kind, 'repository': 'workspace', 'run_id': 135}
                self.transport.reset_mock()
                self.transport.side_effect = [response(before), response(after, status), response(after)]
                validate_plan({'actions': [action]}, set())
                expected = prepare_ci_action(self.client, REPO, action)
                observed = perform_ci_action(self.client, REPO, action, expected=expected)
                self.assertEqual(observed['status'], 'succeeded')
                self.assertEqual(observed['runs'][0]['attempt'], after['run_attempt'])
                initial, mutation, verification = self.transport.call_args_list
                self.assertEqual(initial.args[:2], verification.args[:2])
                self.assertEqual(mutation.args[:2], ('POST', initial.args[1] + '/' + verb))

    def test_rerun_uncertain_when_old_attempt_still_reported(self):
        action = {'type': 'rerun_ci_run', 'repository': 'workspace', 'run_id': 135}
        self.transport.side_effect = [response(RUN), GiteaError('UPSTREAM_TIMEOUT'), response(RUN)]
        self.assertEqual(perform_ci_action(self.client, REPO, action)['code'], 'CI_RUN_CHANGE_UNVERIFIED')
        self.assertEqual([call.args[0] for call in self.transport.call_args_list], ['GET', 'POST', 'GET'])

    def test_confirmation_rejects_changed_run_attempt_without_mutating(self):
        action = {'type': 'cancel_ci_run', 'repository': 'workspace', 'run_id': 135}
        self.transport.side_effect = [response(RUN), response({**RUN, 'run_attempt': 2})]
        runner = TurnRunner.__new__(TurnRunner)
        runner.agent_mode = 'workspace'
        runner.workspace = REPO['id']
        runner.client = self.client
        runner.action_repository = Mock(return_value=REPO)
        _, expected = runner.prepare_mutation(action)
        with self.assertRaisesRegex(BoundaryError, 'REPOSITORY_APPROVAL_STALE'):
            runner.execute_approved(action, {'repository': REPO, 'expected': expected})
        self.assertEqual([call.args[0] for call in self.transport.call_args_list], ['GET', 'GET'])
