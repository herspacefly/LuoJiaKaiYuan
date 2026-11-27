"""Protocol fixtures for model calls, catalogs and credential confinement."""
from ipaddress import ip_address
import json
from unittest import TestCase
from unittest.mock import MagicMock, Mock, patch

from c03.app import BoundaryError
from chat.endpoint import PublicModelTransport, normalize_endpoint
from chat.model import Model, read_providers
from luojia_gitea.client import GiteaError, Response


KEY = 'fixture-account-secret'
PLAN = '{"reply":"完成"}'
USAGE = {'input_tokens': 12, 'output_tokens': 7}


def response(value, status=200):
    return Response(status, {}, json.dumps(value, ensure_ascii=False).encode())


class ProtocolTests(TestCase):
    def setUp(self):
        self.transport = Mock()
        self.pinned = Mock()
        self.model = Model({}, transport=self.transport, custom_transport=self.pinned)

    def propose(self, protocol, endpoint, value, auth='default', **options):
        self.pinned.return_value = response(value)
        usage = Mock()
        config = {'provider': 'custom', 'endpoint': endpoint, 'protocol': protocol, 'auth': auth,
                  'model': 'fixture-model', 'max_output_tokens': 1024, **options}
        self.assertEqual(self.model.propose(config, KEY, [{'role': 'assistant', 'content': '历史'}],
                                            {'message': '请求'}, on_usage=usage), {'reply': '完成'})
        usage.assert_called_once_with(USAGE)
        self.transport.assert_not_called()
        method, url, headers, body, timeout, limit = self.pinned.call_args.args
        self.assertEqual((method, timeout, limit), ('POST', 20, 128 * 1024))
        self.assertNotIn(KEY, url)
        self.assertNotIn(KEY.encode(), body)
        return url, headers, json.loads(body)

    def test_native_responses_request_and_usage(self):
        url, headers, body = self.propose('responses', 'https://api.openai.com', {
            'status': 'completed',
            'output': [{'type': 'reasoning', 'summary': []},
                       {'type': 'message', 'content': [{'type': 'output_text', 'text': PLAN}]}],
            'usage': USAGE,
        }, reasoning_effort='medium')
        self.assertEqual(url, 'https://api.openai.com/v1/responses')
        self.assertEqual(headers['Authorization'], 'Bearer ' + KEY)
        self.assertIn('珞珈开源', body['instructions'])
        self.assertEqual(body['input'][0], {'role': 'assistant', 'content': '历史'})
        self.assertFalse(body['store'])
        self.assertEqual(body['reasoning'], {'effort': 'medium'})
        self.assertEqual(body['max_output_tokens'], 1024)

    def test_native_messages_request_and_usage(self):
        url, headers, body = self.propose('messages', 'https://api.anthropic.com', {
            'content': [{'type': 'thinking', 'thinking': '思考'}, {'type': 'text', 'text': PLAN}],
            'usage': USAGE,
        }, reasoning_effort='medium')
        self.assertEqual(url, 'https://api.anthropic.com/v1/messages')
        self.assertEqual(headers['x-api-key'], KEY)
        self.assertEqual(headers['anthropic-version'], '2023-06-01')
        self.assertNotIn('Authorization', headers)
        self.assertIn('珞珈开源', body['system'])
        self.assertEqual(body['max_tokens'], 1024)
        self.assertNotIn('reasoning', body)
        self.assertNotIn('response_format', body)

    def test_native_gemini_request_and_usage(self):
        url, headers, body = self.propose('gemini', 'https://generativelanguage.googleapis.com/v1beta/models', {
            'candidates': [{'content': {'parts': [{'text': '思考', 'thought': True}, {'text': PLAN}]}}],
            'usageMetadata': {'promptTokenCount': 12, 'candidatesTokenCount': 7},
        }, model='models/gemini-fixture')
        self.assertEqual(url, 'https://generativelanguage.googleapis.com/v1beta/models/gemini-fixture:generateContent')
        self.assertEqual(headers['x-goog-api-key'], KEY)
        self.assertEqual(body['contents'][0], {'role': 'model', 'parts': [{'text': '历史'}]})
        self.assertEqual(body['generationConfig'], {'maxOutputTokens': 1024, 'responseMimeType': 'application/json'})

    def test_chat_completions_uses_selected_credential_mode(self):
        url, headers, body = self.propose('chat_completions', 'https://project.openai.azure.com/openai/v1', {
            'choices': [{'message': {'content': PLAN}}],
            'usage': {'prompt_tokens': 12, 'completion_tokens': 7},
        }, auth='azure_api_key')
        self.assertEqual(url, 'https://project.openai.azure.com/openai/v1/chat/completions')
        self.assertEqual(headers['api-key'], KEY)
        self.assertEqual(body['max_tokens'], 1024)
        self.assertNotIn('Authorization', headers)
        self.assertNotIn('response_format', body)

    def test_missing_usage_counts_a_reply_and_invalid_output_does_not(self):
        config = {'provider': 'custom', 'endpoint': 'https://gateway.example/v1', 'model': 'fixture'}
        usage = Mock()
        self.pinned.return_value = response({'choices': [{'message': {'content': PLAN}}],
                                             'usage': {'prompt_tokens': True, 'completion_tokens': 7}})
        self.assertEqual(self.model.propose(config, KEY, [], {}, on_usage=usage), {'reply': '完成'})
        usage.assert_called_once_with(None)
        self.pinned.return_value = response({'choices': [{'message': {'content': '{"reply":"' + KEY + '"}'}}],
                                             'usage': {'prompt_tokens': 1, 'completion_tokens': 7}})
        with self.assertRaisesRegex(BoundaryError, 'MODEL_INVALID_RESPONSE'):
            self.model.propose(config, KEY, [], {}, on_usage=usage)
        usage.assert_called_once_with(None)

    def test_official_provider_requires_matching_native_endpoint_and_credentials(self):
        config = {'provider': 'custom', 'endpoint': 'https://api.openai.com', 'protocol': 'responses'}
        self.assertEqual(self.model.official_provider(config), 'openai')
        for variant in (
            {'auth': 'azure_api_key'},
            {'endpoint': 'https://api.openai.com/some/other/prefix'},
            {'endpoint': 'https://api.openai.com.example'},
            {'endpoint': 'https://api.openai.com:8443'},
            {'endpoint': 'https://api.openai.com', 'protocol': 'messages'},
        ):
            with self.subTest(variant=variant):
                self.assertIsNone(self.model.official_provider({**config, **variant}))

    def test_custom_catalog_resolves_same_prefix_and_auth_for_every_protocol(self):
        expected = [{'id': 'fixture-model', 'label': '显示名称'}]
        for protocol, path, header, value in (
            ('chat_completions', '/api/v1/chat/completions', ('Authorization', 'Bearer ' + KEY),
             {'data': [{'id': 'fixture-model', 'display_name': '显示名称'}, {'id': KEY}]}),
            ('responses', '/api/v1/responses', ('Authorization', 'Bearer ' + KEY),
             {'data': [{'id': 'fixture-model', 'display_name': '显示名称'}]}),
            ('messages', '/api/v1/messages', ('x-api-key', KEY),
             {'data': [{'id': 'fixture-model', 'display_name': '显示名称'}, {'id': 'fixture-model'}]}),
            ('gemini', '/api/v1/models', ('x-goog-api-key', KEY),
             {'models': [
                 {'name': 'models/fixture-model', 'displayName': '显示名称',
                  'supportedGenerationMethods': ['generateContent']},
                 {'name': 'models/embedding', 'supportedGenerationMethods': ['embedContent']},
             ]}),
        ):
            with self.subTest(protocol=protocol):
                self.pinned.return_value = response(value)
                config = {'provider': 'custom', 'endpoint': 'https://gateway.example' + path, 'protocol': protocol}
                self.assertEqual(self.model.discover(config, KEY), expected)
                method, url, headers, body, timeout, limit = self.pinned.call_args.args
                self.assertEqual((method, url, body, timeout, limit),
                                 ('GET', 'https://gateway.example/api/v1/models', None, 12, 512 * 1024))
                self.assertEqual(headers[header[0]], header[1])
                self.assertNotIn(KEY, url)
        self.transport.assert_not_called()

    def test_catalog_errors_do_not_echo_upstream_text(self):
        config = {'provider': 'custom', 'endpoint': 'https://gateway.example/api/v1', 'protocol': 'responses'}
        for status, code in ((401, 'MODEL_KEY_REJECTED'), (404, 'MODEL_DISCOVERY_UNAVAILABLE'),
                             (429, 'MODEL_RATE_LIMITED'), (302, 'MODEL_ENDPOINT_REDIRECT'),
                             (200, 'MODEL_DISCOVERY_INVALID')):
            with self.subTest(status=status):
                self.pinned.return_value = response({'text': KEY}, status)
                with self.assertRaisesRegex(BoundaryError, code):
                    self.model.discover(config, KEY)

    def test_model_catalog_exposes_only_valid_optional_context_limits(self):
        for protocol, key, collection, valid, bad in (
            ('chat_completions', 'context_length', 'data', {'id': 'large'}, {'id': 'invalid'}),
            ('gemini', 'inputTokenLimit', 'models',
             {'name': 'models/large', 'supportedGenerationMethods': ['generateContent']},
             {'name': 'models/invalid', 'supportedGenerationMethods': ['generateContent']}),
        ):
            with self.subTest(protocol=protocol):
                self.pinned.return_value = response({collection: [{**valid, key: 32768}, {**bad, key: True}]})
                config = {'provider': 'custom', 'endpoint': 'https://gateway.example/v1', 'protocol': protocol}
                self.assertEqual(self.model.discover(config, KEY), [
                    {'id': 'large', 'label': 'large', 'context_window_tokens': 32768},
                    {'id': 'invalid', 'label': 'invalid'},
                ])

    def test_operator_provider_presets_remain_compatible(self):
        payload = {'fixture': {'url': 'https://localhost:9443/v1/chat/completions', 'label': 'Fixture'},
                   'native': {'url': 'https://api.anthropic.com', 'label': 'Native', 'protocol': 'messages'}}
        self.assertEqual(read_providers(json.dumps(payload)), payload)
        self.assertEqual(read_providers(None), {})
        for options in ({'auth': 'azure_api_key'}, {'protocol': 'gemini'}):
            invalid = {'native': {**payload['native'], 'url': 'https://api.anthropic.com/v1/messages', **options}}
            with self.subTest(options=options), self.assertRaises(ValueError):
                read_providers(json.dumps(invalid))


