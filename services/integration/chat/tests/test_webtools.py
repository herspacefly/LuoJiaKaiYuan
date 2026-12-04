"""Protocol and URL boundary checks for the DeepSeek web adapters."""
import json
import unittest
from unittest.mock import Mock

from c03.app import BoundaryError
from chat.webtools import FETCH_URL, MAX_RESPONSE_BYTES, MAX_WEB_CONTENT, SEARCH_URL, WebTools, normalize_web_url
from luojia_gitea.client import GiteaError, Response

KEY = 'fixture-deepseek-key'


def reply(value, status=200):
    return Response(status, {'content-type': 'application/json; charset=utf-8'}, json.dumps(value).encode())


class WebURLTests(unittest.TestCase):
    def test_public_urls_are_canonicalized(self):
        examples = {
            'HTTPS://Example.COM:443/news?id=3#article': 'https://example.com/news?id=3',
            'http://例子.中国': 'http://xn--fsqu00a.xn--fiqs8s/',
            'https://[2606:4700:4700::1111]/foo': 'https://[2606:4700:4700::1111]/foo',
            'http://1.1.1.1:80': 'http://1.1.1.1/',
        }
        for raw, expected in examples.items():
            with self.subTest(raw=raw):
                self.assertEqual(normalize_web_url(raw), expected)

    def test_unsafe_or_ambiguous_destinations_are_refused(self):
        invalid = (
            'javascript:alert(1)', 'ftp://www.example.com', '//www.example.com',
            'http://user:password@www.example.com/', 'https://@www.example.com/',
            'https://www.example.com:8443/', 'https://www.example.com:/',
            'https://www.example.com\\@127.0.0.1/', 'https://%31%32%37.0.0.1/',
            'https://www.example.com/\x00', 'https://example.com/\u2066foo',
            'http://localhost/', 'http://admin.cluster.internal/', 'http://server/',
            'http://127.0.0.1/', 'http://127.1/', 'http://2130706433/',
            'http://0x7f000001/', 'http://0x7f.0.0.1/', 'http://169.254.169.254/',
            'http://100.64.0.1/', 'http://10.0.0.5/', 'http://224.0.0.1/',
            'http://[::ffff:7f00:1]/', 'http://[fe80::1%25eth0]/',
            'http://[2002:7f00:1::]/', 'http://[64:ff9b::a00:1]/',
            'https://[2606:4700:4700::1111]extra/',
        )
        for url in invalid:
            with self.subTest(url=url), self.assertRaises(ValueError):
                normalize_web_url(url)


class WebToolsTests(unittest.TestCase):
    def test_search_uses_only_official_origin_and_bounded_useful_fields(self):
        source = {'title': ' 查找\t中文资料 ', 'url': 'https://Example.COM/guide#part',
                  'snippet': 'S' * 300, 'summary': 'M' * 850, 'content': 'rejected body'}
        transport = Mock(return_value=reply({'results': [source,
            {**source, 'url': 'https://example.com/guide'},
            {**source, 'url': 'javascript:alert(1)'},
            {**source, 'url': 'http://169.254.169.254/'},
        ]}))
        result = WebTools(transport).search(KEY, ' 搜索示例 ')
        method, url, headers, body, timeout, limit = transport.call_args.args
        self.assertEqual((method, url, timeout, limit), ('POST', SEARCH_URL, 8, MAX_RESPONSE_BYTES))
        self.assertEqual(headers['Authorization'], 'Bearer ' + KEY)
        self.assertEqual(json.loads(body), {'query': '搜索示例', 'count': 5, 'need_content': False})
        self.assertEqual(result['type'], 'web_search')
        self.assertEqual(result['status'], 'succeeded')
        self.assertEqual(result['sources'], [{'title': '查找 中文资料', 'url': 'https://example.com/guide',
                                              'snippet': 'S' * 240, 'excerpt': 'M' * 800}])
        self.assertNotIn(KEY, str(result))

    def test_fetch_uses_only_vendor_endpoint_and_caps_plain_text(self):
        transport = Mock(return_value=reply({'title': '', 'content': '# 文档\n\n' + '正文' * MAX_WEB_CONTENT}))
        result = WebTools(transport).fetch(KEY, 'https://Example.COM/guide#ignored')
        method, endpoint, headers, body, *_ = transport.call_args.args
        self.assertEqual((method, endpoint), ('POST', FETCH_URL))
        self.assertEqual(headers['Authorization'], 'Bearer ' + KEY)
        self.assertEqual(json.loads(body), {'url': 'https://example.com/guide'})
        self.assertEqual(result['type'], 'web_fetch')
        self.assertEqual(result['sources'], [{'title': 'example.com', 'url': 'https://example.com/guide'}])
        self.assertTrue(result['content'].startswith('# 文档\n\n'))
        self.assertEqual(len(result['content']), MAX_WEB_CONTENT)
        self.assertTrue(result['truncated'])

    def test_invalid_inputs_and_application_host_are_rejected_before_network(self):
        transport = Mock()
        web = WebTools(transport, blocked_hosts=('repo.example.com', '1.1.1.1'))
        for query in (' ', 'x' * 129, 'u\x00rl', KEY):
            with self.subTest(query=query), self.assertRaisesRegex(BoundaryError, 'WEB_INVALID_QUERY'):
                web.search(KEY, query)
        with self.assertRaisesRegex(BoundaryError, 'WEB_KEY_REQUIRED'):
            web.search('invalid\r\nkey', 'fixture query')
        encoded_key = ''.join(f'%{ord(char):02x}' for char in KEY)
        for url in ('https://Repo.Example.Com./', 'https://1.1.1.1/', 'http://127.0.0.1/',
                    'https://example.com/' + KEY, 'https://example.com/' + encoded_key):
            with self.subTest(url=url), self.assertRaisesRegex(BoundaryError, 'WEB_INVALID_URL'):
                web.fetch(KEY, url)
        transport.assert_not_called()

    def test_empty_search_is_successful_and_errors_contain_no_raw_provider_text(self):
        transport = Mock(return_value=reply({'results': []}))
        web = WebTools(transport)
        self.assertEqual(web.search(KEY, 'query')['sources'], [])
        for status, code in ((302, 'WEB_UNAVAILABLE'), (401, 'WEB_KEY_REJECTED'), (402, 'WEB_BALANCE_REQUIRED'),
                             (403, 'WEB_FETCH_DENIED'), (404, 'WEB_FETCH_UNAVAILABLE'),
                             (429, 'WEB_RATE_LIMITED'), (504, 'WEB_TIMEOUT')):
            with self.subTest(status=status):
                transport.return_value = reply({'error': {'message': KEY}}, status)
                with self.assertRaisesRegex(BoundaryError, f'^{code}$'):
                    web.fetch(KEY, 'https://example.com/')
        transport.side_effect = GiteaError('UPSTREAM_TIMEOUT')
        with self.assertRaisesRegex(BoundaryError, 'WEB_TIMEOUT'):
            web.search(KEY, 'query')

    def test_rejects_wrong_types_oversized_bodies_and_echoed_keys(self):
        failures = (
            Response(200, {'content-type': 'text/html'}, b'{}'),
            Response(200, {'content-type': 'application/json'}, b' ' * (MAX_RESPONSE_BYTES + 1)),
            reply({'results': [{'title': KEY}]}),
            reply({'results': {}}),
        )
        for response in failures:
            with self.subTest(response=response), self.assertRaisesRegex(BoundaryError, 'WEB_INVALID_RESPONSE'):
                WebTools(Mock(return_value=response)).search(KEY, 'query')
