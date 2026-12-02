"""Verify Chat mutation previews remain tied to the review service's current state."""
from unittest import TestCase
from unittest.mock import Mock, patch

from c03.app import BoundaryError
from chat.publish_review import prepare_review_action, review_write
from chat.turns import TurnRunner, validate_plan

REPO = {'id': 7, 'owner': 'student', 'name': 'project', 'private': True}
COMMIT = 'a' * 40
REQUEST_ID = '00000000-0000-4000-8000-000000000001'
CONSENT = {'destination': 'https://model.example/v1/chat/completions', 'model': 'fixture', 'consent_id': 'bound'}
SUBMIT = {'type': 'submit_publish_request', 'repository': 'student/project', 'summary': '准备发布', 'ai_review': True}


class PublishReviewActionTests(TestCase):
    def test_submission_uses_fixed_commit_and_consent_from_service(self):
        preview = {'repo': REPO, 'commit_sha': COMMIT, 'ai_review': CONSENT}
        client = object()
        with patch('chat.publish_review.review_call', side_effect=(preview, {'request': {}})) as call:
            expected = prepare_review_action(client, SUBMIT, REPO)
            review_write(client, SUBMIT, expected, REPO)
        self.assertEqual(call.call_args_list[0].args,
                         (client, 'GET', '/repositories/student/project/submission-preview'))
        self.assertEqual(call.call_args_list[1].args[3], {
            'owner': 'student', 'name': 'project', 'summary': '准备发布',
            'expected_commit_sha': COMMIT, 'ai_review_consent': 'bound',
        })

    def test_approval_stops_when_commit_or_destination_changed(self):
        store = Mock()
        store.stop_requested.return_value = False
        client = Mock()
        client.allowed_repo.return_value = REPO
        runner = TurnRunner(store, {'id': 4, 'login': 'student'}, client, {'turn_id': 'turn', 'actions': []},
                            [], None, agent_mode='full')
        initial = {'repo': REPO, 'commit_sha': COMMIT, 'ai_review': CONSENT}
        changed = {**initial, 'commit_sha': 'b' * 40}
        with patch('chat.publish_review.review_call', side_effect=(initial, changed)) as call:
            receipt = runner.run_in_mode([SUBMIT])
            self.assertEqual(receipt['status'], 'needs_confirmation')
            pending = store.save_turn.call_args.args[2]
            with self.assertRaisesRegex(BoundaryError, 'REPOSITORY_APPROVAL_STALE'):
                runner.execute_approved(SUBMIT, pending)
        self.assertTrue(all(entry.args[1] == 'GET' for entry in call.call_args_list))

    def test_review_action_contract_rejects_invalid_ids_and_missing_rejection_reasons(self):
        for fields in ({'request_id': '../requests', 'decision': 'approved'},
                       {'request_id': REQUEST_ID, 'decision': 'rejected'}):
            with self.subTest(fields=fields), self.assertRaisesRegex(BoundaryError, 'MODEL_INVALID_RESPONSE'):
                validate_plan({'actions': [{'type': 'decide_publish_request', **fields}]}, set())