class ProtocolEndpointTests(TestCase):
    def test_normalization_requires_matching_protocol_and_safe_gemini_base(self):
        self.assertEqual(normalize_endpoint('https://api.anthropic.com', protocol='messages'),
                         'https://api.anthropic.com/v1/messages')
        with self.assertRaises(ValueError):
            normalize_endpoint('https://api.anthropic.com/v1/messages', protocol='responses')
        with self.assertRaises(ValueError):
            normalize_endpoint('https://generativelanguage.googleapis.com/v1beta/models/model:generateContent',
                               protocol='gemini')

    def test_public_transport_accepts_only_bodyless_catalog_get(self):
        transport = PublicModelTransport()
        connection, upstream = MagicMock(), Mock(status=200, length=2)
        upstream.read.return_value = b'{}'
        upstream.getheaders.return_value = []
        connection.getresponse.return_value.__enter__.return_value = upstream
        with patch('chat.endpoint._resolve', return_value=(ip_address('93.184.215.14'),)), \
                patch('chat.endpoint._PinnedHTTPSConnection', return_value=connection), \
                patch('chat.endpoint.Timer'):
            for path, body in (('/v1/status', None), ('/v1/models', b'{}')):
                with self.subTest(path=path, body=body), self.assertRaisesRegex(GiteaError, 'MODEL_INVALID_REQUEST'):
                    transport('GET', 'https://gateway.example' + path, {}, body, 5, 256)
            connection.connect.assert_not_called()
            transport('GET', 'https://gateway.example/v1/models', {'x-api-key': KEY}, None, 5, 256)
            self.assertEqual(connection.request.call_args.args, ('GET', '/v1/models'))
            self.assertIsNone(connection.request.call_args.kwargs['body'])

    def test_pinned_stream_only_allows_the_internal_gemini_query(self):
        transport = PublicModelTransport()
        connection, upstream = MagicMock(), Mock(status=200)
        connection.getresponse.return_value.__enter__.return_value = upstream
        base = 'https://gateway.example/v1beta/models/fixture:streamGenerateContent'
        with patch('chat.endpoint._resolve', return_value=(ip_address('93.184.215.14'),)), \
                patch('chat.endpoint._PinnedHTTPSConnection', return_value=connection), \
                patch('chat.endpoint.Timer'):
            for url in (base, base + '?alt=sse&api_key=unexpected', base + '?key=unexpected',
                        'https://gateway.example/v1/chat/completions?alt=sse'):
                with self.subTest(url=url), self.assertRaisesRegex(GiteaError, 'MODEL_INVALID_REQUEST'):
                    with transport.stream(url, {}, b'{}', 5):
                        self.fail('Invalid query reached the model')
            connection.connect.assert_not_called()
            with transport.stream(base + '?alt=sse', {'x-goog-api-key': KEY}, b'{}', 5) as response:
                self.assertIs(response, upstream)
            self.assertEqual(connection.request.call_args.args,
                             ('POST', '/v1beta/models/fixture:streamGenerateContent?alt=sse'))
            connection.close.assert_called_once()
