"""Keep the chat workbench fail-closed while the trusted merge adapter is unavailable."""

import unittest
from unittest.mock import Mock

from c03.app import BoundaryError

from chat.collaboration import perform_collab_action, prepare_collab_action
from chat.git_operations import perform_git_action
from chat.turns import TurnRunner


SHA = 'a' * 40
REPO = {'id': 7, 'owner': 'student', 'name': 'notes', 'private': True}
MERGE = {'type': 'merge_pull_request', 'repository': 'workspace', 'number': 5}


class MergeTests(unittest.TestCase):
    def setUp(self):
        self.client = Mock()
        self.client.repo_by_id.return_value = REPO
        self.client.get.return_value = {
            'number': 5, 'title': '修正说明', 'state': 'open', 'merged': False,
            'head': {'ref': 'feature/notes', 'sha': SHA, 'repo': {'id': 7}},
            'base': {'ref': 'main', 'sha': SHA, 'repo': {'id': 7}},
        }

    def test_merge_checks_status_without_writing(self):
        result = perform_git_action(self.client, REPO, MERGE)
        self.assertEqual((result['status'], result['code']), ('failed', 'MERGE_GATE_UNAVAILABLE'))
        self.assertFalse(result['pull_request']['merged'])
        self.client.get.assert_called_once_with('/repos/student/notes/pulls/5')
        self.client.api_json.assert_not_called()
        self.client.request.assert_not_called()

    def test_agent_shows_unavailable_gate_instead_of_offering_an_approval(self):
        store = Mock()
        store.stop_requested.return_value = False
        receipt = {'turn_id': '9a1e2c3d-0000-4000-8000-000000000002', 'actions': [], 'tools': []}
        runner = TurnRunner(store, {'id': 5, 'login': 'student'}, self.client, receipt, [], None,
                            workspace=7, agent_mode='full')
        result = runner.run_in_mode([MERGE])
        self.assertEqual(result['status'], 'failed')
        self.assertIsNone(result['next_step'])
        self.assertEqual(result['actions'][0]['code'], 'MERGE_GATE_UNAVAILABLE')
        self.client.api_json.assert_not_called()

    def test_generic_write_entry_uses_the_same_gate(self):
        action = {'type': 'call_api', 'repository': 'workspace', 'method': 'POST', 'path': 'pulls/5/merge'}
        for perform in (lambda: prepare_collab_action(self.client, REPO, action),
                        lambda: perform_collab_action(self.client, REPO, action, {})):
            with self.assertRaises(BoundaryError) as raised:
                perform()
            self.assertEqual(raised.exception.code, 'MERGE_GATE_UNAVAILABLE')
        self.client.api_json.assert_not_called()
