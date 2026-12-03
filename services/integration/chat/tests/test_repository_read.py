"""Current-user repository reads through the fixed Gitea Contents contract."""
import base64
import json
from unittest import TestCase
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

from c03.app import BoundaryError
from chat.gitea import MAX_REPOSITORY_FILE, REPOSITORY_DIRECTORY_WINDOW, REPOSITORY_TEXT_WINDOW, RepositoryClient
from luojia_gitea.client import GiteaError, Response


COMMIT = 'a' * 40
PATH = 'docs/中文 说明.md'
REPOSITORY = {'id': 19, 'owner': 'classroom', 'name': 'workshop', 'private': True}


def reply(value, status=200):
    return Response(status, {'Content-Type': 'application/json; charset=utf-8'},
                    json.dumps(value, ensure_ascii=False).encode())


def entry(path, kind='file', **extra):
    return {'path': path, 'name': path.rsplit('/', 1)[-1], 'type': kind, 'size': 0, **extra}


def blob(data, **extra):
    return {**entry(PATH), 'mode': '100644', 'size': len(data), 'encoding': 'base64',
            'content': base64.b64encode(data).decode(), **extra}


class RepositoryReadTests(TestCase):
    def setUp(self):
        self.transport = Mock()
        self.token = Mock(return_value='fixture-gitea-user-token')
        self.client = RepositoryClient('https://gitea.example/api/v1', self.token, transport=self.transport)

    def run_read(self, response):
        self.transport.side_effect = [reply([{'sha': COMMIT}]), response]

    def test_file_is_read_at_resolved_commit_and_char_offset(self):
        body = '汉' * (REPOSITORY_TEXT_WINDOW + 10)
        self.run_read(reply(blob(body.encode())))
        result = self.client.read_repository(REPOSITORY, 'refs/heads/main', PATH, 5)
        self.assertEqual(result, {'type': 'file', 'path': PATH, 'commit': COMMIT, 'offset': 5,
                                  'content': body[5:5 + REPOSITORY_TEXT_WINDOW], 'size': len(body.encode()),
                                  'next_offset': 5 + REPOSITORY_TEXT_WINDOW})
        arguments = [call.args for call in self.transport.call_args_list]
        resolve, read = [urlsplit(arguments[index][1]) for index in (0, 1)]
        self.assertEqual((read.scheme, read.netloc), ('https', 'gitea.example'))
        self.assertEqual(resolve.path, '/api/v1/repos/classroom/workshop/commits')
        self.assertEqual(parse_qs(resolve.query)['sha'], ['refs/heads/main'])
        self.assertEqual(read.path, '/api/v1/repos/classroom/workshop/contents/docs/%E4%B8%AD%E6%96%87%20%E8%AF%B4%E6%98%8E.md')
        self.assertEqual(parse_qs(read.query), {'ref': [COMMIT]})
        self.assertEqual(self.token.call_count, 2)
        for method, url, headers, body, *_ in arguments:
            self.assertEqual((method, headers['Authorization'], body), ('GET', 'Bearer ' + self.token.return_value, None))
            self.assertNotIn(self.token.return_value, url)

    def test_directory_returns_only_bounded_public_metadata(self):
        listed = [entry(f'file{i}.md') for i in range(REPOSITORY_DIRECTORY_WINDOW + 1)]
        listed += [entry('.env'), entry('keys.pem'), entry('link', 'symlink', target='../keys.pem'),
                   entry('submodule', 'submodule', submodule_git_url='https://example.com/sub.git')]
        self.run_read(reply(listed))
        result = self.client.read_repository(REPOSITORY)
        self.assertEqual(result['type'], 'directory')
        self.assertEqual(result['path'], '')
        self.assertEqual(result['commit'], COMMIT)
        self.assertEqual(len(result['entries']), REPOSITORY_DIRECTORY_WINDOW)
        self.assertEqual(result['next_offset'], REPOSITORY_DIRECTORY_WINDOW)
        self.assertTrue(urlsplit(self.transport.call_args.args[1]).path.endswith('/contents'))
        self.run_read(reply(listed))
        last = self.client.read_repository(REPOSITORY, COMMIT, '', result['next_offset'])
        last_entry = {'name': f'file{REPOSITORY_DIRECTORY_WINDOW}.md', 'type': 'file', 'size': 0}
        self.assertEqual(last['entries'], [last_entry])
        self.assertIsNone(last['next_offset'])

    def test_path_and_offset_are_validated_before_upstream_request(self):
        for path in ('../README.md', '/README.md', 'docs//readme', 'docs/%2freadme', 'docs/\\readme', 'docs/..',
                     'docs/\x00readme', 'docs/\u202ereadme', 'x' * 129):
            with self.subTest(path=path), self.assertRaisesRegex(BoundaryError, 'REPOSITORY_INVALID_PATH'):
                self.client.read_repository(REPOSITORY, path=path)
        for path in ('.git/config', 'demo/.env.prod', 'keys/.SSH/id_rsa', 'config/service.pem'):
            with self.subTest(path=path), self.assertRaisesRegex(BoundaryError, 'REPOSITORY_CONTENT_DENIED'):
                self.client.read_repository(REPOSITORY, path=path)
        for offset in (-1, True, MAX_REPOSITORY_FILE + 1):
            with self.subTest(offset=offset), self.assertRaisesRegex(BoundaryError, 'REPOSITORY_INVALID_OFFSET'):
                self.client.read_repository(REPOSITORY, offset=offset)
        self.transport.assert_not_called()

    def test_denies_links_submodules_binary_and_credentials_without_following(self):
        fixtures = (
            (entry(PATH, 'symlink', target='.env'), 'REPOSITORY_CONTENT_UNSUPPORTED'),
            (entry(PATH, 'submodule', submodule_git_url='https://example.com/repository.git'),
             'REPOSITORY_CONTENT_UNSUPPORTED'),
            (blob(b'unsafe', mode='120000'), 'REPOSITORY_CONTENT_UNSUPPORTED'),
            (blob(b'body\0more'), 'REPOSITORY_CONTENT_UNSUPPORTED'),
            (blob(b'\xff'), 'REPOSITORY_CONTENT_UNSUPPORTED'),
            (blob(b'version https://git-lfs.github.com/spec/v1\nsize 900000\n'), 'REPOSITORY_CONTENT_UNSUPPORTED'),
            (blob(b'google API key configuration\n-----BEGIN PRIVATE KEY-----'), 'REPOSITORY_CONTENT_DENIED'),
            (blob(b'x' * (REPOSITORY_TEXT_WINDOW + 1) + b'\nSERVICE_TOKEN = "test-fixture-token-exceeds-limit"'),
             'REPOSITORY_CONTENT_DENIED'),
            (blob(b'', size=MAX_REPOSITORY_FILE + 1), 'REPOSITORY_CONTENT_TOO_LARGE'),
        )
        for result, code in fixtures:
            with self.subTest(code=code):
                self.transport.reset_mock()
                self.run_read(reply(result))
                with self.assertRaisesRegex(BoundaryError, code):
                    self.client.read_repository(REPOSITORY, path=PATH)
                self.assertEqual(self.transport.call_count, 2)

    def test_rejects_unexpected_contents_shape_or_commit(self):
        for contents in (blob(b'abc', path='different.txt'), blob(b'abc', size=10), blob(b'abc', content='??'),
                         [entry('other/README.md')]):
            with self.subTest(contents=contents):
                self.run_read(reply(contents))
                with self.assertRaisesRegex(GiteaError, 'INVALID_REPOSITORY_CONTENT'):
                    self.client.read_repository(REPOSITORY, path=PATH)
        self.transport.reset_mock()
        self.run_read(reply([]))
        with self.assertRaisesRegex(GiteaError, 'INVALID_COMMIT'):
            self.client.read_repository(REPOSITORY, ref='b' * 40)
        self.assertEqual(self.transport.call_count, 1)

    def test_denied_or_revoked_current_user_access_is_hidden(self):
        for status in (403, 404):
            self.run_read(reply({'message': 'private details'}, status))
            with self.subTest(status=status), self.assertRaisesRegex(BoundaryError, '^NOT_FOUND$'):
                self.client.read_repository(REPOSITORY, path=PATH)
