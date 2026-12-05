"""Bounded repository code search: line matches, secret and binary filtering."""
import json
import unittest
from unittest.mock import Mock

from chat.gitea import RepositoryClient
from luojia_gitea.client import Response

REPO = {'id': 7, 'owner': 'student', 'name': 'course', 'private': True}
ORIGIN = 'https://platform.example'
SHA = 'b' * 40


def json_response(payload):
    return Response(200, {'Content-Type': 'application/json'}, json.dumps(payload).encode())


def text_response(body):
    return Response(200, {'Content-Type': 'text/plain'}, body)


class CodeSearchTests(unittest.TestCase):
    def setUp(self):
        self.transport = Mock()
        self.client = RepositoryClient(ORIGIN + '/api/v1', lambda: 'fixture-token',
                                       transport=self.transport)

    def tree(self, blobs):
        return json_response({'tree': [
            {'path': path, 'type': 'blob', 'size': len(content.encode()), 'sha': 'a' * 40}
            for path, content in blobs]})

    def test_search_returns_line_numbers_and_skips_secret_and_binary_files(self):
        self.transport.side_effect = [
            json_response([{'sha': SHA}]),
            self.tree([('src/app.py', 'def login():\n    return True\n'),
                       ('config/.env', 'TOKEN=secret-value\n'),
                       ('logo.png', 'binary')]),
            text_response(b'def login():\n    return True\n'),
        ]
        result = self.client.search_code(REPO, 'HEAD', 'login')
        self.assertEqual(result['commit'], SHA)
        self.assertEqual(result['files_scanned'], 1)
        self.assertEqual(result['matches'],
                         [{'path': 'src/app.py', 'line': 1, 'text': 'def login():'}])
        self.assertEqual(self.transport.call_count, 3)

    def test_search_skips_files_containing_credentials(self):
        self.transport.side_effect = [
            json_response([{'sha': SHA}]),
            self.tree([('src/config.py', 'API_KEY = "sk-' + 'a' * 32 + '"\n')]),
            text_response(('API_KEY = "sk-' + 'a' * 32 + '"\n').encode()),
        ]
        result = self.client.search_code(REPO, 'HEAD', 'API_KEY')
        self.assertEqual(result['matches'], [])
        self.assertTrue(result['files_scanned'])

    def test_unsafe_query_and_path_are_rejected(self):
        with self.assertRaisesRegex(Exception, 'REPOSITORY_SEARCH_INVALID_QUERY'):
            self.client.search_code(REPO, 'HEAD', 'x' * 81)
        self.transport.return_value = json_response([{'sha': SHA}])
        with self.assertRaisesRegex(Exception, 'REPOSITORY_CONTENT_DENIED'):
            self.client.search_code(REPO, 'HEAD', 'token', path='.env')


if __name__ == '__main__':
    unittest.main()