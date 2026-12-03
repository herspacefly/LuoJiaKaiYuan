"""Contract and boundary tests for account-configured model providers."""
import ipaddress
import json
import secrets
import socket
import ssl
from tempfile import TemporaryDirectory
from time import monotonic
from unittest import TestCase
from unittest.mock import MagicMock, Mock, patch

from cryptography.fernet import Fernet, InvalidToken
from flask import g

from chat.app import API, create_app, search_key_cipher
from chat.endpoint import PublicModelTransport, _PinnedHTTPSConnection, normalize_endpoint
from chat.store import PRESERVE_SEARCH_KEY
from luojia_gitea.client import GiteaError


class EndpointTests(TestCase):
    def test_accepts_base_or_full_openai_compatible_paths(self):
        cases = {
            'HTTPS://OpenRouter.AI:443/api/v1/': 'https://openrouter.ai/api/v1/chat/completions',
            'https://gateway.example/v1/chat/completions': 'https://gateway.example/v1/chat/completions',
            'https://训练.example/v1': 'https://xn--sn0al8x.example/v1/chat/completions',
            'https://[2606:4700:4700::1111]/v1': 'https://[2606:4700:4700::1111]/v1/chat/completions',
        }
        for original, expected in cases.items():
            with self.subTest(original=original):
                self.assertEqual(normalize_endpoint(original), expected)

    def test_rejects_local_addresses_ports_and_ambiguous_url_parts(self):
        for original in (
            'http://gateway.example', 'https://gateway.example:8443', 'https://gateway.example:',
            'https://localhost/v1', 'https://service.local/v1', 'https://127.0.0.1/v1',
            'https://169.254.169.254/v1', 'https://100.100.100.200/v1', 'https://10.2.3.4/v1',
            'https://224.1.2.3/v1', 'https://[::ffff:8.8.8.8]/v1', 'https://[64:ff9b::808:808]/v1',
            'https://[2002:0808:0808::]/v1', 'https://[2606:4700:4700::1111]extra/v1',
            'https://credential@gateway.example/v1', 'https://gateway.example/v1?key=secret',
            'https://gateway.example/v1#section', 'https://gateway.example/a/../v1',
            'https://gateway.example/v1/%2f', 'https://gateway.example//v1',
        ):
            with self.subTest(original=original), self.assertRaises(ValueError):
                normalize_endpoint(original)
        with self.assertRaises(ValueError):
            normalize_endpoint('https://Platform.Example./v1', blocked_hosts=('platform.example',))

    @staticmethod
    def _invoke(transport):
        return transport('POST', 'https://model.example/v1/chat/completions',
                         {'Authorization': 'Bearer fixture-request-key'}, b'{}', 10, 256)

    def test_validates_every_dns_answer_and_blocks_platform_address_aliases(self):
        public = ipaddress.ip_address('93.184.215.14')
        private = ipaddress.ip_address('127.0.0.1')
        transport = PublicModelTransport(blocked_hosts=('platform.example',))
        with patch('chat.endpoint._resolve', return_value=(public, private)), \
                patch('chat.endpoint._PinnedHTTPSConnection') as connection:
            with self.assertRaisesRegex(GiteaError, 'MODEL_ENDPOINT_REJECTED'):
                self._invoke(transport)
            connection.assert_not_called()
        with patch('chat.endpoint._resolve', return_value=(public,)), \
                patch('chat.endpoint._PinnedHTTPSConnection') as connection:
            with self.assertRaisesRegex(GiteaError, 'MODEL_ENDPOINT_REJECTED'):
                self._invoke(transport)
            connection.assert_not_called()

    def test_connection_targets_numeric_ip_with_original_verified_tls_hostname(self):
        address = ipaddress.ip_address('93.184.215.14')
        raw_socket, tls_context = Mock(), Mock()
        with patch('chat.endpoint.socket.socket', return_value=raw_socket) as socket_type:
            connection = _PinnedHTTPSConnection('gateway.example', address, monotonic() + 5, tls_context)
            connection.connect()
        socket_type.assert_called_once_with(socket.AF_INET, socket.SOCK_STREAM)
        raw_socket.connect.assert_called_once_with((str(address), 443))
        tls_context.wrap_socket.assert_called_once_with(raw_socket, server_hostname='gateway.example')
        self.assertTrue(PublicModelTransport()._context.check_hostname)
        self.assertEqual(PublicModelTransport()._context.verify_mode, ssl.CERT_REQUIRED)

    def test_reads_only_bounded_response_and_rejects_redirect(self):
        transport = PublicModelTransport()
        address = ipaddress.ip_address('93.184.215.14')
        connection, response = MagicMock(), Mock()
        connection.getresponse.return_value.__enter__.return_value = response
        response.status, response.length = 302, 0
        response.read.return_value = b'{}'
        with patch('chat.endpoint._resolve', return_value=(address,)), \
                patch('chat.endpoint._PinnedHTTPSConnection', return_value=connection), \
                patch('chat.endpoint.Timer'):
            with self.assertRaisesRegex(GiteaError, 'MODEL_ENDPOINT_REDIRECT'):
                self._invoke(transport)
            response.read.assert_not_called()
            response.status, response.length = 200, 512
            with self.assertRaisesRegex(GiteaError, 'RESPONSE_TOO_LARGE'):
                self._invoke(transport)
            response.read.assert_not_called()
            response.length = None
            response.getheaders.return_value = [('Content-Type', 'application/json')]
            self.assertEqual(self._invoke(transport).body, b'{}')
            response.read.assert_called_once_with(257)
            self.assertEqual(connection.request.call_args.args, ('POST', '/v1/chat/completions'))


