"""Protocol fixtures for provider search and vendor-mediated page reading."""
import json
import unittest
from urllib.parse import parse_qs, urlsplit
from unittest.mock import Mock

from c03.app import BoundaryError
from chat.search import SEARCH_DEFAULT_MODELS, SEARCH_PROVIDERS, SearchHub
from chat.webtools import MAX_RESPONSE_BYTES, MAX_WEB_CONTENT
from luojia_gitea.client import GiteaError, Response

KEY = 'fixture-provider-search-key'
SOURCE = {'title': '文档', 'url': 'https://example.com/guide'}


def response(payload, status=200):
    return Response(status, {'content-type': 'application/json; charset=utf-8'}, json.dumps(payload).encode())


def claude_content(result):
    return {'content': [
        {'type': 'server_tool_use', 'id': 'srvtoolu_test', 'name': 'web_search', 'input': {'query': '官网'}},
        {'type': 'web_search_tool_result', 'tool_use_id': 'srvtoolu_test', 'content': result},
        {'type': 'text', 'text': '来自公开文档。', 'citations': [
            {'type': 'web_search_result_location', 'cited_text': '有限的引文', **SOURCE},
        ]},
    ]}


class SearchHubTests(unittest.TestCase):
    def test_openai_native_search_uses_only_query_and_has_traceable_sources(self):
        transport = Mock(return_value=response({'output': [
            {'type': 'web_search_call', 'status': 'completed', 'action': {'type': 'search', 'sources': [
                {'type': 'url', **SOURCE}, {'type': 'url', 'url': 'https://example.org/'},
                {'type': 'url', 'url': 'https://repo.example.net/'},
                {'type': 'url', 'url': 'http://127.0.0.1/'},
            ]}},
            {'type': 'message', 'content': [{'type': 'output_text', 'text': '搜索答复', 'annotations': [
                {'type': 'url_citation', **SOURCE, 'url': 'https://Example.com/guide#section'},
            ]}]},
        ]}))
        backend = SearchHub(transport, blocked_hosts=('repo.example.net',)).backend('openai', 'gpt-5.4-mini')
        result = backend.search(KEY, ' 查询官方文档 ')
        method, endpoint, headers, body, timeout, limit = transport.call_args.args
        payload = json.loads(body)
        self.assertEqual((method, endpoint, timeout, limit), ('POST', 'https://api.openai.com/v1/responses',
                                                           15, MAX_RESPONSE_BYTES))
        self.assertEqual(headers['Authorization'], 'Bearer ' + KEY)
        self.assertEqual(payload['model'], 'gpt-5.4-mini')
        self.assertEqual(payload['input'], '查询官方文档')
        self.assertIs(payload['store'], False)
        self.assertEqual(payload['tool_choice']['type'], 'web_search')
        self.assertEqual(payload['max_tool_calls'], 1)
        self.assertNotIn(KEY, str(payload))
        self.assertEqual(result['status'], 'succeeded')
        self.assertEqual(result['content'], '搜索答复')
        self.assertEqual([row['url'] for row in result['sources']], [SOURCE['url'], 'https://example.org/'])
        self.assertFalse(backend.can_fetch)
        with self.assertRaisesRegex(BoundaryError, '^WEB_FETCH_UNAVAILABLE$'):
            backend.fetch(KEY, SOURCE['url'])
        transport.assert_called_once()

    def test_anthropic_native_uses_versioned_tool_and_filters_errors(self):
        transport = Mock(return_value=response(claude_content([{'type': 'web_search_result', **SOURCE}])))
        backend = SearchHub(transport).backend('anthropic')
        result = backend.search(KEY, '官网')
        method, endpoint, headers, body, *_ = transport.call_args.args
        payload = json.loads(body)
        self.assertEqual((method, endpoint), ('POST', 'https://api.anthropic.com/v1/messages'))
        self.assertEqual(headers['x-api-key'], KEY)
        self.assertEqual(headers['anthropic-version'], '2023-06-01')
        self.assertEqual(payload['model'], SEARCH_DEFAULT_MODELS['anthropic'])
        self.assertEqual(payload['messages'], [{'role': 'user', 'content': '官网'}])
        self.assertEqual(payload['tools'], [{'type': 'web_search_20250305', 'name': 'web_search', 'max_uses': 1}])
        self.assertEqual(result['sources'], [{**SOURCE, 'snippet': '有限的引文', 'excerpt': ''}])
        transport.return_value = response(claude_content({'type': 'web_search_tool_result_error',
                                                           'error_code': 'too_many_requests'}))
        with self.assertRaisesRegex(BoundaryError, '^WEB_RATE_LIMITED$'):
            backend.search(KEY, '官网')

    def test_native_text_without_confirmed_tool_call_is_not_search_success(self):
        payloads = {
            'openai': {'output': [{'type': 'message', 'content': [{'type': 'output_text', 'text': '未搜索'}]}]},
            'anthropic': {'content': [claude_content([])['content'][2]]},
        }
        for provider, payload in payloads.items():
            with self.subTest(provider=provider), self.assertRaisesRegex(BoundaryError, '^WEB_UNAVAILABLE$'):
                SearchHub(Mock(return_value=response(payload))).backend(provider).search(KEY, '官网')

    def test_standalone_search_uses_documented_endpoints_credentials_and_source_fields(self):
        providers = (
            ('deepseek', 'https://api.deepseek.com/v1/tools/search', 'Authorization', True,
             {'results': [{**SOURCE, 'snippet': '内容', 'summary': '摘要'}]}),
            ('brave', 'https://api.search.brave.com/res/v1/web/search', 'X-Subscription-Token', False,
             {'web': {'results': [{**SOURCE, 'description': '内容'}]}}),
            ('tavily', 'https://api.tavily.com/search', 'Authorization', True,
             {'results': [{**SOURCE, 'content': '内容'}]}),
            ('exa', 'https://api.exa.ai/search', 'x-api-key', True,
             {'results': [{**SOURCE, 'highlights': ['内容']}]}),
            ('firecrawl', 'https://api.firecrawl.dev/v2/search', 'Authorization', True,
             {'success': True, 'data': {'web': [{**SOURCE, 'description': '内容'}]}}),
            ('parallel', 'https://api.parallel.ai/v1/search', 'x-api-key', True,
             {'results': [{**SOURCE, 'excerpts': ['内容']}]}),
            ('perplexity', 'https://api.perplexity.ai/search', 'Authorization', False,
             {'results': [{**SOURCE, 'snippet': '内容'}]}),
        )
        self.assertEqual(set(SEARCH_PROVIDERS), {'openai', 'anthropic', *(row[0] for row in providers)})
        for provider, endpoint, auth_header, can_fetch, reply in providers:
            with self.subTest(provider=provider):
                transport = Mock(return_value=response(reply))
                backend = SearchHub(transport).backend(provider)
                result = backend.search(KEY, '查询 资料')
                method, url, headers, body, *_ = transport.call_args.args
                self.assertEqual(url.split('?')[0], endpoint)
                self.assertEqual(headers[auth_header], 'Bearer ' + KEY if auth_header == 'Authorization' else KEY)
                self.assertEqual(backend.can_fetch, can_fetch)
                self.assertEqual(result['sources'][0]['snippet'], '内容')
                self.assertNotIn(KEY, str(result))
                if provider == 'brave':
                    self.assertEqual((method, body), ('GET', None))
                    self.assertEqual(parse_qs(urlsplit(url).query)['q'], ['查询 资料'])
                else:
                    self.assertEqual(method, 'POST')
                    payload = json.loads(body)
                    self.assertEqual(payload.get('query', '查询 资料'), '查询 资料')
                    self.assertNotIn(KEY, str(payload))
                    if provider == 'parallel':
                        self.assertEqual(payload, {'search_queries': ['查询 资料'], 'advanced_settings': {'max_results': 5}})

    def test_fetch_uses_vendor_and_only_returns_bounded_content(self):
        long = '# 文档\n\n' + '内容' * MAX_WEB_CONTENT
        providers = (
            ('tavily', 'https://api.tavily.com/extract', {'urls': [SOURCE['url']], 'extract_depth': 'basic'},
             {'results': [{**SOURCE, 'raw_content': long}]}),
            ('exa', 'https://api.exa.ai/contents', {'urls': [SOURCE['url']], 'text': True},
             {'results': [{**SOURCE, 'text': long}]}),
            ('firecrawl', 'https://api.firecrawl.dev/v2/scrape',
             {'url': SOURCE['url'], 'formats': ['markdown'], 'onlyMainContent': True, 'timeout': 7000},
             {'success': True, 'data': {'markdown': long, 'metadata': {'sourceURL': SOURCE['url'], 'title': '文档'}}}),
            ('parallel', 'https://api.parallel.ai/v1/extract',
             {'urls': [SOURCE['url']], 'advanced_settings': {'full_content': True}},
             {'results': [{**SOURCE, 'full_content': long}]}),
        )
        for provider, expected_endpoint, payload, reply in providers:
            with self.subTest(provider=provider):
                transport = Mock(return_value=response(reply))
                result = SearchHub(transport).backend(provider).fetch(KEY, SOURCE['url'] + '#section')
                method, endpoint, _, body, *_ = transport.call_args.args
                self.assertEqual((method, endpoint, json.loads(body)), ('POST', expected_endpoint, payload))
                self.assertEqual(result['sources'], [SOURCE])
                self.assertEqual(result['content'], long[:MAX_WEB_CONTENT])
                self.assertTrue(result['truncated'])

    def test_input_rejections_and_sanitized_provider_errors(self):
        transport = Mock()
        hub = SearchHub(transport, blocked_hosts=('repo.example.com',))
        with self.assertRaisesRegex(BoundaryError, '^WEB_PROVIDER_UNSUPPORTED$'):
            hub.backend('https://example.com')
        with self.assertRaisesRegex(BoundaryError, '^WEB_INVALID_MODEL$'):
            hub.backend('openai', 'https://example.com')
        backend = hub.backend('tavily')
        with self.assertRaisesRegex(BoundaryError, '^WEB_INVALID_URL$'):
            backend.fetch(KEY, 'https://repo.example.com/')
        with self.assertRaisesRegex(BoundaryError, '^WEB_INVALID_QUERY$'):
            backend.search(KEY, KEY.replace('-', '%2D'))
        with self.assertRaisesRegex(BoundaryError, '^WEB_KEY_REQUIRED$'):
            backend.search('invalid\r\ncredential', 'query')
        transport.assert_not_called()
        transport.return_value = response({'error': KEY}, 429)
        with self.assertRaisesRegex(BoundaryError, '^WEB_RATE_LIMITED$'):
            backend.search(KEY, 'query')
        transport.return_value = response({'results': [{**SOURCE, 'url': 'https://example.org/' + KEY.replace('-', '%2D')}]})
        with self.assertRaisesRegex(BoundaryError, '^WEB_INVALID_RESPONSE$'):
            backend.search(KEY, 'query')
        transport.return_value = response({'results': [{'url': 'http://127.0.0.1/', 'raw_content': 'text'}]})
        with self.assertRaisesRegex(BoundaryError, '^WEB_FETCH_DENIED$'):
            backend.fetch(KEY, SOURCE['url'])
        transport.side_effect = GiteaError('UPSTREAM_TIMEOUT')
        with self.assertRaisesRegex(BoundaryError, '^WEB_TIMEOUT$'):
            backend.search(KEY, 'query')
