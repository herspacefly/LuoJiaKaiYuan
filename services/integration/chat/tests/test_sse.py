"""Check turn streaming, replay and cooperative cancellation at the HTTP boundary."""
from copy import deepcopy
import json
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase
from unittest.mock import Mock, patch
from uuid import uuid4

from cryptography.fernet import Fernet
from flask import g

from chat.app import API, create_app

ORIGIN = 'https://platform.example'
USER = 17
CSRF = 'fixture-csrf'


def parse_event(block):
    event, data = block.decode().splitlines()[:2]
    return event.removeprefix('event: '), json.loads(data.removeprefix('data: '))


class StreamTests(TestCase):
    def setUp(self):
        sessions = self.enterContext(TemporaryDirectory())
        self.store = self.enterContext(patch('chat.app.Store')).return_value
        self.store.injected_memories.return_value = []
        self.model = self.enterContext(patch('chat.app.Model.propose'))
        self.gitea = Mock()
        self.enterContext(patch('chat.app.identity', side_effect=self.identity))
        self.enterContext(patch('c03.app.identity', side_effect=self.identity))
        self.rows = {}
        self.requests = {}
        self.cancelled = set()
        self.store.claim.side_effect = self.claim
        self.store.save_turn.side_effect = self.save
        self.store.get_turn.side_effect = self.get_turn
        self.store.get_request.side_effect = lambda user, request_id: self.get_turn(user, self.requests[request_id])
        self.store.stop_requested.side_effect = lambda user, turn_id: (user, turn_id) in self.cancelled
        self.store.request_stop.side_effect = self.cancel
        self.saved_terminal = Event()
        model_key = Fernet.generate_key()
        self.store.model.return_value = {
            'provider': 'deepseek', 'model': 'test-model',
            'ciphertext': Fernet(model_key).encrypt(b'fixture-model-key'),
            'endpoint': None, 'search_ciphertext': None, 'settings': {},
        }
        self.client = create_app({
            'TESTING': True, 'CHAT_PUBLIC_ORIGIN': ORIGIN, 'CHAT_GITEA_ORIGIN': ORIGIN,
            'CHAT_SECRET_KEY': 'test-session-signing-credential-only',
            'CHAT_DATABASE_URL': 'postgresql+psycopg://integration:fixture@127.0.0.1/integration',
            'CHAT_TOKEN_KEY': Fernet.generate_key(), 'CHAT_MODEL_KEY': model_key,
            'CHAT_CLIENT_ID': 'fixture-client', 'CHAT_CLIENT_SECRET': 'fixture-client-secret',
            'CHAT_SESSION_DIR': sessions,
        }).test_client()
        with self.client.session_transaction(base_url=ORIGIN) as session:
            session['csrf'] = CSRF
        self.headers = {'Origin': ORIGIN, 'X-CSRF-Token': CSRF}
        self.payload = {'request_id': str(uuid4()), 'message': '你好', 'attachment_ids': []}

    def identity(self):
        g.c03_user = {'login': 'student'}
        return USER, self.gitea

    def get_turn(self, user, turn_id):
        return deepcopy(self.rows.get((user, turn_id)))

    def claim(self, user, request_id, fingerprint, receipt):
        if turn_id := self.requests.get(request_id):
            return self.get_turn(user, turn_id), False
        self.requests[request_id] = turn_id = receipt['turn_id']
        self.rows[(user, turn_id)] = {'fingerprint': fingerprint, 'receipt': deepcopy(receipt)}
        return self.get_turn(user, turn_id), True

    def save(self, user, receipt, pending):
        self.rows[(user, receipt['turn_id'])]['receipt'] = deepcopy(receipt)
        if receipt['status'] != 'processing':
            self.saved_terminal.set()

    def cancel(self, user, turn_id):
        row = self.get_turn(user, turn_id)
        if row is not None and row['receipt']['status'] == 'processing':
            self.cancelled.add((user, turn_id))
        return row

    def open_stream(self, *, headers=None, buffered=False):
        result = self.client.post(API + '/turns/stream', json=self.payload,
                                  headers=self.headers if headers is None else headers,
                                  base_url=ORIGIN, buffered=buffered)
        self.addCleanup(result.close)
        return result

    def test_delta_arrives_before_reply_and_replay_uses_durable_receipt(self):
        can_finish = Event()
        self.addCleanup(can_finish.set)

        def proposal(*args, on_delta, **kwargs):
            on_delta('你好')
            if not can_finish.wait(3):
                raise RuntimeError('client did not observe live delta')
            on_delta('！')
            return {'reply': '你好！'}

        self.model.side_effect = proposal
        result = self.open_stream()
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.mimetype, 'text/event-stream')
        self.assertEqual(result.headers['Cache-Control'], 'no-store')
        self.assertEqual(result.headers['X-Accel-Buffering'], 'no')
        events = iter(result.response)
        event, status = parse_event(next(events))
        self.assertEqual((event, status['status']), ('status', 'processing'))
        self.assertEqual(parse_event(next(events)), ('delta', {'text': '你好'}))
        self.assertFalse(self.saved_terminal.is_set())
        can_finish.set()
        self.assertEqual(parse_event(next(events)), ('delta', {'text': '！'}))
        event, receipt = parse_event(next(events))
        self.assertEqual((event, receipt['status'], receipt['reply']), ('receipt', 'succeeded', '你好！'))
        self.assertEqual(list(events), [])
        recovered = self.client.get(API + '/turns', query_string={'request_id': self.payload['request_id']},
                                    base_url=ORIGIN)
        self.assertEqual(recovered.json, receipt)
        duplicate = self.open_stream(buffered=True)
        self.assertEqual(parse_event(duplicate.data), ('receipt', receipt))
        self.model.assert_called_once()
        self.payload['message'] += '？'
        conflict = self.open_stream()
        self.assertEqual((conflict.status_code, conflict.json['error']['code']), (409, 'REQUEST_ID_CONFLICT'))

    def test_stop_prevents_platform_action_after_pending_model_response(self):
        can_finish = Event()
        self.addCleanup(can_finish.set)

        def proposal(*args, on_delta, **kwargs):
            on_delta('正在处理')
            if not can_finish.wait(3):
                raise RuntimeError('client did not request stop')
            return {'actions': [{'type': 'create_repository', 'name': 'example'}]}

        self.payload['message'] = '创建私有仓库 example'
        self.model.side_effect = proposal
        result = self.open_stream()
        events = iter(result.response)
        turn_id = parse_event(next(events))[1]['turn_id']
        self.assertEqual(parse_event(next(events))[0], 'delta')
        stopped = self.client.post(f'{API}/turns/{turn_id}/stop', headers=self.headers, base_url=ORIGIN)
        self.assertEqual(stopped.status_code, 202)
        can_finish.set()
        event, receipt = parse_event(next(events))
        self.assertEqual((event, receipt['status']), ('receipt', 'stopped'))
        self.assertEqual(receipt['actions'], [])
        self.gitea.request.assert_not_called()
        self.store.request_stop.assert_called_once_with(USER, turn_id)

    def test_transport_disconnect_preserves_durable_work(self):
        can_finish = Event()
        self.addCleanup(can_finish.set)

        def proposal(*args, on_delta, **kwargs):
            if not can_finish.wait(3):
                raise RuntimeError('client did not disconnect')
            on_delta('完成')
            return {'reply': '完成'}

        self.model.side_effect = proposal
        result = self.open_stream()
        turn_id = parse_event(next(iter(result.response)))[1]['turn_id']
        result.close()
        can_finish.set()
        self.assertTrue(self.saved_terminal.wait(3))
        recovered = self.client.get(f'{API}/turns/{turn_id}', base_url=ORIGIN)
        self.assertEqual(recovered.json['reply'], '完成')

    def test_stop_preserves_in_flight_action_result_and_skips_next_action(self):
        action_started = Event()
        can_finish = Event()
        self.addCleanup(can_finish.set)

        def perform(action):
            action_started.set()
            if not can_finish.wait(3):
                raise RuntimeError('client did not request stop')
            return {'type': action['type'], 'status': 'succeeded', 'summary': '已查询。'}

        self.model.return_value = {'actions': [{'type': 'list_repositories'},
                                               {'type': 'list_branches', 'repository': 'student/test'}]}
        with patch('chat.app.TurnRunner.perform', side_effect=perform) as executor:
            result = self.open_stream()
            events = iter(result.response)
            turn_id = parse_event(next(events))[1]['turn_id']
            self.assertEqual(parse_event(next(events))[1]['status'], 'processing')
            self.assertTrue(action_started.wait(3))
            stopped = self.client.post(f'{API}/turns/{turn_id}/stop', headers=self.headers, base_url=ORIGIN)
            self.assertEqual(stopped.status_code, 202)
            can_finish.set()
            self.assertEqual(parse_event(next(events))[1]['status'], 'succeeded')
            event, receipt = parse_event(next(events))
            self.assertEqual((event, receipt['status']), ('receipt', 'partial'))
            self.assertEqual([item['type'] for item in receipt['actions']], ['list_repositories'])
            executor.assert_called_once_with({'type': 'list_repositories'})

    def test_csrf_failure_stays_json_and_never_claims(self):
        result = self.open_stream(headers={'Origin': ORIGIN})
        self.assertEqual((result.status_code, result.json['error']['code']), (403, 'CSRF_REJECTED'))
        self.store.claim.assert_not_called()
        self.model.assert_not_called()
