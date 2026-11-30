"""免费搜索：来源解析、URL 去重、配额与路由错误码。"""
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from cryptography.fernet import Fernet
from flask import g

from chat import keyless
from chat.app import API, create_app

ORIGIN = 'https://platform.example'
USER = 29
CSRF = 'fixture-csrf'


class KeylessSearchTests(TestCase):
    def test_duckduckgo_topics_are_flattened_and_deduplicated(self):
        payload = {
            'Heading': '向量数据库',
            'AbstractText': '向量数据库用于相似度检索。',
            'AbstractURL': 'https://example.org/vector',
            'RelatedTopics': [
                {'Text': 'milvus', 'FirstURL': 'https://example.org/milvus'},
                {'Topics': [{'Text': 'q', 'FirstURL': 'https://example.org/vector'}]},
            ],
        }
        with patch.object(keyless, 'fetch_json', return_value=payload) as fetch:
            found = keyless.duckduckgo('向量数据库', 5)
        self.assertEqual(fetch.call_count, 1)
        urls = [item['url'] for item in found]
        self.assertEqual(urls, ['https://example.org/vector', 'https://example.org/milvus'])
        self.assertEqual(found[0]['source'], 'DuckDuckGo')

    def test_wikipedia_builds_stable_urls_and_strips_markup(self):
        payload = {'query': {'search': [{'pageid': 42, 'title': '向量数据库',
                                        'snippet': '一种 <span class="x">数据库</span>'}]}}
        with patch.object(keyless, 'fetch_json', return_value=payload):
            found = keyless.wikipedia('向量数据库', 3)
        self.assertEqual(found[0]['url'], 'https://zh.wikipedia.org/?curid=42')
        self.assertEqual(found[0]['snippet'], '一种 数据库')

    def test_search_merges_sources_and_keeps_order(self):
        def fake(url):
            if 'duckduckgo' in url:
                return {'Heading': 'A', 'AbstractText': 'a', 'AbstractURL': 'https://a.example/1'}
            return {'query': {'search': [{'pageid': 1, 'title': 'B', 'snippet': 'b'}]}}
        with patch.object(keyless, 'fetch_json', side_effect=fake):
            result = keyless.search('向量', 6)
        self.assertEqual([item['url'] for item in result['results']],
                         ['https://a.example/1', 'https://zh.wikipedia.org/?curid=1'])
        self.assertEqual(result['providers'], ['duckduckgo', 'wikipedia'])

    def test_query_validation(self):
        for value in ('', '   ', 'x' * 201, None, 5):
            with self.assertRaises(keyless.KeylessError) as caught:
                keyless.query_value(value)
            self.assertEqual(caught.exception.code, 'SEARCH_INVALID_QUERY')

    def test_non_allowlisted_host_is_refused(self):
        with self.assertRaises(keyless.KeylessError):
            keyless.fetch_json('https://evil.example/api')


class SearchRouteTests(TestCase):
    def setUp(self):
        sessions = self.enterContext(TemporaryDirectory())
        self.store = self.enterContext(patch('chat.app.Store')).return_value
        self.store.injected_memories.return_value = []
        self.enterContext(patch('chat.app.identity', side_effect=self.identity))
        self.enterContext(patch('c03.app.identity', side_effect=self.identity))
        self.client = create_app({
            'TESTING': True, 'CHAT_PUBLIC_ORIGIN': ORIGIN, 'CHAT_GITEA_ORIGIN': ORIGIN,
            'CHAT_SECRET_KEY': 'test-session-signing-credential-only',
            'CHAT_DATABASE_URL': 'postgresql+psycopg://integration:fixture@127.0.0.1/integration',
            'CHAT_TOKEN_KEY': Fernet.generate_key(), 'CHAT_MODEL_KEY': Fernet.generate_key(),
            'CHAT_CLIENT_ID': 'fixture-client', 'CHAT_CLIENT_SECRET': 'fixture-client-secret',
            'CHAT_SESSION_DIR': sessions,
        }).test_client()
        with self.client.session_transaction(base_url=ORIGIN) as session:
            session['csrf'] = CSRF

    def identity(self):
        g.c03_user = {'login': 'student'}
        return USER, Mock()

    def test_search_returns_results_and_charges_quota(self):
        self.store.charge_search.return_value = True
        with patch('chat.app.keyless.search', return_value={'query': '向量', 'results': [], 'providers': [], 'note': 'n'}):
            response = self.client.get(API + '/search?q=向量', base_url=ORIGIN)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()['provider'], 'free')
        self.store.charge_search.assert_called_once_with(USER, 60)

    def test_search_rejects_bad_query_before_charging(self):
        response = self.client.get(API + '/search?q=', base_url=ORIGIN)
        self.assertEqual(response.status_code, 400)
        self.store.charge_search.assert_not_called()

    def test_search_stops_at_daily_quota(self):
        self.store.charge_search.return_value = False
        response = self.client.get(API + '/search?q=向量', base_url=ORIGIN)
        self.assertEqual(response.status_code, 429)
