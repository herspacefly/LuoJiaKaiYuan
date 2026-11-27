import base64
import hashlib
import json
import unittest
from urllib.parse import parse_qs, urlsplit

from c03.app import BoundaryError
from luojia_gitea.client import Response

from chat.gitea import RepositoryClient
from chat.git_operations import (MAX_BINARY_COMMIT_BYTES, perform_git_action, perform_git_bytes_action,
                                 read_repository_file_bytes, repository_file_metadata, validate_file_bytes,
                                 validate_git_action)

BASE = 'a' * 40
COMMIT = 'b' * 40
BLOB = 'c' * 40
OTHER = 'd' * 40
REPOSITORY = {'id': 17, 'owner': 'owner', 'name': 'notes', 'private': True}
PATH = '/api/v1/repos/owner/notes'


def blob_sha(data):
    return hashlib.sha1(f'blob {len(data)}\0'.encode() + data, usedforsecurity=False).hexdigest()


class GitFixture:
    def __init__(self):
        self.branch = BASE
        self.parent = BASE
        self.files = []
        self.protected = False
        self.pr_readback_status = 200
        self.binary = {BASE: {'asset.zip': b'PK\x03\x04\xff\x00'}}
        self.binary_mode = '100644'
        self.binary_readback_mismatch = False
        self.test_client = RepositoryClient('https://forge.example.invalid/api/v1', lambda: 'fixture',
                                            transport=self.transport, retries=0)

    def branch_value(self):
        return {'name': 'feature/notes', 'commit': {'id': self.branch}, 'protected': self.protected}

    def transport(self, method, url, headers, body, timeout, max_bytes):
        resource = urlsplit(url)
        if (method, resource.path) == ('GET', PATH):
            return self.response({'id': 17, 'owner': {'login': 'owner'}, 'name': 'notes', 'private': True,
                                  'permissions': {'pull': True, 'push': True}, 'default_branch': 'main',
                                  'empty': False, 'archived': False, 'mirror': False})
        if (method, resource.path) == ('GET', PATH + '/branches/feature%2Fnotes'):
            return self.response(self.branch_value())
        if (method, resource.path) == ('GET', PATH + '/contents/note%20one.txt'):
            assert parse_qs(resource.query) == {'ref': [BASE]}
            return self.response({'sha': BLOB, 'path': 'note one.txt', 'type': 'file', 'size': 5,
                                  'encoding': 'base64', 'content': 'aGVsbG8='})
        if method == 'GET' and resource.path.startswith(PATH + '/contents-ext/'):
            name = resource.path.rsplit('/', 1)[1]
            query = parse_qs(resource.query)
            sha, includes = query['ref'][0], query['includes'][0]
            assert includes in ('lfs_metadata', 'file_content,lfs_metadata')
            data = self.binary[sha].get(name)
            if data is None:
                return self.response({}, 404)
            sha_read = OTHER if sha == COMMIT and self.binary_readback_mismatch else blob_sha(data)
            file = {'type': 'file', 'mode': self.binary_mode, 'path': name, 'size': len(data), 'sha': sha_read}
            if includes.startswith('file_content'):
                file.update(encoding='base64', content=base64.b64encode(data).decode('ascii'))
            return self.response({'file_contents': file})
        if (method, resource.path) == ('POST', PATH + '/contents'):
            self.branch = COMMIT
            self.files = (json.loads(body))['files']
            self.binary[COMMIT] = dict(self.binary[BASE])
            for file in self.files:
                if file['operation'] == 'delete':
                    self.binary[COMMIT].pop(file['path'], None)
                else:
                    self.binary[COMMIT][file['path']] = base64.b64decode(file['content'], validate=True)
            return self.response({'commit': {'sha': COMMIT, 'parents': [{'sha': self.parent}]}}, 201)
        if (method, resource.path) in (('POST', PATH + '/pulls'), ('GET', PATH + '/pulls/3')):
            pull = {'number': 3, 'title': 'Review notes', 'state': 'open', 'merged': False,
                    'head': {'ref': 'feature/notes', 'sha': COMMIT, 'repo': {'id': 17}},
                    'base': {'ref': 'main', 'sha': BASE, 'repo': {'id': 17}}}
            return self.response(pull, 201 if method == 'POST' else self.pr_readback_status)
        raise AssertionError(f'Unexpected fixture request {method} {resource.path}')

    @staticmethod
    def response(value, status=200):
        return Response(status, {'Content-Type': 'application/json'}, json.dumps(value).encode())