class ModelSettingsTests(TestCase):
    def setUp(self):
        sessions = self.enterContext(TemporaryDirectory())
        self.store = self.enterContext(patch('chat.app.Store')).return_value
        self.store.injected_memories.return_value = []
        self.store.model.return_value = None
        self.enterContext(patch('chat.app.identity', side_effect=self._identity))
        self.enterContext(patch('c03.app.identity', side_effect=self._identity))
        self.origin = 'https://platform.example'
        self.model_key = Fernet.generate_key()
        self.client = create_app({
            'TESTING': True,
            'CHAT_PUBLIC_ORIGIN': self.origin,
            'CHAT_GITEA_ORIGIN': self.origin,
            'CHAT_SECRET_KEY': secrets.token_hex(32),
            'CHAT_DATABASE_URL': 'postgresql+psycopg://integration:fixture@127.0.0.1/integration',
            'CHAT_TOKEN_KEY': Fernet.generate_key(),
            'CHAT_MODEL_KEY': self.model_key,
            'CHAT_CLIENT_ID': 'fixture-client',
            'CHAT_CLIENT_SECRET': 'fixture-client-secret',
            'CHAT_SESSION_DIR': sessions,
            'CHAT_PROVIDERS': '{"deepseek":{"label":"DeepSeek","url":"https://api.deepseek.com/chat/completions"}}',
        }).test_client()
        self.csrf = 'fixture-session-csrf'
        with self.client.session_transaction(base_url=self.origin) as session:
            session['csrf'] = self.csrf

    @staticmethod
    def _identity():
        g.c03_user = {'login': 'student'}
        return 17, Mock()

    def _put(self, payload):
        return self.client.put(API + '/model', json=payload, base_url=self.origin,
                               headers={'Origin': self.origin, 'X-CSRF-Token': self.csrf})

    def test_custom_provider_settings_use_separately_encrypted_secrets(self):
        payload = {'provider': 'custom', 'model': 'test-model', 'api_key': 'fixture-model-key',
                   'search_api_key': 'fixture-search-key', 'endpoint': 'https://gateway.example/v1'}
        normalized = 'https://gateway.example/v1/chat/completions'
        self.store.put_model.return_value = {'provider': 'custom', 'model': 'test-model',
                                             'endpoint': normalized, 'has_search_key': True}
        with patch('chat.endpoint.socket.getaddrinfo') as lookup:
            response = self._put(payload)
            lookup.assert_not_called()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['model']['endpoint'], normalized)
        self.assertTrue(response.json['model']['has_key'])
        self.assertTrue(response.json['model']['has_search_key'])
        self.assertEqual(response.json['model']['search_provider'], 'deepseek')
        saved = self.store.put_model.call_args
        self.assertEqual(saved.args[:3], (17, 'custom', 'test-model'))
        self.assertEqual(saved.kwargs['endpoint'], normalized)
        model_cipher = Fernet(self.model_key)
        search_cipher = search_key_cipher(self.model_key)
        self.assertEqual(model_cipher.decrypt(saved.args[3]).decode(), payload['api_key'])
        search_ciphertext = saved.kwargs['search_ciphertext']
        self.assertEqual(search_cipher.decrypt(search_ciphertext).decode(), payload['search_api_key'])
        with self.assertRaises(InvalidToken):
            model_cipher.decrypt(search_ciphertext)
        self.store.model.return_value = {'provider': 'custom', 'model': 'test-model', 'endpoint': normalized,
                                         'ciphertext': saved.args[3], 'search_ciphertext': search_ciphertext}
        fetched = self.client.get(API + '/model', base_url=self.origin).json
        self.assertEqual(fetched['model'], response.json['model'])
        self.assertIn('custom', {item['id'] for item in fetched['providers']})
        for key in ('api_key', 'search_api_key'):
            self.assertNotIn(payload[key], json.dumps(fetched))

    def test_search_key_can_be_preserved_or_cleared_without_echo(self):
        payload = {'provider': 'deepseek', 'model': 'test-model', 'api_key': 'fixture-model-key'}
        self.store.put_model.return_value = {'provider': 'deepseek', 'model': 'test-model',
                                             'endpoint': None, 'has_search_key': False}
        response = self._put(payload)
        self.assertEqual(response.status_code, 200)
        self.assertIs(self.store.put_model.call_args.kwargs['search_ciphertext'], PRESERVE_SEARCH_KEY)
        response = self._put({**payload, 'search_api_key': ''})
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(self.store.put_model.call_args.kwargs['search_ciphertext'])

    def test_rejects_platform_or_embedded_credentials_before_saving(self):
        payload = {'provider': 'custom', 'model': 'test-model', 'api_key': 'fixture-model-key'}
        for endpoint in ('https://platform.example/v1', 'https://fixture-model-key@gateway.example',
                         'https://gateway.example/fixture-model-key'):
            with self.subTest(endpoint=endpoint):
                response = self._put({**payload, 'endpoint': endpoint})
                self.assertEqual(response.status_code, 400)
                self.assertNotIn(payload['api_key'], json.dumps(response.json))
        self.store.put_model.assert_not_called()
