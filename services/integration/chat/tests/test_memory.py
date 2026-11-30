"""长期记忆：HTTP 校验、账号隔离与「随每轮请求注入」的 payload 形状。"""
import json
from datetime import datetime, timezone
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
from uuid import uuid4

from cryptography.fernet import Fernet
from flask import g

from chat.app import API, create_app

ORIGIN = 'https://platform.example'
USER = 23
CSRF = 'fixture-csrf'


def row(content='喜欢简洁的中文回答', kind='preference', pinned=False):
    now = datetime(2026, 11, 30, 8, 0, tzinfo=timezone.utc)
    return {'id': uuid4(), 'kind': kind, 'content': content, 'pinned': pinned,
            'created_at': now, 'updated_at': now}


class MemoryTests(TestCase):
    def setUp(self):
        sessions = self.enterContext(TemporaryDirectory())
        self.store = self.enterContext(patch('chat.app.Store')).return_value
        self.store.injected_memories.return_value = []
        self.model = self.enterContext(patch('chat.app.Model.propose'))
        self.enterContext(patch('chat.app.identity', side_effect=self.identity))
        self.enterContext(patch('c03.app.identity', side_effect=self.identity))
        self.store.save_turn.side_effect = lambda user, receipt, pending: (receipt, pending)
        self.store.claim.return_value = ({'version': 1, 'turn_id': str(uuid4()), 'status': 'processing',
                                          'summary': '', 'actions': [], 'tools': [], 'next_step': None}, True)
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

    def identity(self):
        g.c03_user = {'login': 'student'}
        return USER, Mock()

    def test_list_reports_limits_and_injection_budget(self):
        self.store.list_memories.return_value = [row()]
        self.store.injected_memories.return_value = [{'kind': 'preference', 'content': '喜欢简洁的中文回答'}]
        response = self.client.get(API + '/memory', base_url=ORIGIN)
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(len(body['entries']), 1)
        self.assertEqual(body['entries'][0]['kind'], 'preference')
        self.assertEqual(body['limits']['content'], 500)
        self.assertEqual(body['injection']['entries'], 1)

    def test_create_rejects_blank_and_overlong_content(self):
        for payload in ({'content': '   '}, {'content': 'x' * 501}, {'content': 3}, {'content': 'ok', 'kind': 'meta'}):
            response = self.client.post(API + '/memory', json=payload, headers=self.headers, base_url=ORIGIN)
            self.assertEqual(response.status_code, 400, payload)
        self.store.add_memory.assert_not_called()

    def test_create_returns_entry_and_bounds_account(self):
        self.store.count_memories.return_value = 0
        self.store.add_memory.return_value = row()
        response = self.client.post(API + '/memory', json={'content': ' 喜欢简洁的中文回答 '},
                                    headers=self.headers, base_url=ORIGIN)
        self.assertEqual(response.status_code, 201)
        self.store.add_memory.assert_called_once_with(USER, 'fact', '喜欢简洁的中文回答', False)
        self.store.count_memories.return_value = 100
        full = self.client.post(API + '/memory', json={'content': '再来一条'}, headers=self.headers, base_url=ORIGIN)
        self.assertEqual(full.status_code, 409)

    def test_update_and_delete_scope_to_current_account(self):
        memory_id = str(uuid4())
        self.store.update_memory.return_value = None
        missing = self.client.patch(API + '/memory/' + memory_id, json={'pinned': True},
                                    headers=self.headers, base_url=ORIGIN)
        self.assertEqual(missing.status_code, 404)
        self.store.delete_memory.return_value = False
        gone = self.client.delete(API + '/memory/' + memory_id, headers=self.headers, base_url=ORIGIN)
        self.assertEqual(gone.status_code, 404)
        self.store.delete_memory.assert_called_once_with(USER, memory_id)

    def test_mutations_require_csrf(self):
        response = self.client.post(API + '/memory', json={'content': '缺令牌'},
                                    headers={'Origin': ORIGIN}, base_url=ORIGIN)
        self.assertEqual(response.status_code, 403)

    def test_memories_are_injected_into_the_turn_payload(self):
        self.store.injected_memories.return_value = [{'kind': 'preference', 'content': '喜欢简洁的中文回答'}]
        self.model.return_value = {'reply': '好的。'}
        self.store.attachments.return_value = []
        response = self.client.post(API + '/turns', json={'request_id': str(uuid4()), 'message': '你好',
                                                          'attachment_ids': []},
                                    headers=self.headers, base_url=ORIGIN)
        self.assertIn(response.status_code, (200, 202), response.get_json())
        payload = self.model.call_args.args[3]
        self.assertEqual(payload['memories'], [{'kind': 'preference', 'content': '喜欢简洁的中文回答'}])
