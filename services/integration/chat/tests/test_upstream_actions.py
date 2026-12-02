"""Workbench keeps sync writes tied to the confirmed target and caller grant."""
import json
import time
from unittest import TestCase
from unittest.mock import Mock

from c03.app import BoundaryError
from chat.turns import TurnRunner, validate_plan
from chat.upstream_actions import sync_status
from luojia_gitea.client import Response

REPO = {'id': 7, 'owner': 'student', 'name': 'topic', 'private': True}
ACTION = {'type': 'start_upstream_sync', 'repository': 'student/topic'}
TASK = 'harmless-task-fixture-00001'
PREVIEW = {'repository_id': REPO['id'], 'target_branch': 'main', 'upstream_branch': None,
           'upstream_url': 'https://github.com/owner/topic.git', 'expected_config': 'b' * 64}


def reply(status, data):
    return Response(status, {'Content-Type': 'application/json'}, json.dumps(data).encode())


class UpstreamActionsTests(TestCase):
    def setUp(self):
        self.client = Mock(base='https://platform.example/api/v1', timeout=5, grant_expires=int(time.time()) + 60)
        self.client._token_provider.return_value = 'test-auth-fixture'
        self.client.allowed_repo.return_value = REPO
        self.store = Mock()
        self.store.stop_requested.return_value = False
        self.runner = TurnRunner(self.store, {'id': 4, 'login': 'student'}, self.client,
                                 {'turn_id': 'turn', 'actions': []}, [], None, agent_mode='full')

    def test_confirmation_submits_idempotent_no_secret_payload_to_one_fixed_route(self):
        self.client._transport.side_effect = (
            reply(200, PREVIEW), reply(200, PREVIEW), reply(202, {'task_id': TASK, 'status': 'Queued'}),
        )
        pending = self.runner.run_in_mode([ACTION])
        self.assertEqual(pending['status'], 'needs_confirmation')
        approval = self.store.save_turn.call_args.args[2]
        self.assertEqual(self.client._transport.call_count, 1)
        self.assertEqual(pending['next_step']['action']['details']['upstream_url'], PREVIEW['upstream_url'])
        outcome = self.runner.execute_approved(ACTION, approval)
        self.assertEqual(outcome['upstream_sync'], {'task_id': TASK, 'status': 'Queued'})
        method, url, headers, body, *_ = self.client._transport.call_args.args
        self.assertEqual((method, url), ('POST', 'https://platform.example/api/repos/7/sync'))
        self.assertEqual(headers['Authorization'], 'Bearer test-auth-fixture')
        self.assertEqual(headers['Idempotency-Key'], approval['approval_id'])
        self.assertEqual(json.loads(body), {'expected_config': PREVIEW['expected_config'],
                                            'grant_expires': self.client.grant_expires})

    def test_policy_change_after_confirmation_does_not_dispatch(self):
        self.client._transport.side_effect = (reply(200, PREVIEW), reply(200, {**PREVIEW, 'expected_config': 'c' * 64}))
        self.runner.run_in_mode([ACTION])
        with self.assertRaisesRegex(BoundaryError, 'REPOSITORY_APPROVAL_STALE'):
            self.runner.execute_approved(ACTION, self.store.save_turn.call_args.args[2])
        self.assertTrue(all(call.args[0] == 'GET' for call in self.client._transport.call_args_list))

    def test_status_preserves_terminal_result_and_drops_legacy_error_log(self):
        self.client._transport.return_value = reply(200, {
            'task_id': TASK, 'status': 'Failed', 'phase': 'fetch', 'code': 'UPSTREAM_AUTH_REQUIRED',
            'error_log': 'ignored', 'target_may_have_changed': False,
        })
        status = sync_status(self.client, TASK)
        self.assertEqual(status['status'], 'Failed')
        self.assertEqual(status['code'], 'UPSTREAM_AUTH_REQUIRED')
        self.assertNotIn('error_log', status)

    def test_status_handles_queued_task_without_error_code(self):
        self.client._transport.return_value = reply(200, {
            'task_id': TASK, 'status': 'Queued', 'phase': 'queued', 'code': '',
        })
        self.assertEqual(sync_status(self.client, TASK), {
            'task_id': TASK, 'status': 'Queued', 'phase': 'queued', 'code': None,
            'target_may_have_changed': False,
        })

    def test_plan_rejects_user_urls_and_task_path_traversal(self):
        for action in ({**ACTION, 'url': 'https://example.com/topic'}, {'type': 'get_upstream_sync', 'task_id': '../'}):
            with self.assertRaisesRegex(BoundaryError, 'MODEL_INVALID_RESPONSE'):
                validate_plan({'actions': [action]}, set())