class GitOperationsTests(unittest.TestCase):
    def setUp(self):
        self.fixture = GitFixture()
        self.files = [{'operation': 'update', 'path': 'note one.txt', 'sha': BLOB, 'content': '你好\n'},
                      {'operation': 'create', 'path': 'second.txt', 'content': ''}]
        self.action = {'type': 'commit_files', 'repository': 'workspace', 'branch': 'feature/notes',
                       'expected_head': BASE, 'message': 'Update notes', 'files': self.files}

    def run_action(self):
        return perform_git_action(self.fixture.test_client, REPOSITORY, self.action)

    def test_commit_writes_an_atomic_batch_without_force_or_impersonation(self):
        result = self.run_action()
        self.assertEqual((result['status'], result['commit_sha'], result['file_count']), ('succeeded', COMMIT, 2))
        self.assertEqual(self.fixture.files, [
            {'operation': 'update', 'path': 'note one.txt', 'sha': BLOB,
             'content': base64.b64encode('你好\n'.encode()).decode()},
            {'operation': 'create', 'path': 'second.txt', 'content': ''},
        ])
        self.assertNotIn('content', json.dumps(result))

    def test_stale_ref_and_file_preconditions_stop_before_the_write(self):
        self.fixture.branch = COMMIT
        with self.assertRaisesRegex(BoundaryError, 'GIT_BRANCH_CHANGED'):
            self.run_action()
        self.fixture.branch = BASE
        self.files[0]['sha'] = OTHER
        with self.assertRaisesRegex(BoundaryError, 'GIT_FILE_CHANGED'):
            self.run_action()
        self.assertEqual(self.fixture.files, [])

    def test_protected_branch_stops_before_the_write(self):
        self.fixture.protected = True
        with self.assertRaisesRegex(BoundaryError, 'GIT_BRANCH_PROTECTED'):
            self.run_action()
        self.assertEqual(self.fixture.files, [])

    def test_concurrent_branch_parent_drift_is_reported(self):
        self.fixture.parent = OTHER
        result = self.run_action()
        self.assertEqual((result['status'], result['code'], result['commit_sha']),
                         ('unknown', 'GIT_COMMIT_PARENT_CHANGED', COMMIT))

    def test_pull_readback_failure_preserves_write_uncertainty(self):
        self.fixture.pr_readback_status = 404
        action = {'type': 'create_pull_request', 'repository': 'workspace', 'head': 'feature/notes',
                  'base': 'main', 'title': 'Review notes'}
        result = perform_git_action(self.fixture.test_client, REPOSITORY, action)
        self.assertEqual((result['status'], result['code'], result['pull_request_number']),
                         ('unknown', 'GIT_PULL_UNVERIFIED', 3))

    def test_reject_additional_or_ambiguous_git_parameters(self):
        for action in ({**self.action, 'force_push': True}, {**self.action, 'branch': 'refs/heads/main'},
                       {**self.action, 'expected_head': None}, {**self.action, 'message': 'bad\x00commit'},
                       {**self.action, 'files': [*self.files, {'operation': 'create', 'path': 'second.txt/nested',
                                                               'content': 'ambiguous'}]}):
            with self.subTest(action=action), self.assertRaisesRegex(BoundaryError, 'MODEL_INVALID_RESPONSE'):
                validate_git_action(action)

    def test_reject_sensitive_parent_paths_and_content(self):
        for file in ({'operation': 'create', 'path': '.git/info.txt', 'content': 'data'},
                     {'operation': 'create', 'path': 'notes.txt', 'content': '-----BEGIN PRIVATE KEY-----'},
                     {'operation': 'create', 'path': 'notes.txt', 'content': 'x' * (24 * 1024 + 1)}):
            with self.subTest(path=file['path']), self.assertRaisesRegex(BoundaryError, 'MODEL_INVALID_RESPONSE'):
                validate_git_action({**self.action, 'files': [file]})

    def test_binary_writes_preserve_bytes_and_confirm_committed_hash(self):
        client = self.fixture.test_client
        old = self.fixture.binary[BASE]['asset.zip']
        self.assertEqual(repository_file_metadata(client, REPOSITORY, BASE, 'asset.zip'), {
            'path': 'asset.zip', 'blob_sha': blob_sha(old), 'size': len(old), 'mode': '100644',
        })
        self.assertEqual(read_repository_file_bytes(client, REPOSITORY, BASE, 'asset.zip'), old)
        data = b'\x00\xffA' * 30000
        action = {**self.action, 'files': [{'operation': 'update', 'path': 'asset.zip',
                                           'sha': blob_sha(old), 'content': data}]}
        result = perform_git_bytes_action(client, REPOSITORY, action)
        self.assertEqual((result['status'], result['commit_sha']), ('succeeded', COMMIT))
        self.assertNotIn('content', result)
        self.assertEqual(read_repository_file_bytes(client, REPOSITORY, COMMIT, 'asset.zip'), data)

    def test_binary_write_reports_unknown_when_committed_hash_does_not_match(self):
        self.fixture.binary_readback_mismatch = True
        action = {**self.action, 'files': [{'operation': 'create', 'path': 'new.bin', 'content': b'\x00\xff'}]}
        result = perform_git_bytes_action(self.fixture.test_client, REPOSITORY, action)
        self.assertEqual((result['status'], result['code']), ('unknown', 'GIT_COMMIT_UNVERIFIED'))

    def test_binary_delete_validates_regular_file_and_expected_blob_before_writing(self):
        old = self.fixture.binary[BASE]['asset.zip']
        action = {**self.action, 'files': [{'operation': 'delete', 'path': 'asset.zip', 'sha': OTHER}]}
        client = self.fixture.test_client
        with self.assertRaisesRegex(BoundaryError, 'GIT_FILE_CHANGED'):
            perform_git_bytes_action(client, REPOSITORY, action)
        action['files'][0]['sha'] = blob_sha(old)
        self.fixture.binary_mode = '120000'
        with self.assertRaisesRegex(BoundaryError, 'REPOSITORY_CONTENT_UNSUPPORTED'):
            perform_git_bytes_action(client, REPOSITORY, action)
        self.assertEqual(self.fixture.files, [])
        self.fixture.binary_mode = '100644'
        result = perform_git_bytes_action(client, REPOSITORY, action)
        self.assertEqual(result['status'], 'succeeded')
        self.assertNotIn('asset.zip', self.fixture.binary[COMMIT])

    def test_binary_writes_refuse_protected_branches_and_secret_bytes(self):
        client = self.fixture.test_client
        action = {**self.action, 'files': [{'operation': 'create', 'path': 'new.bin', 'content': b'\xff'}]}
        self.fixture.protected = True
        with self.assertRaisesRegex(BoundaryError, 'GIT_BRANCH_PROTECTED'):
            perform_git_bytes_action(client, REPOSITORY, action)
        self.assertEqual(self.fixture.files, [])
        for data in (b'\x00-----BEGIN PRIVATE KEY-----', '-----BEGIN PRIVATE KEY-----'.encode('utf-16')):
            with self.subTest(data=data), self.assertRaisesRegex(BoundaryError, 'REPOSITORY_CONTENT_DENIED'):
                validate_file_bytes(data)
        with self.assertRaisesRegex(BoundaryError, 'GIT_FILE_BYTES_TOO_LARGE'):
            validate_file_bytes(b'0' * (MAX_BINARY_COMMIT_BYTES + 1))
