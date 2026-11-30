"""Protocol fixtures for bounded public GitHub repository discovery."""
import json
import unittest
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

from c03.app import BoundaryError
from chat.public_repository_search import PublicRepositorySearch, RESPONSE_LIMIT, SEARCH_URL
from luojia_gitea.client import GiteaError, Response


def repo(name, stars, **fields):
    return {'full_name': name, 'private': False, 'visibility': 'public',
            'description': 'Repository description', 'stargazers_count': stars,
            'default_branch': 'main', 'language': 'C++', **fields}


def response(rows, *, total=None, incomplete=False):
    payload = {'items': rows, 'total_count': len(rows) if total is None else total, 'incomplete_results': incomplete}
    return Response(200, {'Content-Type': 'application/json; charset=utf-8'}, json.dumps(payload).encode())


class PublicRepositorySearchTests(unittest.TestCase):
    def test_readme_query_preserves_terms_and_filter_and_reports_actual_stars(self):
        transport = Mock(return_value=response([
            repo('octocat/Hello-World', 1100),
            repo('sample/codec', 9400, html_url='https://example.org/forged', updated_at='2026-03-01T12:00:00Z'),
            repo('sample/private', 9999, visibility='private'),
            repo('sample/hidden', 9999, private=True),
            repo('sAmpLE/CODEC', 9000),
            repo('sample/below-minimum', 99),
        ], total=84, incomplete=True))
        result = PublicRepositorySearch(transport).search(' 向量   database ', match='readme', sort='stars',
                                                          minimum_stars=1000, limit=6, language='C++')
        method, url, headers, body, timeout, max_bytes = transport.call_args.args
        self.assertEqual((method, url.split('?')[0], body, timeout, max_bytes),
                         ('GET', SEARCH_URL, None, 8, RESPONSE_LIMIT))
        self.assertEqual(parse_qs(urlsplit(url).query), {
            'q': ['向量 database in:readme is:public stars:>=1000 language:"C++"'],
            'per_page': ['6'], 'sort': ['stars'], 'order': ['desc'],
        })
        self.assertNotIn('Authorization', headers)
        self.assertEqual(result['status'], 'succeeded')
        self.assertTrue(result['incomplete_results'])
        self.assertEqual(result['total_count'], 84)
        self.assertEqual(result['repositories'], [
            {'full_name': 'sample/codec', 'url': 'https://github.com/sample/codec', 'stars': 9400,
             'description': 'Repository description', 'default_branch': 'main',
             'language': 'C++', 'updated_at': '2026-03-01T12:00:00Z'},
            {'full_name': 'octocat/Hello-World', 'url': 'https://github.com/octocat/Hello-World', 'stars': 1100,
             'description': 'Repository description', 'default_branch': 'main', 'language': 'C++', 'updated_at': ''},
        ])
        self.assertEqual([source['url'] for source in result['sources']],
                         ['https://github.com/sample/codec', 'https://github.com/octocat/Hello-World'])
        self.assertIn('9,400 Stars', result['sources'][0]['snippet'])

    def test_empty_query_supports_star_rankings_and_no_results(self):
        transport = Mock(return_value=response([]))
        result = PublicRepositorySearch(transport).search('', sort='stars')
        self.assertEqual(result['repositories'], [])
        self.assertEqual(result['sources'], [])
        self.assertEqual(result['minimum_stars'], 100_000)
        self.assertEqual(parse_qs(urlsplit(transport.call_args.args[1]).query)['q'],
                         ['is:public stars:>=100000'])

    def test_metadata_matching_preserves_api_relevance_order(self):
        transport = Mock(return_value=response([repo('sample/library', 1), repo('sample/list', 2)]))
        result = PublicRepositorySearch(transport).search('data science')
        params = parse_qs(urlsplit(transport.call_args.args[1]).query)
        self.assertEqual(params['q'], ['data science in:name,description,topics is:public stars:>=0'])
        self.assertNotIn('sort', params)
        self.assertEqual([item['stars'] for item in result['repositories']], [1, 2])

    def test_invalid_filters_do_not_call_github(self):
        transport = Mock()
        search = PublicRepositorySearch(transport)
        cases = [
            ('example is:private', {}), ('example OR other', {}), ('a\x00b', {}), ('a' * 161, {}),
            ('', {}), ('', {'match': 'readme', 'sort': 'stars'}), ('a', {'match': 'name'}),
            ('a', {'limit': True}), ('a', {'minimum_stars': -1}), ('a', {'language': 'C++" is:private'}),
        ]
        for query, params in cases:
            with self.subTest(query=query, params=params), self.assertRaisesRegex(
                    BoundaryError, '^PUBLIC_REPOSITORY_SEARCH_INVALID_QUERY$'):
                search.search(query, **params)
        transport.assert_not_called()

    def test_provider_refuses_malformed_rows_and_reports_failures(self):
        cases = [
            (Response(403, {'X-RateLimit-Remaining': '0'}, b''), 'RATE_LIMITED'),
            (Response(429, {}, b''), 'RATE_LIMITED'),
            (Response(301, {'Location': 'https://example.org'}, b''), 'UNAVAILABLE'),
            (Response(500, {}, b''), 'UNAVAILABLE'),
            (Response(200, {'Content-Type': 'text/html'}, b'<p>error</p>'), 'INVALID_RESPONSE'),
            (Response(200, {'Content-Type': 'application/json'},
                      b'{"items":[],"items":[],"total_count":0,"incomplete_results":false}'), 'INVALID_RESPONSE'),
            (response([repo('a/..', 30)]), 'INVALID_RESPONSE'),
            (response([repo('a/valid', True)]), 'INVALID_RESPONSE'),
            (response([repo('a/valid', 30, default_branch={"bad": "type"})]), 'INVALID_RESPONSE'),
            (response([], incomplete='false'), 'INVALID_RESPONSE'),
        ]
        for upstream, code in cases:
            with self.subTest(code=code), self.assertRaisesRegex(BoundaryError, f'^PUBLIC_REPOSITORY_SEARCH_{code}$'):
                PublicRepositorySearch(Mock(return_value=upstream)).search('example')
        with self.assertRaisesRegex(BoundaryError, '^PUBLIC_REPOSITORY_SEARCH_TIMEOUT$'):
            PublicRepositorySearch(Mock(side_effect=GiteaError('UPSTREAM_TIMEOUT'))).search('example')
