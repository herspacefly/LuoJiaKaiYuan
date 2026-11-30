"""HTTP method semantics for the chat workbench routes."""
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
from uuid import uuid4

from cryptography.fernet import Fernet
from flask import g

from chat.app import API, create_app


class ChatHeadTests(TestCase):
    def setUp(self):
        sessions = self.enterContext(TemporaryDirectory())
        self.store = self.enterContext(patch('chat.app.Store')).return_value
        self.store.injected_memories.return_value = []
        self.enterContext(patch('chat.app.identity', side_effect=self._identity))
        self.origin = 'https://platform.example'
        self.client = create_app({
            'TESTING': True,
            'CHAT_PUBLIC_ORIGIN': self.origin,
            'CHAT_GITEA_ORIGIN': self.origin,
            'CHAT_SECRET_KEY': 'test-session-signing-credential-only',
            'CHAT_DATABASE_URL': 'postgresql+psycopg://integration:fixture@127.0.0.1/integration',
            'CHAT_TOKEN_KEY': Fernet.generate_key(),
            'CHAT_MODEL_KEY': Fernet.generate_key(),
            'CHAT_CLIENT_ID': 'test-client',
            'CHAT_CLIENT_SECRET': 'test-client-secret',
            'CHAT_SESSION_DIR': sessions,
            'CHAT_PROVIDERS': '{"fixture":{"label":"Fixture","url":"https://model.example/chat/completions"}}',
        }).test_client()

    @staticmethod
    def _identity():
        g.c03_user = {'login': 'student'}
        return 17, Mock()

    def test_head_model_uses_the_existing_read(self):
        self.store.model.return_value = None
        response = self.client.head(API + '/model', base_url=self.origin)
        self.assertEqual((response.status_code, response.data), (200, b''))
        self.store.model.assert_called_once_with(17)
        self.store.put_model.assert_not_called()
        self.store.delete_model.assert_not_called()

    def test_head_turn_looks_up_request_without_claiming(self):
        request_id = str(uuid4())
        self.store.get_request.return_value = {
            'receipt': {'status': 'succeeded', 'actions': [], 'attachments': []},
        }
        response = self.client.head(API + '/turns', query_string={'request_id': request_id},
                                    base_url=self.origin)
        self.assertEqual((response.status_code, response.data), (200, b''))
        self.store.get_request.assert_called_once_with(17, request_id)
        self.store.claim.assert_not_called()
